from io import BytesIO
from unittest.mock import Mock, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from google.genai.errors import ClientError
import httpx

from orchestrator.core.rag_agent import RagRequest, answer_question
from companies.models import Company, CompanyUser
from . import rag
from .models import CompanyDocument, DocumentChunk
from .vector import vector_literal


class RagTests(SimpleTestCase):
    @override_settings(EMBEDDING_PROVIDER='openrouter', EMBEDDING_MODEL='vendor/' + 'm' * 190,
                       EMBEDDING_OPENROUTER_PROVIDER='p' * 50)
    def test_embedding_space_fits_storage_before_indexing(self):
        with self.assertRaisesMessage(rag.RagError, 'space identifier is too long'):
            rag.embedding_space()

    @override_settings(RAG_CHUNK_SIZE=10, RAG_CHUNK_OVERLAP=2)
    def test_chunk_overlap_and_page(self):
        self.assertEqual(rag.chunk_sections([(4, 'abcdefghijkl')]),
                         [(4, 'abcdefghij'), (4, 'ijkl')])

    def test_text_extract(self):
        _, pages = rag.extract(SimpleUploadedFile('policy.txt', b'Demo policy'))
        self.assertEqual(pages, [(None, 'Demo policy')])

    def test_docx_extraction(self):
        from docx import Document

        doc = Document()
        doc.add_paragraph('Synthetic handbook')
        buffer = BytesIO()
        doc.save(buffer)
        _, pages = rag.extract(SimpleUploadedFile('policy.docx', buffer.getvalue()))
        self.assertEqual(pages, [(None, 'Synthetic handbook')])

    @override_settings(EMBEDDING_PROVIDER='gemini', GOOGLE_API_KEY='synthetic')
    @patch.object(rag, '_reserve')
    @patch.object(rag.genai, 'Client')
    def test_quota_error_does_not_retry(self, client, reserve):
        request = client.return_value.__enter__.return_value.models.embed_content
        request.side_effect = ClientError(429, {'error': {'message': 'quota'}})
        with self.assertRaisesMessage(rag.RagError, 'quota limit'):
            rag.embed('synthetic')
        request.assert_called_once()
        reserve.assert_called_once()

    @override_settings(EMBEDDING_PROVIDER='gemini', GOOGLE_API_KEY='synthetic', EMBEDDING_MAX_RETRIES=1)
    @patch.object(rag.time, 'sleep')
    @patch.object(rag, '_reserve')
    @patch.object(httpx.Client, 'send', side_effect=httpx.ConnectError('synthetic DNS failure'))
    def test_embedding_transport_failure_retries_and_returns_safe_error(self, send, reserve, sleep):
        with self.assertRaisesMessage(rag.RagError, 'The embedding provider request failed.') as raised:
            rag.embed('synthetic')
        self.assertEqual(raised.exception.code, 'embedding_failed')
        self.assertEqual(send.call_count, 2)
        self.assertEqual(reserve.call_count, 2)
        sleep.assert_called_once_with(1)

    @override_settings(EMBEDDING_PROVIDER='openrouter', EMBEDDING_MODEL='openai/text-embedding-3-small',
                       EMBEDDING_OPENROUTER_PROVIDER='openai', OPENROUTER_API_KEY='synthetic')
    @patch.object(rag, '_reserve')
    @patch.object(httpx.Client, 'post')
    def test_openrouter_pins_embedding_space_and_rejects_bad_dimensions(self, post, reserve):
        post.return_value = httpx.Response(200, json={'model': 'text-embedding-3-small', 'provider': 'OpenAI',
                                                     'data': [{'index': 0, 'embedding': [1.0] * 768}]})
        self.assertEqual(rag.embed('synthetic', query=True), vector_literal([1.0] * 768))
        body = post.call_args.kwargs['json']
        self.assertEqual(body['dimensions'], 768)
        self.assertEqual(body['provider'], {'only': ['openai'], 'allow_fallbacks': False,
                                            'require_parameters': True})
        post.return_value = httpx.Response(200, json={'model': body['model'],
                                                     'data': [{'index': 0, 'embedding': [1.0] * 770}]})
        with self.assertRaisesMessage(rag.RagError, 'invalid vector'):
            rag.embed('synthetic')
        post.return_value = httpx.Response(429)
        with self.assertRaisesMessage(rag.RagError, 'quota limit'):
            rag.embed('synthetic')
        self.assertEqual(post.call_count, 3)

    @patch('orchestrator.core.rag_agent.get_llm')
    @patch('orchestrator.core.rag_agent.retrieve', return_value=[])
    def test_no_evidence_skips_generation(self, retrieve, llm):
        result = answer_question(RagRequest(question='Where?'), 7)
        self.assertEqual(result.status, 'no_evidence')
        retrieve.assert_called_once_with(7, 'Where?', 4)
        llm.assert_not_called()

    @patch('orchestrator.core.rag_agent.get_llm')
    @patch('orchestrator.core.rag_agent.structured_llm')
    @patch('orchestrator.core.rag_agent.retrieve',
           return_value=[(8, 2, 'Demo', 1, 0, 'The demonstration code is ORANGE.')])
    def test_citations_must_quote_retrieved_chunks(self, retrieve, structured, factory):
        structured.return_value = Mock()
        invoke = structured.return_value.invoke
        invoke.return_value = {'answer': 'ORANGE',
                               'citations': [{'chunk_id': 8, 'quote': 'code is ORANGE'}]}
        result = answer_question(RagRequest(question='What is the code?'), 7)
        self.assertEqual(result.citations[0].document_id, 2)
        invoke.return_value['citations'][0]['chunk_id'] = 9
        with self.assertRaisesMessage(rag.RagError, 'could not be verified'):
            answer_question(RagRequest(question='What is the code?'), 7)


