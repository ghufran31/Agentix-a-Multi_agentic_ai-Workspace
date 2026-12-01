# Dashboard and settings

The Manual Workspace dashboard at `/dashboard` shows workforce, projects,
documents and integration analytics for the active company. It links to the
existing AI Workspace and uses the same company selector as other Manual
Workspace pages.

| API | Use |
| --- | --- |
| `GET /api/v1/accounts/me/` | Account name and email on the profile page |
| `GET /api/v1/companies/` | Companies available to the authenticated user |
| `GET /api/v1/companies/<id>/members/` | Confirm the current company role |
| `GET /api/v1/companies/<id>/dashboard/` | Aggregated totals, breakdowns and operational summaries |

Dashboard requests show distinct loading, empty and error states. Switching
companies updates the analytics query. Writers can open the existing employee,
department, project and upload forms from the dashboard.

The Settings page at `/settings` controls the browser-local theme and active
company. Account and company links open their existing management pages. The
account profile is read-only. Theme and company preferences live in the browser.

See the [analytics contract](../dashboard_implementation/01_BACKEND_ANALYTICS.md)
and [dashboard implementation, browser checks and screenshots](../dashboard_implementation/02_FRONTEND_DASHBOARD.md).
