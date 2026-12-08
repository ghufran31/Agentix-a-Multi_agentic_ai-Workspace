# Documents and RAG

The Manual Workspace Documents page uses the shared session and active
company selection. It lists and searches metadata for the selected company.
Confirmed owners, admins and managers can add, upload, re-index and delete.
Members can view the list. Django enforces the same permissions on requests.

## API integration

| Request | Frontend use |
| --- | --- |
| GET /api/v1/documents/?include_index_status=true | Load authorized metadata with persisted indexing status and chunk count |
| POST /api/v1/documents/ | Create metadata before indexing or save metadata on its own |
| POST /api/v1/documents/<id>/index/ | Upload a multipart file field or submit empty JSON to re-index stored text |
| DELETE /api/v1/documents/<id>/ | Delete metadata and its search index after review |

The opt-in list fields leave the default response compatible with existing
clients. Status is not_indexed, indexed, or stale according to the stored
chunks and the backend embedding configuration. Search matches visible
metadata. Semantic content retrieval continues to use the existing RAG agent.

PDF, DOCX, and UTF-8 TXT uploads follow the backend's 8 MiB limit. The UI
shows file transfer progress, then waits for indexing to finish. If indexing
fails after metadata creation, the form explains that the record was saved
and allows retrying against the same document. Index errors are reported
from the backend. Original bytes are discarded after extraction.

See [RAG backend setup](../RAG_AGENT.md) and
[Documents API](../modules/documents.md).

## Verification

Synthetic PDF, DOCX and TXT all indexed successfully through Django with
live Gemini and disposable PostgreSQL/pgvector. Tests also verified a
stored PDF page number, re-indexing, preservation of an existing index
after an invalid replacement, member write denial, outsider isolation
and deletion of chunks with the document. In the browser, a TXT upload
showed progress and reached Indexed, re-indexing returned HTTP 200,
search filtered the list, and the deletion review named the document.
The page also displayed a success notification after saving metadata.

The combined 37 Django Workforce and Documents tests passed, including
index status and backward-compatible metadata responses. The frontend
build, lint and all four existing session tests passed. Build and lint
reported existing warnings in shared and out-of-scope files.
