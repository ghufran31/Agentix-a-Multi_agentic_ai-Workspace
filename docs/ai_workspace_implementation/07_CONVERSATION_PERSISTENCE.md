# Conversation persistence

The AI Workspace stores private demo transcripts in PostgreSQL. Each
conversation belongs to the authenticated user and selected company. A
current company membership is required on every request, independently of
whether another person in the same company knows the conversation ID.

## REST API

Base path is `/api/v1/workspace/companies/<company_id>/conversations/`.
The API uses the existing JWT authentication.

| Request | Behavior |
| --- | --- |
| `GET /` | Cursor-paginated conversation list, 25 per page |
| `POST /` | Create with optional `title`. Defaults to New chat. |
| `GET /<id>/` | Get one conversation |
| `PATCH /<id>/` | Rename with `title` |
| `DELETE /<id>/` | Delete the conversation and its messages |
| `GET /<id>/messages/` | Cursor-paginated history, newest first, 30 per page |
| `POST /<id>/messages/` | Append `client_id` (UUID), `role` and `content` |

Replaying the same message UUID and payload returns the saved message. Reusing
the UUID with different content returns HTTP 409. The assistant role is a
demo display label. These transcripts are not trusted execution state.

Apply the Django migrations before starting an updated preview. The existing
LangGraph checkpoints and console journal remain dedicated to execution and
are not used as transcript storage. Only saved messages persist. Demo
activity, tool details, approvals and in-progress runs remain tab-local.

## Verification

Three authenticated API tests passed against disposable PostgreSQL, covering
CRUD, user/company isolation, membership removal, cursor pagination and
idempotent append. All 24 frontend tests passed. Browser verification
reopened both sides of a renamed conversation after refresh and after signing
out and back in with the synthetic preview account.
