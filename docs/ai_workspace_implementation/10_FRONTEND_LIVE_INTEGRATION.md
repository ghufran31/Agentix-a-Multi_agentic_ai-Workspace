# Frontend Live Workspace

Open **AI Agent Workspace** after signing in and selecting a company. Live mode uses the existing Django conversation API, Supervisor worker, and WebSocket endpoint. **Try demo** switches to a local simulation with a separate transcript that lasts until you leave demo mode.

## Setup

- Start Redis, Django ASGI, and the workspace worker. Apply migration `0005_workspace_run_approvals` and initialize LangGraph checkpoints. See the [streaming guide](09_LIVE_AGENT_EXECUTION_AND_STREAMING.md).
- Set `VITE_API_BASE_URL` to the backend origin when deploying the frontend separately. The socket uses that origin by default. Use `VITE_WS_BASE_URL` only if it differs. The production proxy must forward WebSocket upgrades and Django must allow the frontend origin.
- For Vite development, leave both frontend origins empty and set `AGENTIX_DEV_API_TARGET` to the local Django origin. Vite proxies `/api` and `/ws`.

## Behavior

The socket sends the access token in the authentication frame and uses the existing REST session refresh on expiry. It sends heartbeats and reconnects with backoff. Ordered event IDs deduplicate updates and let reconnects replay missed events. Refresh restores the last selected conversation for the signed-in user and company. REST restores messages and replay reconstructs the current workflow and pending approval.

The same task events feed the timeline and office characters. Live approval, rejection, and cancellation use authenticated REST actions. Changes and terminal responses arrive through the event journal. Cancellation cannot undo work that already started.

## Verification

All 27 frontend tests passed. The production build completed with the existing CSS at-rule and large-chunk warnings. The browser test authenticated to disposable PostgreSQL through Django and Redis, submitted one Groq-backed run, restored the saved reply and replayed the planner decision after refresh, and switched to the separate demo view.

The configured `openai/gpt-oss-120b` model used 3,042 tokens in one request. It asked which authorized project to use despite project ID 1 being supplied. Live specialist dispatch, token deltas, and approval controls were therefore unverified in that run. Automated coverage exercised the associated event and transport behavior.

## Follow-up verification

The Supervisor now resolves explicit project IDs in company scope before planning. Missing or foreign projects cannot supply trusted planner context. Workspace controls wait for the current conversation's replay to finish. Accepted approval and cancellation actions update controls immediately while the journal remains authoritative. Public response deltas are redacted before publication, and tool details and office status follow the specialist's actual task states.

The disposable browser lookup passed. The Database Agent returned project 1 with status `draft`. The browser displayed the completed agent, `get_project` tool, and specialist result. The journal recorded two response deltas. The run took 4.864 seconds from worker start to completion. Two Groq requests used 3,209 tokens in total (3,044 for planning and 165 for streaming).

The browser restored a pending approval after refresh. A mocked draft fed the real LangGraph checkpoint and project save adapter. Approval created one synthetic project and one receipt in 0.681 seconds after resume. A separate queued run was cancelled through the browser without starting the worker. Rejection, duplicate approvals and company isolation passed automated regression tests.

All 73 focused backend tests passed on disposable PostgreSQL and Redis. All 31 frontend tests passed. The production build and lint passed with existing warnings.

## Six-specialist verification

The focused frontend event tests cover all six specialist workstations, tool and result rows, reconnect replay, and final chat text. Research activity includes the executed search and page-reading tool names and up to three sources cited by validated findings. Gmail is available to the Workspace when Google OAuth is configured. Workspace Gmail capabilities are limited to search, reading messages and threads, and extractive summaries. Reads require the conversation owner's company-scoped OAuth grant.

This pass reused previously recorded live results and issued zero provider requests. The new Gmail tests use mocked Gmail responses. Live Gmail reads still require an authorized test account. No mail was sent.

The specialist suite passed 33 tests in 6.883 seconds, including real PostgreSQL and XGBoost ranking. The shared Workspace and Redis suite passed 16 tests in 21.729 seconds. Five focused frontend tests passed, including all six character state mappings. The Project approval regression verified that streamed findings match the saved transcript.
