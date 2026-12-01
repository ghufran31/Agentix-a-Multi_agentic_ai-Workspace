# Manual Workspace authentication

The Manual Workspace uses the existing Django accounts API. The frontend
validates the safe profile before it opens protected routes. Signing in from
a protected route returns to it, and direct sign-in opens the dashboard.
A new account sees confirmation and a prefilled sign-in form. Registration
creates an account only. Company ownership begins when the user creates a
company through the company API.

## Backend API

| Method and path | Frontend behavior |
| --- | --- |
| `POST /api/v1/accounts/register/` | Sends username, email, password, password confirmation, and optional names. Shows validation or registration confirmation. |
| `POST /api/v1/accounts/login/` | Exchanges credentials for an access and refresh token pair. The browser verifies `/me/` before committing the local session. |
| `GET /api/v1/accounts/me/` | Verifies an existing session and displays username, name, email and join date. The Profile page can refresh the information. |
| `POST /api/v1/accounts/token/refresh/` | Shares one refresh operation across simultaneous 401 responses, stores the rotated pair, and retries each request once. |
| `POST /api/v1/accounts/logout/` | Clears browser tokens, profile, company selection and query cache. Attempts to blacklist the latest refresh token, including one returned by an in-flight rotation. |

The profile is read-only because the backend exposes only GET. An invalid
refresh clears the session. A temporary failure retains the stored refresh
token so the user can retry. The session generation prevents old requests
from restoring credentials or displaying a previous session after logout.
If revocation fails, the login screen indicates that local sign-out succeeded
and server-side revocation could not be confirmed.

Both JWTs remain in the existing browser-local storage to support the current
bearer-token backend contract. The client omits tokens and raw Axios errors
from its own authentication logs. Temporary revocation failures and refresh
timing across tabs still depend on the browser and the backend token lifetime.

## UI

Sign-in and registration share a minimal, responsive form layout with
accessible labels, password visibility, loading indicators, inline failures,
and theme switching. The profile uses the same visual language and presents verified
account information with a refresh action. Existing Manual Workspace
navigation and backend permissions apply.

## Verification

- `npm test` from `agentix_frontend` passed
  four scenarios covering shared rotation, invalid refresh, transient failure,
  and logout during rotation.
- A generated account on the isolated local Django API confirmed valid
  registration and sign-in, rejected bad credentials and password mismatch,
  verified authenticated profile data and a 405 for PATCH, returned an empty
  company list after registration, rotated the refresh token, and rejected
  both the replaced token and the logged-out token.
- Browser verification on the isolated API passed for the protected-route
  redirect and return, sign-in, verified reload, profile display, sign-out,
  registration and the handoff to first-company creation.
- The 23 Django accounts and companies regressions passed on disposable
  SQLite. Its API used the same Django views as the deployment. The named
  account was outside this synthetic test.

See [the backend accounts API](../modules/accounts.md) and
[Company Management](02_COMPANY_MANAGEMENT.md).

### Local API proxy

In the frontend PowerShell terminal, set the client base URL to a relative
origin and set the development proxy to the running local Django port.

```powershell
$env:VITE_API_BASE_URL = ''
$env:AGENTIX_DEV_API_TARGET = 'http://127.0.0.1:8140'
npm run dev -- --host 127.0.0.1 --port 5176 --strictPort
```

Open http://127.0.0.1:5176/. The proxy setting only affects Vite development.
