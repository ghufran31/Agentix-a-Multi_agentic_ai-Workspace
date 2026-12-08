"""Document extraction, embedding and company-scoped vector retrieval."""
import hashlib
import io
import re
import threading
import time
from collections import deque
from pathlib import Path

from django.conf import settings
from django.db import connection, transaction
from google import genai
from google.genai import errors, types
from httpx import Client, TransportError

from .models import CompanyDocument, DocumentChunk
from .vector import vector_literal


class RagError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


_usage = deque()
_usage_lock = threading.Lock()
MAX_UPLOAD_MIB = 8


def _reserve(text):
    # Bytes provide a conservative estimate for multilingual text.
    tokens = len(text.encode('utf-8'))
    with _usage_lock:
        now = time.monotonic()
        while _usage and now - _usage[0][0] >= 86400:
            _usage.popleft()
        minute = [size for timestamp, size in _usage if now - timestamp < 60]
        if (len(_usage) >= settings.EMBEDDING_RPD_LIMIT
                or len(minute) >= settings.EMBEDDING_RPM_LIMIT
                or sum(minute) + tokens > settings.EMBEDDING_TPM_LIMIT):
            raise RagError('rate_limited', 'The local embedding request budget is exhausted.')
        _usage.append((now, tokens))


def embedding_space():
    provider = settings.EMBEDDING_PROVIDER
    if provider not in {'openrouter', 'gemini'} or settings.EMBEDDING_DIMENSIONS != 768:
        raise RagError('embedding_configuration', 'The index requires OpenRouter or Gemini and 768 dimensions.')
    model = settings.EMBEDDING_MODEL.strip()
    if (not model or len(model) > 200 or settings.EMBEDDING_REQUEST_TIMEOUT < 1
            or settings.EMBEDDING_MAX_RETRIES < 0):
        raise RagError('embedding_configuration', 'Invalid embedding model, timeout, or retry count.')
    if provider == 'gemini':
        return f'gemini:{model}:768:retrieval-v1'
    upstream = settings.EMBEDDING_OPENROUTER_PROVIDER
    if not re.fullmatch(r'[a-z0-9][a-z0-9./-]{0,49}', upstream) or not re.fullmatch(
        r'[a-z0-9_.-]+/[a-z0-9_.:-]+', model,
    ):
        raise RagError('embedding_configuration', 'Set an explicit OpenRouter embedding model and provider slug.')
    space = f'openrouter:{upstream}:{model}:768:text-v1'
    if len(space) > 255:
        raise RagError('embedding_configuration', 'The OpenRouter embedding space identifier is too long.')
    return space


def embed(text, *, query=False):
    embedding_space()
    values = _openrouter_embedding(text) if settings.EMBEDDING_PROVIDER == 'openrouter' else _gemini_embedding(text, query)
    if (not isinstance(values, list) or len(values) != 768
            or not all(type(v) in (float, int) and abs(v) <= 3.4028234663852886e38 for v in values)
            or not any(values)):
        raise RagError('embedding_failed', 'The embedding provider returned an invalid vector.')
    return vector_literal(values)


def _openrouter_embedding(text):
    key = settings.OPENROUTER_API_KEY.strip()
    if not key:
        raise RagError('embedding_configuration', 'The OpenRouter embedding key is not configured.')
    model = settings.EMBEDDING_MODEL.strip()
    body = {
        'model': model, 'input': text, 'dimensions': 768, 'encoding_format': 'float',
        'provider': {'only': [settings.EMBEDDING_OPENROUTER_PROVIDER],
                     'allow_fallbacks': False, 'require_parameters': True},
    }
    with Client(timeout=settings.EMBEDDING_REQUEST_TIMEOUT, follow_redirects=False) as client:
        for attempt in range(settings.EMBEDDING_MAX_RETRIES + 1):
            _reserve(text)
            try:
                response = client.post('https://openrouter.ai/api/v1/embeddings',
                                       headers={'Authorization': f'Bearer {key}'}, json=body)
            except TransportError:
                status = None
            else:
                status = response.status_code
                if status == 200:
                    try:
                        payload = response.json()
                        rows = payload['data']
                        response_model = payload['model']
                        # OpenAI's pinned upstream returns the bare model ID.
                        if (settings.EMBEDDING_OPENROUTER_PROVIDER == 'openai' and model.startswith('openai/')
                                and payload.get('provider') == 'OpenAI' and response_model == model.split('/', 1)[1]):
                            response_model = model
                        if response_model != model or len(rows) != 1 or rows[0]['index'] != 0:
                            raise ValueError
                        return rows[0]['embedding']
                    except (IndexError, KeyError, TypeError, ValueError):
                        raise RagError('embedding_failed', 'OpenRouter returned an invalid embedding response.') from None
            if status == 429:
                raise RagError('rate_limited', 'The embedding provider reported a quota limit.')
            if status not in {None, 408, 500, 502, 503, 504, 529} or attempt >= settings.EMBEDDING_MAX_RETRIES:
                raise RagError('embedding_failed', 'The embedding provider request failed.')
            time.sleep(min(2 ** attempt, 8))


