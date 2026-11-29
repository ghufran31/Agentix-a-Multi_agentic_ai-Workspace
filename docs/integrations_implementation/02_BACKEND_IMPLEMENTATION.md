# Phase 02 - Backend Implementation

## Scope

Phase 02 adds a reusable provider catalog, provider health diagnostics,
reconnection, and Gmail/Google grant reconciliation to the existing
integrations backend. It does not implement external providers beyond Gmail,
does not upload or store files, does not expose credentials, and does not
perform live Google actions.

Implementation reference: [Phase 01 audit](01_BACKEND_AUDIT_AND_CONFIGURATION.md).

## Database

### Local Development Target

The implementation migration was verified and applied only to the local
development PostgreSQL database:

- Vendor: `postgresql`
- Database: `Agentix`
- Host: `localhost`
- Migration: `integrations.0002_gmaildelivery_googleoauthattempt_googlegrant`

The migration state after application:

```text
integrations
 [X] 0001_initial
 [X] 0002_gmaildelivery_googleoauthattempt_googlegrant
```

No duplicate models or additional migrations were created.

### Tables

| Table/model | Relationship and purpose |
| --- | --- |
| `connections` / `Connection` | Approved company-scoped legacy metadata |
| `integrations_googlegrant` / `GoogleGrant` | One encrypted OAuth grant per user/company pair |
| `integrations_googleoauthattempt` / `GoogleOAuthAttempt` | Short-lived, digest-only OAuth attempts |
| `integrations_gmaildelivery` / `GmailDelivery` | Durable approved Gmail send receipts |

The `google_grant_user_company` unique constraint is present on
`(user_id, company_id)`. `GoogleGrant`, `GoogleOAuthAttempt`, and
`GmailDelivery` cascade through their Django foreign-key relationships.
`Connection` continues to cascade through `company_id`.

`makemigrations --check --dry-run` reports no model changes.

## API Endpoints

All endpoints require an Agentix JWT unless otherwise stated.

### Provider Catalog

`GET /api/v1/integrations/providers/?company_id=<id>`

Response:

```json
{
  "providers": [
    {
      "id": "gmail",
      "display_name": "Gmail",
      "description": "Search, read, summarize, draft, and send Gmail with approval.",
      "category": "communication",
      "supported_capabilities": [
        "gmail.search",
        "gmail.get_message",
        "gmail.get_thread",
        "gmail.summarize",
        "gmail.compose",
        "gmail.resolve_employees",
        "gmail.send"
      ],
      "authentication_method": "google_oauth2",
      "implemented": true,
      "implementation_status": "implemented",
      "availability": "available",
      "configuration_available": true,
      "connection_status": {
        "connected": true,
        "authorization_status": "authorized",
        "health_status": "healthy",
        "scopes": ["https://www.googleapis.com/auth/gmail.readonly"],
        "granted_capabilities": ["gmail.read"],
        "email": "account@example.com"
      }
    }
  ]
}
```

The catalog includes Gmail, Google Calendar, Google Drive, Google Docs,
Google Sheets, Trello, GitHub, Notion, and Discord. Gmail is implemented.
All other providers return `implemented:false`,
`implementation_status:"coming_soon"`, and
`availability:"coming_soon"`.

Google providers share a reusable provider definition and status shape.
No provider entry exposes OAuth secrets or tokens.

### OAuth Authorization

`POST /api/v1/integrations/google/authorize/`

Request:

```json
{
  "company_id": 1,
  "access": "read"
}
```

`access` may be `read` or `send`. Read requests Gmail read-only scope. Send
requests Gmail send scope and is also used for reply workflows that require
both scopes.

Success:

```json
{
  "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?...",
}
```

The response sets the HTTP-only, callback-scoped OAuth state cookie.

### OAuth Reconnection

`POST /api/v1/integrations/google/reconnect/`

The request and response use the same authorization flow as authorize:

```json
{
  "company_id": 1,
  "access": "send"
}
```

```json
{
  "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?...",
  "reconnect": true
}
```

Reconnection is suitable for missing configuration, expired/revoked refresh
grants, or incremental Gmail send scope.

### OAuth Callback

`GET /api/v1/integrations/google/callback/?state=<state>&code=<code>`

The callback is public because Google redirects the browser to it, but it
requires the matching HTTP-only state cookie and database state attempt.
Success:

```json
{
  "connected": true
}
```

A successful callback saves the encrypted grant and synchronizes the legacy
Gmail connection metadata.

### Connection Status

`GET /api/v1/integrations/google/connection/?company_id=<id>`

Connected response:

```json
{
  "connected": true,
  "authorization_status": "authorized",
  "health_status": "healthy",
  "scopes": [
    "https://www.googleapis.com/auth/gmail.readonly"
  ],
  "granted_capabilities": ["gmail.read"],
  "email": "account@example.com"
}
```

Disconnected response:

```json
{
  "connected": false,
  "authorization_status": "disconnected",
  "health_status": "disconnected",
  "scopes": [],
  "granted_capabilities": [],
  "email": null
}
```

The status is derived from `GoogleGrant`, not the legacy `connections`
metadata. Legacy values cannot override actual OAuth authorization.

### Connection Health

`GET /api/v1/integrations/google/health/?company_id=<id>`

The response adds provider and reconnect information:

```json
{
  "connected": true,
  "authorization_status": "authorized",
  "health_status": "expired_access_token",
  "scopes": ["https://www.googleapis.com/auth/gmail.readonly"],
  "granted_capabilities": ["gmail.read"],
  "email": "account@example.com",
  "configuration_available": true,
  "provider": "google_gmail",
  "reconnect_required": false
}
```

