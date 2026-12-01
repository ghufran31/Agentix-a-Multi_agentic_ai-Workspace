# Frontend Dashboard

The Manual Workspace dashboard uses one company-scoped analytics query.
Its query key includes the authenticated user ID and active company ID.
The Axios session client forwards authentication and the query abort signal.
Company changes select another query and never display a previous company's data.

## Layout

- The header shows today's date, the active company, verified membership role
  and the existing workspace selector.
- KPI cards link to Employees, Departments, Projects and Documents.
- Accessible labels and exact counts accompany dependency-free horizontal
  bars and an SVG availability donut. Empty series display a message.
- Recent projects and deadlines link to existing project details. Integrations
  reuse provider marks for recognized services and a generic icon otherwise.
- Writers see create actions that are scoped to the selected company.
  The dedicated AI Workspace entry links to the existing workspace.
- Skeletons include a reduced-motion alternative and request errors offer retry.
  Light and dark surfaces adapt from a single column to multiple columns.

## API

The dashboard reads GET /api/v1/companies/<id>/dashboard/. The server owns
counts, bounds on recent rows, and distribution buckets. The browser renders
the resulting values without downloading employee or project collections for
aggregation. See [backend analytics](01_BACKEND_ANALYTICS.md) for the contract.

## Verification

The real browser rendered the Cedar fixture, switched to Harbor's empty view
with zero counts and no create actions, and switched back to Cedar. All four
create or upload shortcuts opened their forms. Integrations and AI Workspace
opened their existing pages. The viewport checks at 1440, 768 and 390 pixels
found no horizontal page overflow. The light and dark theme toggle worked.

The frontend build and lint completed, and all 7 frontend tests passed.
The build reported bundle-size, CSS directive and dependency warnings, and
lint reported warnings from the existing 3D component.

![Desktop dashboard in light mode](dashboard-desktop.jpg)

![Mobile dashboard in dark mode](dashboard-mobile.jpg)
