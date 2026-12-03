# Live Agent Execution and Streaming

Start Redis and the ASGI server as described in [WebSocket infrastructure](08_WEBSOCKET_INFRASTRUCTURE.md). Apply the Django migrations and run `python manage.py setup_supervisor_checkpoints`. Start a separate worker with `python manage.py run_workspace_worker` from the backend directory. Use `--once` to process at most one queued run.

Submit `POST /api/v1/workspace/companies/<company_id>/conversations/<uuid>/runs/` with an authenticated JWT and JSON fields `request_id` (UUID) and `message`. Repeating the same ID and prompt returns the existing run. A conflicting request or another active run returns HTTP 409.

The worker leases a queued row using PostgreSQL row locking and runs the existing Supervisor with its PostgreSQL checkpointer. PostgreSQL stores the numbered events and final transcript. Redis notifies subscribers. Disconnects do not cancel work. If the worker stops mid-run, the running job is not replayed automatically.

Subscribe to `/ws/chat/` with `conversation_id` and optional `after_event_id`. Keep the last applied event ID. On reconnect, send it with the subscription. If the server sends `chat.replay_more`, send `{"type":"replay"}` for another page. IDs are increasing within each conversation and may have gaps.

Set `ack_replay: true` on a subscription to receive `chat.replay_complete` after the final backlog page. The frontend waits for this acknowledgement before enabling actions for the selected conversation.

Events include planning outcomes, validated task plans, scheduling, specialist dispatch, bounded result summaries, response deltas and a final outcome. Parallel events use the same ordered journal. Tool activity covers capability dispatch. Raw tool payloads and private reasoning are excluded. The worker summarizes validated specialist results and streams the summary in word batches through `response.delta`. It uses returned counts, record identifiers, mutation outcomes and key findings, and reports failed or blocked work. Detailed results stay in Agent Activity.

The live Supervisor handles greetings and capability help directly. Simple company directory lists and counts, and explicit project requirement, team and saved recommendation lists, go through authorized adapters without a planning model call. Other requests use the compact authorized capability catalog. Planner text cannot serve as a live result. If a model returns a direct answer or clarification without a validated plan, the Supervisor asks for more information using server-owned text. The registry, permissions, approval gates and event contracts continue to govern execution.

Matching cards use the same company-scoped employee and profile data used during scoring. The response preserves the original XGBoost score. Reasons describe observed skill overlap and role matches. Count-only requests use the adapter's total and hide the record table in chat when a total is available.

Explicit matching follow-ups use the conversation's verified checkpoint results. For example, rank employees, say “ok save that,” and review the save approval. After saving, “assign the first three” uses those saved recommendations and requires approval for any status change and each assignment. “Show the second employee” retrieves the selected employee through the Database Agent. These follow-ups use zero planning calls. A missing or ambiguous result prompts for clarification.

## Approvals and cancellation

Apply orchestrator migration `0005_workspace_run_approvals` before starting the worker. Workspace runs can request approval for `database.create_project` when the conversation owner is a company owner, admin, or manager. Other existing Workspace capabilities remain available under their existing grants.

- `approval_requested` is a persisted WebSocket event with the approval ID, task and capability, review details, and expiry time. The run waits in PostgreSQL while the worker processes other jobs. Replay recovers missed events. To recover the current request even after advancing the cursor, use authenticated `GET /api/v1/workspace/companies/<company_id>/conversations/<uuid>/runs/<run_id>/` and read `pending_approval`.
- Post `{"action":"approve","approval_id":"<id>"}` or `{"action":"reject","approval_id":"<id>"}` to the same run URL with `actions/` appended. The worker resumes the matching LangGraph checkpoint and publishes `approval_resolved`. Repeating the same accepted decision is safe. A conflicting decision returns HTTP 409. Rejection blocks the write and its dependents. The graph rechecks authorization and expiry on resume.
- Post `{"action":"cancel"}` to the actions endpoint. Queued and waiting runs cancel immediately. Running jobs record `run.cancel_requested` and stop at task or response-stream boundaries. Tasks that already crossed the dispatch boundary can finish. Cancellation does not roll back a committed write. A cancelled run's checkpoint is left intact, and the next run uses a fresh checkpoint thread. Persisted chat history stays available.
- Reading or acting on a run requires conversation ownership and current company membership. Changes use row locks, and approved project writes use the existing durable operation receipt.

## Verification

All 27 focused approval, run, socket, and checkpoint tests passed against disposable PostgreSQL and local Redis. With mocked AI responses, the real project adapter produced exactly one project and one receipt after duplicate approval submissions. Rejection and cancellation produced no project. Tests also verified reconnect replay, company isolation, and role checks.

The live smoke test used synthetic data in disposable PostgreSQL. It verified a Groq planner call, ordered WebSocket replay, duplicate submission handling and the saved final message. The planner returned without dispatching a specialist, so live task execution and response deltas remain unverified. The recorded Groq request used `openai/gpt-oss-120b` and 2,857 tokens (2,539 input and 318 output).

Verification: 23 focused tests passed against disposable PostgreSQL and Redis. Django system checks and `git diff --check` passed.
