# Phase 04 - Frontend Marketplace and OAuth

## Scope

The Integrations page is a backend-driven marketplace for the Agentix Manual
Workspace. It replaces the previous generic connection metadata form and uses
the provider catalog and Google health APIs.

The frontend does not receive or store OAuth credentials or tokens.

## Implemented UI

- Premium three-column desktop card grid
- Responsive two-column tablet and one-column mobile layout
- Light and dark themes
- Provider search
- Category filters
- All Integrations, Connected, and Available tabs
- Connected, Available, and Coming Soon statistics
- Provider cards with logos, descriptions, capabilities, and controls
- Gmail OAuth loading, reconnect, connected, configuration, and disconnect states
- Smooth hover, press, focus, and tab transitions

Provider cards use reusable:

- `ProviderLogo`
- `ProviderCard`
- `integrationPresentation`
- existing `WorkspaceCompanySelect`
- existing `ConfirmDialog`

The generic "Add Integration" metadata form and its provider/account fields
were removed.

## Provider Catalog

The UI requests:

```text
GET /api/v1/integrations/providers/?company_id=<id>
```

Catalog entries drive provider name, description, category, capabilities,
implementation status, configuration availability, and connection status.
Gmail is the only implemented provider. Google Calendar, Google Drive,
Google Docs, Google Sheets, Trello, GitHub, Notion, and Discord are Coming Soon.

## Gmail OAuth Workflow

1. The user selects an active company.
2. The Connect Account or Reconnect Gmail button starts a loading state.
3. The frontend calls:
   - `POST /api/v1/integrations/google/authorize/`
   - `POST /api/v1/integrations/google/reconnect/`
4. The request contains only `company_id` and `access:"read"`.
5. The frontend assigns `window.location` to the returned
   `authorization_url`.
6. Google displays the official Agentix authorization page.
7. Django validates state and cookie, exchanges the authorization code, and
   stores the encrypted grant.
8. A browser callback redirects to the configured Agentix Integrations URL
   with `oauth=success`.
9. The frontend removes callback parameters, refreshes provider catalog and
   health, and displays the connected account email and granted capabilities.

Denied or failed callbacks return `oauth=error` and an optional
`oauth_error` code. The marketplace refreshes its real state and displays a
non-destructive error toast.

## Status APIs

Health is refreshed through:

```text
GET /api/v1/integrations/google/health/?company_id=<id>
```

The catalog and health responses determine:

- Available
- Connected
- Reconnection required
- Configuration required
- Coming Soon
- Expired/revoked/invalid grant

Automatic token refresh remains backend-only. The frontend never exposes or
stores token values.

## Disconnection

The connected card's Manage control reveals authorized capabilities.
Disconnect opens a confirmation dialog and calls:

```text
DELETE /api/v1/integrations/google/connection/?company_id=<id>
```

The frontend refreshes provider and health queries after success.

## Callback Return Flow

The backend supports a browser redirect through
`AGENTIX_FRONTEND_INTEGRATIONS_URL`.

Local example:

```text
http://127.0.0.1:5173/integrations
```

Production example:

```text
https://<frontend-domain>/integrations
```

JSON callback behavior is preserved for non-browser callback requests.
Successful browser callbacks redirect with `?oauth=success`; errors redirect
with `?oauth=error&oauth_error=<code>`.

## Verification

Automated frontend tests pass, including provider search, tabs, categories,
and real provider-state statistics.

The frontend production build passes. The build reports only the existing
Lightning CSS `@custom-variant` warning and a chunk-size advisory.

Frontend lint passes with existing unrelated React purity and unused-import
warnings.

Visual browser validation confirmed:

- Responsive Integrations route
- Active-company selection
- 9 provider cards
- 1 Gmail Available/implemented provider
- 8 Coming Soon providers
- Search, category, and tab controls
- Light/dark compatible styling
- Gmail reconnect/configuration state

Mocked OAuth callback browser-redirect coverage passes in the Django suite.
No live send, modify, or delete operation was performed.

Remaining live item:

- Complete Google consent with an authorized test account to create a real
  grant and verify the Gmail account email and read-only status in a live UI.
