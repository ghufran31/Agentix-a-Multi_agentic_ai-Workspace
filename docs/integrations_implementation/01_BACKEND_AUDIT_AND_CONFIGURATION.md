# Phase 01 - Backend Audit and Configuration

## Scope and Method

This is a read-only Phase 01 audit of the Agentix Django backend. It was
performed without live Google consent, live Gmail operations, migrations,
source-code edits, frontend changes, deployment, or destructive database
operations.

Relevant implementation and documentation reviewed:

- `agentix_backend/integrations/`
- `agentix_backend/orchestrator/core/gmail_agent.py`
- `agentix_backend/orchestrator/core/agent_registry.py`
- `docs/GMAIL_AGENT.md`
- `docs/GMAIL_API_GUIDE.md`
- `docs/GOOGLE_OAUTH_SETUP.md`
- `docs/modules/integrations.md`
- `docs/DATABASE_SCHEMA.md`
- `.env.example`
- `.env.production.example`
- `compose.production.yaml`
- Django settings and URL configuration

## Existing Implementation

### Providers

The implemented provider integration is Google, specifically Gmail. There is
no provider registry or provider-catalog API. Calendar, Drive, and Docs are
mentioned as future reuse candidates but have no implementation.

The legacy integrations surface supports provider metadata through an
arbitrary `provider` text field. It does not establish or verify external
connections.

### Authentication Methods

- Agentix authentication: JWT bearer authentication for REST API authorize,
  status, disconnection, and connection metadata endpoints.
- Google OAuth 2.0 Web Application flow:
  - Authorization URL from Google's OAuth v2 endpoint
  - Authorization code callback
  - PKCE-style state-derived code verifier/challenge
  - Short-lived signed-state database attempt
  - HTTP-only state cookie for browser callback correlation
  - Refresh-token grant for expired access tokens
- Gmail API bearer access:
  - Read scope for search, messages, threads, and local summaries
  - Send scope for SMTP-style MIME submission through Gmail

No API-key, basic-auth, service-account, or other external-provider
authentication is implemented.

### Gmail Capabilities

The Gmail specialist implements:

- `gmail.search`
- `gmail.get_message`
- `gmail.get_thread`
- `gmail.summarize`
- `gmail.compose`
- `gmail.resolve_employees`
- `gmail.send`

Sending and replies use Supervisor approval and bind the complete validated
send request to an operation key. The send adapter reserves a durable receipt
before submission and records successful Gmail message IDs.

### Reusable Components

The following components can be reused for future integrations:

- Company membership and role helpers from `companies.models.CompanyUser`
- Company-scoped connection metadata CRUD and object permissions
- The generic REST exception pattern `{ "code": "<error>" }`
- The Google OAuth state-attempt model and 10-minute expiry pattern
- The Fernet token-envelope implementation
- Automatic access-token refresh and scope checks
- Safe disconnect and remote-revoke behavior
- HTTP-only, callback-scoped OAuth state cookies
- Pydantic capability contracts and bounded input/output validation
- The Supervisor approval and durable operation-receipt pattern
- Existing employee lookup and company scoping patterns
- `httpx` timeout and provider-error mapping

## Database Verification

### Approved Connection Metadata

The existing `Connection` model maps to the approved `connections` table.

Fields:

- `company`: foreign key to `Company`
- `provider`
- `connection_type`
- `account_name`
- `status`, default `disconnected`
- `connected_at`

Ownership is company-scoped through `company_id`. A connection record does
not prove that an external provider was authenticated.

Migration `integrations.0001_initial` is applied to the development database.
It creates only the approved `connections` table.

### Google Operational Tables

Migration `integrations.0002_gmaildelivery_googleoauthattempt_googlegrant`
adds three operational tables outside the approved `connections` schema:

| Model | Purpose | Key ownership and relationships |
| --- | --- | --- |
| `GoogleGrant` | Stores one encrypted Google token envelope per user/company pair | Unique `(user, company)`; cascades with both |
| `GoogleOAuthAttempt` | Stores state digest, requested scope, and expiry | Bound to the initiating user and company |
| `GmailDelivery` | Stores durable send operation status and Gmail message ID | Unique `operation_key`, bound to user and company |

Migration `0002` exists and is **pending** on the development database; it
is not applied by this audit. No migrations were created or applied.

