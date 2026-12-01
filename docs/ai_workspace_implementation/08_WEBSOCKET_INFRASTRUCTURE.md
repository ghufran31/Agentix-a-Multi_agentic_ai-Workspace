# Workspace WebSocket infrastructure

Start Redis with `docker compose -f compose.local.yaml up -d redis` from the
repository root. With the project's Python environment active, run
`python -m uvicorn config.asgi:application --host 127.0.0.1 --port 8000 --ws websockets-sansio --ws-max-size 8192 --log-level warning`
from `agentix_backend`. The route is `/ws/chat/`. Production Compose runs
Uvicorn and keeps Redis on an internal network. Use `wss://` and pass upgrades
through the reverse proxy. `REDIS_URL` selects the channel layer and
`WEBSOCKET_ALLOWED_ORIGINS` lists exact browser origins. Production defaults
combine the configured HTTPS CORS origins and API hosts.

## Protocol

- Authenticate with an existing JWT access token. Non-browser clients can use
  an `Authorization: Bearer ...` header. Browsers send
  `{"type":"authenticate","access_token":"..."}` as the first frame within
  five seconds. Cookies, refresh tokens, and URL query strings are rejected
  as authentication methods.
- After `chat.ready`, send `{"type":"subscribe","conversation_id":"<uuid>"}`.
  One subscription is active per socket. Acknowledge or reject through
  `chat.subscribed` or `chat.error`. Send `unsubscribe` to leave the group.
- Send `{"type":"ping"}` for an application heartbeat. The server replies
  with `chat.pong`. On connection loss, reconnect with backoff, authenticate
  with a valid token, and resubscribe with the last applied event ID. See the
  [streaming protocol](09_LIVE_AGENT_EXECUTION_AND_STREAMING.md) for durable
  replay. Use REST history to refresh stored messages.
- Server events have `conversation_id`, `run_id`, `event_type`, a timezone-aware
  ISO `timestamp`, and `data`. Connection events can have null IDs.
  Trusted backend code can use `publish_workspace_event` for live delivery.
  Membership and ownership are checked on subscribe and before delivery.
  Expired access tokens close the socket.

The transport neither invokes LangGraph nor changes messages. Redis is used
for transient delivery. PostgreSQL remains the transcript store.

## Verification

The pending conversation migration was applied to the verified local
`Agentix` PostgreSQL database at `::1`. All eight focused tests passed with
disposable PostgreSQL and real Redis. A separate Uvicorn client verified authenticated
subscription, heartbeat, cross-process delivery and reconnect. Compose
validation and dependency checks passed.
