# Integrations Marketplace

The Manual Workspace Integrations page is a backend-driven marketplace.

## Route

```text
/integrations
```

## Components

- `IntegrationsPage`
- `ProviderCard`
- `ProviderLogo`
- `integrationPresentation`
- `WorkspaceCompanySelect`
- `ConfirmDialog`

## API Hooks

`src/api/integrations.js` provides:

- `useProviderCatalog(companyId)`
- `useGoogleHealth(companyId)`
- `useGoogleAuthorize(companyId)`
- `useGoogleReconnect(companyId)`
- `useGoogleDisconnect(companyId)`

Catalog and health queries are keyed by company ID and refresh when the active
company changes.

## State

Provider cards derive their UI from backend `implemented`,
`configuration_available`, `connection_status.connected`,
`health_status`, `email`, and `granted_capabilities` fields. The frontend does
not assume Gmail is connected.

## Controls

- Available: Connect Account
- Connected: Manage and Disconnect
- Reconnection required: Reconnect Gmail
- Configuration required: Configuration Required
- Coming Soon: Disabled button
- Connecting: Spinner

## OAuth

Gmail authorization opens Google's returned authorization URL in the browser.
The Django callback redirects back to `/integrations` with `oauth=success` or
`oauth=error&oauth_error=<code>`.

The page consumes these query parameters, displays an appropriate toast,
refreshes catalog and health, and removes callback parameters from the URL.

## Testing

Frontend Node tests cover provider search, tab/category composition, and
provider statistics. Vite build and lint are used for bundle and source
validation.