The test database used for the focused suite preserved an existing
`test_Agentix` database and the suite passed.

### Ownership

- `Connection`: owned by a company.
- `GoogleGrant`: owned by both a user and a company.
- `GoogleOAuthAttempt`: owned by the initiating user and company.
- `GmailDelivery`: owned by the submitting user and company.

OAuth begin/status/disconnect verify active membership in
`CompanyUser`. The `GoogleGrant` uniqueness constraint prevents multiple grants
for the same user/company pair.

### Stored Credentials and Account Details

The grant stores a single encrypted binary token envelope. The clear JSON
inside the envelope contains:

- Access token
- Refresh token
- Granted scopes
- Access-token expiry timestamp
- Verified Google account email

The access and refresh tokens are not separate database columns. The approved
`connections` table does not contain credentials or tokens.

OAuth attempts store only a SHA-256 digest of state, not the raw state. They
store the requested Gmail scope and a 10-minute expiry. Gmail delivery receipts
store operation status and an optional Gmail message ID; they do not store
attachment bytes or email body text.

### Encryption and Security

Positive findings:

- `GoogleGrant.encrypted_tokens` uses Fernet encryption.
- Token envelopes are base64/binary data at rest and tests verify the sample
  refresh token is not readable in the stored bytes.
- The encryption key comes from `GOOGLE_OAUTH_TOKEN_ENCRYPTION_KEY`.
- OAuth state is high-entropy and checked using constant-time comparison.
- State attempts expire after 10 minutes and expired attempts are removed.
- Attempts are consumed and replay is rejected.
- OAuth uses PKCE with S256 and includes `openid`, `email`, and the selected
  Gmail scope.
- Callback sets `Referrer-Policy: no-referrer`.
- The state cookie is HTTP-only, ten-minute, and scoped to the callback path.
- The cookie is `Secure` for HTTPS redirects.
- The redirect URI is validated to require HTTPS or localhost HTTP.
- Callback and status endpoints are cache-disabled.
- Google account email is accepted only after an identity request and
  `email_verified=true`.
- Access tokens are refreshed automatically less than 60 seconds before expiry.
- Invalid refresh grants can remove the local grant and require reconnection.
- Send operations require `gmail.send`, explicit approvals, validated
  recipients, and a durable receipt.
- Mail read results are bounded and summaries are local extraction rather than
  an external-model prompt.
- Production CORS disables credentialed cross-origin requests.

Security risks and gaps:

- `GOOGLE_OAUTH_TOKEN_ENCRYPTION_KEY` rotation has no migration or re-encryption
  workflow. Rotating it makes existing grants unreadable.
- No key-separation or external secrets manager integration is implemented
  beyond environment variables.
- The Fernet key and OAuth client secret are not independently validated for
  format at startup.
- The callback is public but relies on state, cookie, database attempt, and
  Google code exchange; this is appropriate but it does not bind the callback
  to an authenticated Agentix bearer session.
- OAuth attempt cleanup is not scheduled beyond begin-call cleanup and expiry
  filtering.
- The operational Google models are not registered in Django Admin.
- The approved `Connection` metadata is not synchronized with actual
  `GoogleGrant` status. It can be manually marked connected/disconnected.
- No grant-expiry, audit, or last-used timestamp exists outside the encrypted
  token JSON.
- No database/backup retention policy or key rotation policy is documented as
  an operational control.
- Production reverse proxy and log configuration must continue to exclude OAuth
  callback query strings and authorization payloads.
- Production SMTP settings are separate and are not evidence of Gmail OAuth
  delivery.

## API Verification

### Existing APIs