@override_settings(EMBEDDING_PROVIDER='openrouter', EMBEDDING_MODEL='openai/text-embedding-3-small',
                   EMBEDDING_OPENROUTER_PROVIDER='openai')
class RagPostgresTests(TestCase):
    @patch.object(rag, 'embed', return_value=vector_literal([1] + [0] * 767))
    def test_reindex_preview_retry_and_company_scope(self, embed):
        from io import StringIO

        owner = get_user_model().objects.create_user(username='reindex-owner')
        company = Company.objects.create(name='Reindex A', created_by_user=owner)
        other_owner = get_user_model().objects.create_user(username='reindex-other')
        other = Company.objects.create(name='Reindex B', created_by_user=other_owner)
        first = CompanyDocument.objects.create(company=company, title='Old A')
        foreign = CompanyDocument.objects.create(company=other, title='Old B')
        with override_settings(EMBEDDING_PROVIDER='gemini', EMBEDDING_MODEL='gemini-embedding-2'):
            for document in (first, foreign):
                rag.index_document(document, SimpleUploadedFile('note.txt', b'Legacy extracted text.'))
            legacy = rag.embedding_space()
        self.assertEqual(rag.retrieve(company.pk, 'legacy', 4), [])
        embed.reset_mock()
        call_command('reindex_documents', company=company.pk, stdout=StringIO())
        embed.assert_not_called()
        embed.side_effect = rag.RagError('rate_limited', 'Synthetic quota')
        with self.assertRaises(CommandError):
            call_command('reindex_documents', company=company.pk, apply=True, stdout=StringIO())
        self.assertEqual(DocumentChunk.objects.get(document=first).space, legacy)
        embed.side_effect = None
        call_command('reindex_documents', company=company.pk, apply=True, stdout=StringIO())
        self.assertEqual(DocumentChunk.objects.get(document=first).space, rag.embedding_space())
        self.assertEqual(DocumentChunk.objects.get(document=foreign).space, legacy)
        embed.reset_mock()
        call_command('reindex_documents', company=company.pk, apply=True, stdout=StringIO())
        embed.assert_not_called()

    @patch.object(rag, 'embed', return_value=vector_literal([1] + [0] * 767))
    def test_index_deduplication_cosine_isolation_and_cascade(self, embed):
        self.assertEqual(connection.vendor, 'postgresql')
        owner = get_user_model().objects.create_user(username='rag-owner')
        a = Company.objects.create(name='RAG a', created_by_user=owner)
        other_owner = get_user_model().objects.create_user(username='rag-other-owner')
        b = Company.objects.create(name='RAG b', created_by_user=other_owner)
        CompanyUser.objects.create(user=owner, company=a, role=CompanyUser.Role.OWNER)
        doc = CompanyDocument.objects.create(title='a', company=a)
        foreign = CompanyDocument.objects.create(title='b', company=b)
        client = APIClient()
        client.force_authenticate(owner)
        url = reverse('document-index', args=[doc.pk])
        denied = client.post(reverse('document-index', args=[foreign.pk]), {
            'file': SimpleUploadedFile('denied.txt', b'Denied evidence'),
        }, format='multipart')
        self.assertEqual(denied.status_code, 404)
        # A large file may contain very little indexable text after normalization.
        upload_limit = 8 * 1024 * 1024
        content = b'Company A evidence'.ljust(upload_limit)
        for _ in range(2):
            response = client.post(url, {'file': SimpleUploadedFile('a.txt', content)},
                                   format='multipart')
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data['chunks'], 1)
        oversized = client.post(url, {'file': SimpleUploadedFile('a.txt', content + b' ')}, format='multipart')
        self.assertEqual(oversized.status_code, 400)
        self.assertIn('8 MiB', oversized.data['detail'])
        self.assertEqual(embed.call_count, 1)
        rag.index_document(foreign, SimpleUploadedFile('b.txt', b'Company B evidence'))
        unindexed = CompanyDocument.objects.create(title='Not indexed', company=a)
        listed = client.get(reverse('document-list'), {'include_index_status': 'true'})
        self.assertEqual(listed.status_code, 200)
        rows = {row['id']: row for row in listed.data}
        self.assertEqual(set(rows), {doc.pk, unindexed.pk})
        self.assertEqual((rows[doc.pk]['index_status'], rows[doc.pk]['indexed_chunks']), ('indexed', 1))
        self.assertEqual(rows[unindexed.pk]['index_status'], 'not_indexed')
        with override_settings(EMBEDDING_MODEL='new-test-model'):
            stale = client.get(reverse('document-list'), {'include_index_status': 'true'})
            rows = {row['id']: row for row in stale.data}
            self.assertEqual(rows[doc.pk]['index_status'], 'stale')
        unchanged = client.get(reverse('document-list'))
        self.assertNotIn('index_status', unchanged.data[0])
        distractor = CompanyDocument.objects.create(title='Distractor', company=a)
        embed.return_value = vector_literal([0, 1] + [0] * 766)
        rag.index_document(distractor, SimpleUploadedFile('other.txt', b'Unrelated evidence'))
        embed.return_value = vector_literal([1] + [0] * 767)
        self.assertEqual([row[-1] for row in rag.retrieve(a.pk, 'evidence', 4)],
                         ['Company A evidence', 'Unrelated evidence'])
        self.assertEqual(client.delete(reverse('document-detail', args=[doc.pk])).status_code, 204)
        self.assertFalse(rag.DocumentChunk.objects.filter(document_id=doc.pk).exists())