def _gemini_embedding(text, query):
    if not settings.GOOGLE_API_KEY.strip():
        raise RagError('embedding_configuration', 'The embedding provider is not configured.')
    payload = ('task: question answering | query: ' if query else 'title: none | text: ') + text
    # Keep the SDK transport aligned with the exceptions handled below.
    with (
        Client() as transport,
        genai.Client(api_key=settings.GOOGLE_API_KEY, http_options=types.HttpOptions(
            timeout=settings.EMBEDDING_REQUEST_TIMEOUT * 1000,
            retry_options=types.HttpRetryOptions(attempts=1),
            httpx_client=transport,
        )) as client,
    ):
        for attempt in range(settings.EMBEDDING_MAX_RETRIES + 1):
            _reserve(payload)
            try:
                response = client.models.embed_content(
                    model=settings.EMBEDDING_MODEL.strip(), contents=payload,
                    config=types.EmbedContentConfig(output_dimensionality=768),
                )
                break
            except (errors.APIError, TransportError) as exc:
                status = getattr(exc, 'code', None)
                if status == 429:
                    raise RagError('rate_limited', 'The embedding provider reported a quota limit.') from None
                if (status not in {None, 500, 502, 503, 504}
                        or attempt >= settings.EMBEDDING_MAX_RETRIES):
                    raise RagError('embedding_failed', 'The embedding provider request failed.') from None
                time.sleep(min(2 ** attempt, 8))
    results = response.embeddings or []
    return results[0].values if len(results) == 1 else None


def extract(upload):
    if not 0 < upload.size <= MAX_UPLOAD_MIB * 1024 * 1024:
        raise RagError('invalid_document', f'Upload a nonempty document of at most {MAX_UPLOAD_MIB} MiB.')
    suffix = Path(upload.name).suffix.lower()
    if suffix not in {'.pdf', '.docx', '.txt'}:
        raise RagError('invalid_document', 'Supported files are PDF, DOCX and UTF-8 TXT.')
    data = upload.read()
    try:
        if suffix == '.pdf':
            from pypdf import PdfReader

            pages = PdfReader(io.BytesIO(data)).pages
            if len(pages) > 100:
                raise RagError('invalid_document', 'PDFs may contain at most 100 pages.')
            sections = [(number, page.extract_text()) for number, page in enumerate(pages, 1)]
        elif suffix == '.docx':
            from zipfile import ZipFile
            from docx import Document

            with ZipFile(io.BytesIO(data)) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > 20 * 1024 * 1024:
                    raise RagError('invalid_document', 'The expanded DOCX exceeds 20 MiB.')
            doc = Document(io.BytesIO(data))
            paragraphs = [paragraph.text for paragraph in doc.paragraphs]
            paragraphs.extend(' | '.join(cell.text for cell in row.cells)
                              for table in doc.tables for row in table.rows)
            sections = [(None, '\n'.join(paragraphs))]
        else:
            sections = [(None, data.decode('utf-8-sig'))]
    except RagError:
        raise
    except Exception:
        raise RagError('invalid_document', 'Text could not be extracted from the upload.') from None
    return hashlib.sha256(data).hexdigest(), sections


def chunk_sections(sections):
    size = settings.RAG_CHUNK_SIZE
    overlap = settings.RAG_CHUNK_OVERLAP
    if not 0 <= overlap < size <= 1800:
        raise RagError('embedding_configuration', 'Invalid document chunk size or overlap.')
    chunks = []
    for page, text in sections:
        text = ' '.join(text.replace('\x00', '').split())
        for start in range(0, len(text), size - overlap):
            chunks.append((page, text[start:start + size]))
            if len(chunks) > 100:
                raise RagError('invalid_document', 'The document exceeds 100 chunks.')
            if start + size >= len(text):
                break
    if not chunks:
        raise RagError('invalid_document', 'No extractable text was found.')
    return chunks


@transaction.atomic
def index_document(document, upload=None, *, only_stale=False):
    if connection.vendor != 'postgresql':
        raise RagError('embedding_configuration', 'Document indexing requires PostgreSQL with pgvector.')
    document = CompanyDocument.objects.select_for_update().get(pk=document.pk, company_id=document.company_id)
    existing = document.chunks.order_by('position')
    space = embedding_space()
    previous = existing.first()
    if upload is None:
        if previous is None:
            raise RagError('invalid_document', 'Upload a file before requesting re-indexing.')
        if only_stale and not existing.exclude(space=space).exists():
            return existing.count()
        digest = previous.digest
        chunks = list(existing.values_list('page', 'text'))
    else:
        digest, sections = extract(upload)
        if (previous and previous.digest == digest and previous.space == space
                and previous.chunk_size == settings.RAG_CHUNK_SIZE
                and previous.chunk_overlap == settings.RAG_CHUNK_OVERLAP
                and not existing.exclude(space=space).exists()):
            return existing.count()
        chunks = chunk_sections(sections)
    vectors = {}
    records = []
    for position, (page, text) in enumerate(chunks):
        if text not in vectors:
            vectors[text] = embed(text)
        records.append(DocumentChunk(document=document, position=position, page=page,
                                     text=text, vector=vectors[text], digest=digest, space=space,
                                     chunk_size=settings.RAG_CHUNK_SIZE if upload else previous.chunk_size,
                                     chunk_overlap=settings.RAG_CHUNK_OVERLAP if upload else previous.chunk_overlap))
    existing.delete()
    DocumentChunk.objects.bulk_create(records)
    return len(records)


def retrieve(company_id, question, limit):
    if connection.vendor != 'postgresql':
        raise RagError('embedding_configuration', 'Document search requires PostgreSQL with pgvector.')
    space = embedding_space()
    if not DocumentChunk.objects.filter(document__company_id=company_id, space=space).exists():
        return []
    vector = embed(question, query=True)
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT c.id, d.id, d.title, c.page, c.position, c.text
            FROM document_chunks c JOIN company_documents d ON d.id = c.document_id
            WHERE d.company_id = %s AND c.space = %s
            ORDER BY c.vector <=> %s::vector, c.id LIMIT %s
        """, [company_id, space, vector, limit])
        return cursor.fetchall()