| Capability | Status | Route / behavior |
| --- | --- | --- |
| Available providers | Missing | No provider catalog or discovery endpoint |
| Legacy connection list | Exists | `GET /api/v1/integrations/` |
| Legacy connection create | Exists | `POST /api/v1/integrations/` |
| Legacy connection retrieve | Exists | `GET /api/v1/integrations/<id>/` |
| Legacy connection update | Exists | `PUT/PATCH /api/v1/integrations/<id>/` |
| Legacy connection delete | Exists | `DELETE /api/v1/integrations/<id>/` |
| OAuth initiate read/send | Exists | `POST /api/v1/integrations/google/authorize/` |
| OAuth callback | Exists | `GET /api/v1/integrations/google/callback/` |
| Connected accounts/status | Exists | `GET /api/v1/integrations/google/connection/?company_id=<id>` |
| Automatic token refresh | Exists internally | Uses the refresh grant before Gmail API calls |
| Dedicated token-refresh endpoint | Missing | Refresh is not an exposed public API |
| Reconnection | Partial | Call authorize again and consent for the same account/scope |
| Dedicated reconnect endpoint | Missing | No separate reconnect route |
| Disconnection | Exists | `DELETE /api/v1/integrations/google/connection/?company_id=<id>` |
| Grant revocation status detail | Partial | Disconnect reports `revoked`; status only reports connected/scopes/email |

### OAuth Initiation

`POST /api/v1/integrations/google/authorize/` requires a JWT and JSON containing
`company_id` and optional `access` (`read` or `send`, default `read`). It
returns `authorization_url` and sets the HTTP-only state cookie.

Only active company memberships are accepted. Unauthorized or unknown
company/user combinations return OAuth error codes rather than credentials.

### OAuth Callback

`GET /api/v1/integrations/google/callback/` accepts Google `state` and `code`
parameters and the browser's state cookie. Success returns `{ "connected":
true }`. Invalid state, consent failure, scope denial, token failure, and
identity failure are mapped to coded errors.

### Connected Account Status

`GET /api/v1/integrations/google/connection/?company_id=<id>` requires a JWT
and returns:

- `connected`
- `scopes`
- `email`

It does not expose access or refresh tokens.

### Legacy Connection Metadata Permissions

Company members may read legacy connection records. Owners, admins, and
managers may create, update, and delete. The queryset is company-member
scoped and foreign-company detail operations return 404.

### Missing API Behavior

Phase 02 should consider implementing or explicitly deciding:

- Provider catalog and provider capability metadata
- A public refresh endpoint or documented internal-only refresh contract
- A dedicated reconnect endpoint
- A connection-health/error endpoint independent of status
- Explicit synchronization between `connections` metadata and Google grants
- Pagination and filtering for connection/account lists
- An audit event or webhook for OAuth and revoke failures
- Provider-environment/configuration diagnostics that reveal no secrets

## Configuration Verification

### Django Settings

The settings read the following variables:

- `GOOGLE_OAUTH_CLIENT_ID`
- `GOOGLE_OAUTH_CLIENT_SECRET`
- `GOOGLE_OAUTH_REDIRECT_URI`
- `GOOGLE_OAUTH_TOKEN_ENCRYPTION_KEY`

`GOOGLE_API_KEY` is separate and is used for Gemini/RAG/LLM features, not as a
Google OAuth grant credential.

The OAuth helper requires all four OAuth variables to be populated and rejects
invalid redirect URIs. Missing OAuth configuration produces
`google_oauth_not_configured` with HTTP 503.

### Local Configuration Status

The local `.env` key presence audit found:

- `GOOGLE_OAUTH_CLIENT_ID`: absent/empty
- `GOOGLE_OAUTH_CLIENT_SECRET`: absent/empty
- `GOOGLE_OAUTH_REDIRECT_URI`: absent/empty
- `GOOGLE_OAUTH_TOKEN_ENCRYPTION_KEY`: absent/empty
- `GOOGLE_API_KEY`: populated
- Django secret and database settings: populated

Therefore, live local Google OAuth is not configured and the callback cannot
complete successfully until all four OAuth variables are supplied. No secret
values are reproduced in this report.

### Local and Production Callback URLs

Documented local callback:

`http://localhost:8000/api/v1/integrations/google/callback/`

Documented production pattern:

`https://<api-domain>/api/v1/integrations/google/callback/`

The exact backend host must match the configured redirect URI, Google Cloud
OAuth client registration, Django allowed hosts, and browser/proxy origin.
No production callback value was observed in a live deployment and no actual
Google client was tested.

### Production Configuration

`.env.production.example` and `compose.production.yaml` include all four OAuth
variables. Production settings:

- Force HTTPS redirects
- HSTS is enabled
- Secure session and CSRF cookies are enabled
- CORS credentialed requests are disabled
- The development Supervisor console is disabled

Production callback configuration must use HTTPS and an exact callback origin.
The Compose file passes OAuth variables into the backend container.

