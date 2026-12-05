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

Reuse the existing `GOOGLE_API_KEY` for embeddings. Django applies the
defaults below when overrides are absent or blank. Set an override only
when you need to change a default. Gemini receives extracted text. The
[generation gateway](llm_implementation/02_OPENROUTER.md) sends the selected
chunks and question to the configured specialist model.
Use synthetic documents for provider testing and follow your data policy
before sending company material to either provider.

| Variable | Default |
| --- | --- |
| `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS` | `gemini`, `gemini-embedding-2`, `768` |
| `EMBEDDING_REQUEST_TIMEOUT`, `EMBEDDING_MAX_RETRIES` | 30 seconds, 3 retries for transient failures |
| `EMBEDDING_RPM_LIMIT`, `EMBEDDING_TPM_LIMIT`, `EMBEDDING_RPD_LIMIT` | 100, 30000, 1000 |
| `RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP` | 900, 120 characters |

Limits are per process, use rolling windows and estimate tokens from UTF-8
byte counts. They do not represent Gemini project quota. HTTP 429 stops
the operation immediately. A failed replacement retains the earlier index.
Chunks from an incompatible model or embedding space are excluded until
re-indexed. Re-upload the original file to change its chunk boundaries.

## API

Use the existing JWT bearer authentication. List and create metadata at
`/api/v1/documents/`. An owner, admin or manager can send
`POST /api/v1/documents/<id>/index/` with a multipart field named `file`.
It returns the document ID and indexed chunk count. Resubmitting identical
bytes with the same model and chunk settings reuses the existing index.
Send an empty JSON object to regenerate embeddings from indexed text.
Delete the metadata using `DELETE /api/v1/documents/<id>/` to remove its index.

The upload limit is 5 MiB and 100 chunks. PDF extraction preserves page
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
