# Google OAuth setup

1. Create or select a project in the Google Cloud console.
2. In APIs & Services, open the library and enable Gmail API.
3. In Google Auth Platform, configure branding, support contact and audience.
   For an external app in Testing, add the Google accounts that will connect
   as test users.
4. Under Data Access, declare `openid`, `email`, and the Gmail scopes you
   intend to offer. Agentix requests `gmail.readonly` for search and reading
   and requests `gmail.send` when the user enables sending. Reply needs both.
5. Create a Web application OAuth client. Register these exact callback paths,
   using the actual backend host and port you run:
   - Localhost `http://localhost:8000/api/v1/integrations/google/callback/`
   - Production `https://<api-domain>/api/v1/integrations/google/callback/`
     with `<api-domain>` replaced by the exact HTTPS backend domain.
   Keep the host consistent throughout authorization. If you use 127.0.0.1
   instead, register and configure that exact URI.
6. Generate a Fernet key in a trusted terminal with the backend environment:
   `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
   Store the output in your secret manager. Keep the key stable across
   restarts. Replacing it without a grant migration requires reconnecting.

[Google OAuth web server setup](https://developers.google.com/identity/protocols/oauth2/web-server),
[Google Workspace consent setup](https://developers.google.com/workspace/guides/configure-oauth-consent).

| Variable | Value |
| --- | --- |
| `GOOGLE_OAUTH_CLIENT_ID` | Web application client ID from Google Auth Platform |
| `GOOGLE_OAUTH_CLIENT_SECRET` | Web application client secret |
| `GOOGLE_OAUTH_REDIRECT_URI` | Exact registered callback including trailing slash |
| `GOOGLE_OAUTH_TOKEN_ENCRYPTION_KEY` | Generated Fernet key |
| `AGENTIX_FRONTEND_INTEGRATIONS_URL` | Browser return URL and trusted OAuth handoff origin, for example `https://agentixx.duckdns.org/integrations` |

Use the ignored local environment file or environment variables. The Gemini
`GOOGLE_API_KEY` is independent. In Dokploy, set the four variables under
the backend Compose application's environment settings, use HTTPS and the
matching callback domain, and apply migrations through the normal startup.
Do not log the callback query string or authorization payload in the reverse
proxy. The development Supervisor console remains disabled in production.

For the separate DuckDNS frontend and API hosts, the React client requests a
short-lived, one-time handoff and submits it as a top-level POST to the API.
The API accepts the exact configured frontend origin and sets the first-party
OAuth state cookie before redirecting to Google. The Google callback URL stays
on the API host. For local testing, use the same host spelling in the browser,
Vite target, registered callback, and frontend return URL.

Google categorizes `gmail.send` as sensitive and `gmail.readonly` as
restricted. Confirm external production verification and the restricted-scope
security assessment requirements before launching. External Testing grants can
expire after seven days when Gmail scopes are included. Workspace admins can
also restrict app access. [Gmail scopes and verification](https://developers.google.com/workspace/gmail/api/auth/scopes),
[Google OAuth refresh token expiration](https://developers.google.com/identity/protocols/oauth2#expiration).

Use the [Gmail API guide](GMAIL_API_GUIDE.md) to connect, check status and
disconnect. Calendar, Drive, and Docs can reuse the grant infrastructure when
their scope and API contracts are implemented.