### Google Cloud Requirements

Required setup:

1. Create or select a Google Cloud project.
2. Enable the Gmail API.
3. Configure Google Auth Platform branding, support contact, and audience.
4. Add testing accounts while the external app is in Testing.
5. Declare and request:
   - `openid`
   - `email`
   - `https://www.googleapis.com/auth/gmail.readonly`
   - `https://www.googleapis.com/auth/gmail.send`
6. Create a Web application OAuth client.
7. Register the exact local or production callback URI.
8. Generate and protect a Fernet key.

The implementation requests `gmail.readonly` for read access and
`gmail.send` incrementally for sending. Reply operations require read plus
send access.

Gmail `readonly` is restricted and `send` is sensitive. External production
launch requires Google verification and security-assessment work as applicable.
Testing grants with Gmail scopes can expire after seven days. Workspace policy
and administrator restrictions may block consent or use.

## Testing and Database Verification

### Automated Tests

Command executed:

`python manage.py test integrations.test_google_oauth integrations.tests --keepdb --verbosity 1`

Result:

- 18 tests found
- 18 tests passed
- 0 failures
- Existing `test_Agentix` database was preserved
- No live provider request was made

The suite included mocked OAuth authorize/callback, encrypted grant storage,
state replay rejection, refresh, disconnect, send receipts, uncertain send
outcomes, approval rejection, compose, and Gmail reply MIME behavior.

Additional read-only checks:

- `python manage.py check`: passed, no issues
- `python manage.py makemigrations --check --dry-run`: passed, no model changes
- `python manage.py showmigrations integrations`: `0001_initial` applied,
  `0002_gmaildelivery_googleoauthattempt_googlegrant` pending
- Development PostgreSQL connectivity: passed
- Development database name: `Agentix`
- Database vendor: PostgreSQL

The test suite's first attempt without `--keepdb` correctly refused to recreate
an already-existing `test_Agentix` database. The rerun used `--keepdb` and
did not delete the test database.

No live callback, Google consent, Gmail search, Gmail send, token refresh
against Google's token endpoint, or remote revocation was executed.

## Findings and Recommended Phase 02 Scope

### High Priority

1. Apply the reviewed integration migration only in an approved Phase 02
   implementation run. The development database still lacks migration `0002`.
2. Confirm a real Google Cloud OAuth client and populate the four OAuth
   environment variables without committing values.
3. Perform an authorized synthetic-account consent test before production.
4. Add integration configuration validation or startup diagnostics that report
   missing variables and callback mismatches without exposing secrets.
5. Decide whether `connections` metadata should become a derived view or remain
   independent. It must not claim connectivity unless it reflects `GoogleGrant`.

### Medium Priority

1. Add a provider catalog endpoint or a stable server-side provider registry.
2. Add explicit reconnect API semantics or document the existing authorize
   repetition as reconnection.
3. Add dedicated token-health and refresh/status behavior. Automatic refresh
   should remain internal unless a public contract is approved.
4. Add operational visibility for token expiry, last refresh, remote revoke,
   and Gmail delivery errors without exposing credentials.
5. Register read-only operational models in Django Admin or an approved
   support interface if administrative inspection is required.
6. Implement a key-rotation and grant-migration procedure for
   `GOOGLE_OAUTH_TOKEN_ENCRYPTION_KEY`.
7. Add scheduled or bounded cleanup for expired OAuth attempts and old
   delivery records according to a retention policy.

### Lower Priority

1. Add provider-neutral interfaces for authorization, status, reconnect,
   disconnect, and token refresh.
2. Add Calendar, Drive, or Docs only after their approved schema, scopes,
   provider APIs, privacy controls, tests, and documentation are specified.
3. Add automated tests for invalid redirect URIs, missing config, revoked
   refresh tokens, scope expansion, cookie/path behavior, and remote revoke
   network failures.
4. Add secret, log, and backup handling controls before enabling production
   Gmail reads or sends.

## Phase 01 Exit Result

Phase 01 is complete. The existing backend is operational for metadata CRUD
and contains a substantial, mock-tested Google OAuth/Gmail implementation,
but the local Google OAuth variables are missing and
`integrations.0002_gmaildelivery_googleoauthattempt_googlegrant` remains
pending on the development database. Live authorization and Gmail delivery
remain unverified.
