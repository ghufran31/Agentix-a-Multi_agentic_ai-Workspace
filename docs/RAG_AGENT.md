# Document RAG Agent

The read-only `rag.answer` Supervisor capability searches indexed company
documents and asks the configured specialist model for a structured answer. It accepts a question and
an optional retrieval limit (1–6, default 4). Server-owned
`documents.read` permission and active company membership determine scope.
Each citation identifies a document, chunk position, optional PDF page and
a verified quote. Quote validation checks the evidence reference and text.
The model still generates the answer. Treat it as a summary of the sources.

## Setup

Install the Python requirements. Use PostgreSQL with pgvector installed on
the server. The database must have the `vector` extension enabled before
migration if the app role lacks permission to create it. The production
Compose database enables it during initialization. Run
`python manage.py migrate` from the backend directory.

Reuse the existing `OPENROUTER_API_KEY` for embeddings. The default is
`openai/text-embedding-3-small` at 768 dimensions, routed only to OpenAI.
OpenRouter receives extracted text and retrieval queries. The
[generation gateway](llm_implementation/02_OPENROUTER.md) sends the selected
chunks and question to the configured specialist model.
Use synthetic documents for provider testing and follow your data policy
before sending company material to either provider.

| Variable | Default |
| --- | --- |
| `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS` | `openrouter`, `openai/text-embedding-3-small`, `768` |
| `EMBEDDING_OPENROUTER_PROVIDER` | `openai`. Pin an upstream endpoint when choosing a different model. |
| `EMBEDDING_REQUEST_TIMEOUT`, `EMBEDDING_MAX_RETRIES` | 30 seconds, 3 retries for transient failures |
| `EMBEDDING_RPM_LIMIT`, `EMBEDDING_TPM_LIMIT`, `EMBEDDING_RPD_LIMIT` | 100, 30000, 1000 |
| `RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP` | 900, 120 characters |

Limits are per process, use rolling windows and estimate tokens from UTF-8
byte counts. They are separate from account quotas. HTTP 429 stops
the operation immediately. A failed replacement retains the earlier index.
Chunks from an incompatible model or embedding space are excluded until
re-indexed. Re-upload the original file to change its chunk boundaries.

## Change embedding models

No Django migration is required. An embedding space includes the provider,
model, dimensions and input format. OpenRouter also includes its upstream
provider. A model or provider change marks existing documents stale, and
similarity search excludes their old vectors. During a gradual rollover,
RAG searches only documents already indexed in the active space.

In Dokploy, set the following on the backend Compose application and
redeploy web and worker together. Keep the existing OpenRouter key secret.

```dotenv
EMBEDDING_PROVIDER=openrouter
EMBEDDING_MODEL=openai/text-embedding-3-small
EMBEDDING_OPENROUTER_PROVIDER=openai
EMBEDDING_DIMENSIONS=768
```

After backing up PostgreSQL and confirming provider approval for company
text, preview and apply the rebuild separately for each company:

```bash
python manage.py reindex_documents --company 42
python manage.py reindex_documents --company 42 --apply --limit 10
```

The preview makes no embedding requests. The apply command rebuilds stale
documents from their retained chunks, skips finished documents on a rerun,
and stops on a provider error. Each document is replaced atomically only
after all its new vectors are ready. For long documents, size the per-process
token budget to fit a whole rebuild and stay within the provider quota.
Documents with no retained chunks require the original file.

To use Gemini as a manual fallback, set `EMBEDDING_PROVIDER=gemini` and
`EMBEDDING_MODEL=gemini-embedding-2`, keep `GOOGLE_API_KEY`, and rebuild any
stale documents. Per-request fallback across embedding spaces is disabled.

### Model comparison

The live catalog and an identical short multilingual probe on 2026-12-08
gave these results. Latencies are single observations, and model benchmark
scores may use full-size vectors and different datasets.

| Model | USD per million input tokens | Context | Probe output | Wall time | Quality and language coverage |
| --- | ---: | ---: | ---: | ---: | --- |
| OpenAI Text Embedding 3 Small | $0.02 | 8,192 | 768 | 1.02 s | OpenAI reports 44.0 on average MIRACL multilingual retrieval. |
| Qwen3 Embedding 8B | $0.01 | 40,960 catalog, 32,768 top provider | 768 | 4.75 s | Qwen reports 70.58 on MTEB multilingual and support for 100+ languages. |
| BGE-M3 | $0.01 | 8,192 | 1,024 native | 1.78 s | Multilingual retrieval. Its native vectors do not fit the current schema. |

[OpenRouter live catalog](https://openrouter.ai/api/v1/embeddings/models) ·
[Embeddings API](https://openrouter.ai/docs/api/api-reference/embeddings/submit-an-embedding-request) ·
[OpenAI benchmarks](https://openai.com/index/new-embedding-models-and-api-updates/) ·
[Qwen benchmarks](https://qwenlm.github.io/blog/qwen3-embedding/)

## API

Use the existing JWT bearer authentication. List and create metadata at
`/api/v1/documents/`. An owner, admin or manager can send
`POST /api/v1/documents/<id>/index/` with a multipart field named `file`.
It returns the document ID and indexed chunk count. Resubmitting identical
bytes with the same model and chunk settings reuses the existing index.
Send an empty JSON object to regenerate embeddings from indexed text.
Delete the metadata using `DELETE /api/v1/documents/<id>/` to remove its index.

The upload limit is 8 MiB per file. The index still accepts up to 100 chunks,
PDFs up to 100 pages, and DOCX files up to 20 MiB after expansion. If a
reverse proxy enforces a request body limit, allow room for an 8 MiB file
plus multipart overhead. PDF extraction preserves page
numbers and requires a text layer. DOCX and UTF-8 TXT have no page references.
Original file bytes are discarded. Extracted text and vectors are retained
in PostgreSQL. Moving indexed metadata between companies is blocked. Previously saved Supervisor responses and citations follow the existing checkpoint retention policy.

## Verification

Run `python manage.py test documents` against a disposable PostgreSQL server
with pgvector binaries installed and a test role that can create the test
database and enable the extension. To test the Supervisor in real console
mode, create a synthetic document containing a unique phrase, index it and
ask a question about the phrase. Inspect the `rag.answer` result, citation
and task events. Repeat from a separate company to verify isolation.

See [Google's embedding guide](https://ai.google.dev/gemini-api/docs/embeddings)
for provider model and dimension details.


The disposable PostgreSQL smoke test indexed a synthetic TXT file with live
Gemini embeddings, then submitted a real-mode request through the Django
Supervisor console endpoints. The Supervisor completed rag.answer and
returned the expected answer with one verified citation. This exercised
the page and API through Django's HTTP test client.

The manual browser test also completed in real mode. The task result
displayed the expected synthetic answer and its verified quote. The
Events panel showed plan validation, task dispatch, and successful
completion.

Document clients can request persisted indexing status with
`GET /api/v1/documents/?include_index_status=true`. Each accessible row
then includes `index_status` and `indexed_chunks`. The status is
`not_indexed` when no chunks exist, `indexed` when all chunks use the
configured embedding space, or `stale` when any stored chunks are
incompatible. The indexing request returns failures separately and keeps
the previous index on failure. The default metadata response is unchanged.
