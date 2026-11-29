# Gmail integration API guide

The connection endpoints live under `/api/v1/integrations/google/`.
Use an Agentix JWT bearer token for authorize, status and disconnect.
Use the same browser and backend host between authorize and callback.
Keep the HTTP-only state cookie from the authorize response. For example,
make an authenticated same-site fetch, allow credentials, then open the
returned URL in that browser. For the separately hosted frontend, serve the
connect screen on the backend origin or proxy the OAuth routes on the same
origin and register that callback. Production CORS does not accept credentialed
cross-origin requests. The cookie is scoped to the callback and
expires in ten minutes.

| Method and path | Input | Success |
| --- | --- | --- |
| `POST authorize/` | `{"company_id": 1, "access": "read"}` | `{"authorization_url": "https://accounts.google.com/..."}` |
| `GET callback/` | Google sends `state` and `code` in the query, and the browser sends its state cookie | `{"connected": true}` |
| `GET connection/?company_id=1` | Company ID query parameter | `{"connected":true,"scopes":["…"],"email":"test@example.com"}` |
| `DELETE connection/?company_id=1` | Company ID query parameter | `{"connected":false,"revoked":true}` |

Additional routes:

| Method and path | Purpose |
| --- | --- |
| `GET /api/v1/integrations/providers/?company_id=1` | Provider marketplace and Gmail status |
| `POST /api/v1/integrations/google/reconnect/` | Restart authorization or request incremental scope |
| `GET /api/v1/integrations/google/health/?company_id=1` | Safe configuration and grant-health diagnostics |

Set `access` to `send` to request incremental permission. Select the same
Google account when you intend to add a scope to an existing grant. Status
reports the saved grant. The next provider request can determine that a grant
has been revoked. Disconnect removes the local grant even if remote revocation
fails. If `revoked` is false after disconnecting, remove access in your Google
Account settings. Revocation can affect other Google grants for the same app
and account. [Google revocation guide](https://developers.google.com/identity/protocols/oauth2/web-server#tokenrevoke).

## Postman and Supervisor

1. Obtain an Agentix access token from the existing login API. Store it in a
   private Postman variable. Call authorize with the JWT and JSON body.
2. In the browser that will follow the consent flow, use the integration
   authorize request with the same JWT and store the returned cookie via the
   normal browser response. A Postman cookie jar does not automatically
   carry the cookie into a separate browser. Complete consent using that
   browser's returned URL. Keep the state, callback URL and JWT private.
3. Back in Postman, send GET status and confirm the account and scopes.
4. Exercise mailbox operations in the existing development Supervisor
   Console. Its session-authenticated endpoints are under
   `/dev/supervisor/api/v1/conversations/`.
   - POST the collection with `{}` to obtain `thread`.
   - POST `<thread>/messages/` with `{"message":"Search my Gmail for subject:Synthetic test","request_id":"<uuid>"}`.
   - GET `<thread>/execution/` for the plan, task outputs and pending approvals.
   - GET `<thread>/messages/` for history and `<thread>/events/` for SSE.
   - POST `<thread>/approval/` with `{"approval_id":"…","execution_id":"…","approved":false}`
     to test safe rejection. Use the console UI to review before approval.
     Session POSTs require the normal CSRF cookie and header.
5. DELETE connection and confirm a subsequent GET returns `connected:false`.

An attachment is an object with `filename`, `content_type` and
`content_base64`, with at most three attachments and 12,000 base64 characters
each. The approval shows their verified digest and metadata. Gmail sends
occur only through the Supervisor's authorized approval path.

## Troubleshooting

| Error | Check |
| --- | --- |
| `redirect_uri_mismatch` | Register the exact scheme, host, port, path and trailing slash |
| `google_invalid_state` | Restart authorize in the same browser and use the latest consent URL |
| `google_oauth_not_configured` | Check all four OAuth variables and the Fernet key |
| `google_scope_required` | Reauthorize with the needed access |
| `google_reconnect_required` | Reconnect after revocation or token expiry |
| `gmail_delivery_unconfirmed` | Check Gmail Sent before approving a new operation |
| `rate_limited` | Wait for Gmail quota to recover. Review Sent before retrying a delivery |

[Gmail list messages](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list),
[Gmail thread APIs](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.threads),
[Google OAuth errors and consent](https://developers.google.com/identity/protocols/oauth2/web-server).