Health statuses include:

- `healthy`
- `expired_access_token`
- `disconnected`
- `grant_unreadable`
- `error`
- `not_implemented`

Automatic access-token refresh remains internal to backend Gmail operations.
There is no public refresh-token endpoint.

### Disconnection

`DELETE /api/v1/integrations/google/connection/?company_id=<id>`

Success:

```json
{
  "connected": false,
  "revoked": true
}
```

When remote revocation is unavailable:

```json
{
  "connected": false,
  "revoked": false
}
```

The local grant is deleted in both cases. Legacy Gmail connection rows are
updated to `disconnected` and `connected_at` is cleared.

### Legacy Connection Metadata

Existing routes remain:

| Method | Route |
| --- | --- |
| `GET` | `/api/v1/integrations/` |
| `POST` | `/api/v1/integrations/` |
| `GET` | `/api/v1/integrations/<id>/` |
| `PUT/PATCH` | `/api/v1/integrations/<id>/` |
| `DELETE` | `/api/v1/integrations/<id>/` |

Legacy Gmail/Google records are reconciled from actual `GoogleGrant` state.
Creating or updating provider values equivalent to Gmail/Google cannot
manually mark a grant as connected. When a grant exists, metadata is
synchronized to the grant email and connected timestamp. When no grant
exists, status is forced to `disconnected`.

## Authority and Isolation

The verified `GoogleGrant` row is authoritative for authorization:

1. Membership of the authenticated user in `CompanyUser` is checked.
2. The `(user_id, company_id)` grant is loaded.
3. The encrypted envelope is decrypted server-side.
4. Required scopes are checked.
5. Access is refreshed internally when it expires.
6. Legacy `connections` metadata is synchronized as a display artifact.

A successful grant is isolated by both user and company. A user in another
company sees no account connection, even if another member of that company
has a grant.

## Security

Preserved controls:

- Fernet encrypted access, refresh, scope, expiry, and account email envelope
- Constant-time OAuth state comparison
- SHA-256 state digests in database attempts
- 10-minute state expiry
- One-time callback attempt consumption
- State replay rejection
- PKCE S256
- HTTP-only state cookie
- Secure cookies for HTTPS callback configuration
- Same-Site Lax cookie
- Callback cache disabling and `Referrer-Policy: no-referrer`
- Active-company membership checks
- Gmail send approval requirements
- Internal-only automatic refresh

APIs never return access tokens, refresh tokens, OAuth client secrets,
encryption keys, or raw callback secrets.

The existing send flow remains approval-gated. A disconnected, unreadable,
insufficient-scope, or revoked grant cannot bypass the Gmail send approval or
grant requirements.

## Configuration

Required environment variables:

- `GOOGLE_OAUTH_CLIENT_ID`
- `GOOGLE_OAUTH_CLIENT_SECRET`
- `GOOGLE_OAUTH_REDIRECT_URI`
- `GOOGLE_OAUTH_TOKEN_ENCRYPTION_KEY`

The Fernet key must be stable across restarts. Replacing it without a grant
migration makes existing grants unreadable and requires reconnection.

Exact local callback:

```text
http://localhost:8000/api/v1/integrations/google/callback/
```

Exact production callback shape:

```text
https://<api-domain>/api/v1/integrations/google/callback/
```

`<api-domain>` is replaced by the actual backend hostname only. The callback
scheme, hostname, port, path, and trailing slash must match the Google OAuth
Web client redirect URI exactly.

At the audit time, all four local OAuth variables were empty. No credentials
were invented or added. `GOOGLE_API_KEY` is separate and not an OAuth client
secret.

### Google Cloud Console

1. Create or select a Google Cloud project.
2. Enable Gmail API.
3. Configure Google Auth Platform branding, support contact, and audience.
4. Add test users while the app is in Testing.
5. Declare `openid`, `email`, `gmail.readonly`, and `gmail.send` in Data
   Access.
6. Create a Web application OAuth client.
7. Register the exact local or production callback URI.
8. Store the client ID, client secret, callback, and generated Fernet key in
   the ignored environment or production secret manager.
9. Complete restricted/sensitive scope verification steps before external
   production launch.

Generate a Fernet key locally only in a trusted terminal:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## Testing

Executed against the local PostgreSQL test database with `--keepdb`:

```text
python manage.py test integrations.test_google_oauth integrations.tests --keepdb --verbosity 1
24 tests passed
```

Coverage includes:

- Provider catalog and Coming Soon entries
- OAuth authorize and reconnect
- Callback encryption and replay rejection
- Legacy and Google grant synchronization
- Connection status and health
- Expired access-token state
- Revoked refresh-grant reconnection
- Unconfigured state
- Disconnection and remote revocation
- User/company isolation
- Gmail send receipts and uncertain outcomes
- Gmail send approval and rejection
- Gmail compose and reply MIME behavior
- Legacy connection CRUD and permissions

Django verification:

- `python manage.py check`: passed
- `makemigrations --check --dry-run`: passed
- Integration migrations: both `0001` and `0002` applied

No live Google consent, token exchange, Gmail search, Gmail send, or remote
revocation was performed.

## Files Changed

- Integration URL routing
- Google OAuth status, health, reconnect, and legacy reconciliation
- Provider catalog
- Gmail/Google-aware connection serializer authority
- Environment examples
- Google OAuth setup documentation
- Integration implementation report
- Development log

No migration was newly generated. No frontend, production, deployment,
provider implementation, or live credential configuration was changed.
