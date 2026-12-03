# Project Management

The Manual Workspace project directory uses the shared active company.
Switching companies resets project search and the creation form. Project
details identify the project company and check the signed-in user's
membership in that company, including when opening a direct link.

## API integration

| Resource | Supported frontend operations |
| --- | --- |
| `/api/v1/projects/` | List and create. Search is local to the selected company. |
| `/api/v1/projects/<id>/` | View, edit name, description, status, priority and dates, and delete after review. |
| `/api/v1/projects/<id>/requirements/` | List and create requirements with skills, roles, priority and deadline. |
| `/api/v1/projects/<id>/requirements/<requirement_id>/` | Update and delete a requirement. |
| `/api/v1/projects/<id>/members/` | List and create employee or AI agent assignments. |
| `/api/v1/projects/<id>/members/<member_id>/` | Update and delete assignments. |

Only confirmed owners, admins and managers see write controls. Candidate
selectors use the project's company for employee departments and AI agent
records. Assignment requests send exactly one candidate. Django checks
permissions and candidate company independently. The Recommendations link
opens the separate module with the current project selected.

The project editor sends optional dates as null when blank and keeps dates
in the user's calendar day across browser time zones. Status and priority
offer suggestions while accepting the backend's non-enumerated values.
The editor leaves the project's company association in place. Existing
project list and assignment hooks remain compatible with other workspace
pages.

## Interface

- Responsive light and dark card and list views with sortable, combined
  search, status and priority controls.
- Company-wide project totals and active, completed and overdue counts
  calculated from API records before filtering.
- Calendar-aware deadline indicators and separate requirements and team views.
- Separate project, requirement and assignment forms with inline errors.
- Loading and retry states for list and permission requests.
- Review before deletion and notification after successful writes.

## Verification

Authenticated HTTP checks against disposable Django passed for project,
requirement and assignment creation, listing or retrieval, editing and
deletion. Checks also covered nullable dates, anonymous 401, outsider 404,
cross-company employee rejection, the exactly-one-candidate rule, AI agent
assignment, and read-only member access with HTTP 403 for writes.
The test used synthetic records and deleted the temporary project and nested
records. Focused Oxlint passed for the Projects API and UI.

See [Projects backend API](../modules/projects.md).
