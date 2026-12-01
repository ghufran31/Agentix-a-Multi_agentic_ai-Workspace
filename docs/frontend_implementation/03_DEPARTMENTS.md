# Department management

The Manual Workspace department directory is at `/workforce/departments`.
The page uses the same active company selection as Company Management.
Switching companies resets the department search and closes any edit form
or deletion review from the previous company.

## API integration

Every request goes through the shared authenticated Axios client.

| Method and path | Frontend behavior |
| --- | --- |
| `GET /api/v1/workforce/departments/` | Load the authorized department list and filter it to the selected company's ID. |
| `POST /api/v1/workforce/departments/` | Create with `company`, `name` and optional `description`. |
| `PATCH /api/v1/workforce/departments/<id>/` | Update the department's name and description. The form keeps the existing company association. |
| `DELETE /api/v1/workforce/departments/<id>/` | Delete a selected department after confirmation. |

The backend list is membership-scoped and does not expose a server search or
company filter. The page filters by company first, then searches names and
descriptions without case sensitivity. The list is sorted by department
name. Django validates writes and scoping. Confirmed owners, admins and
managers see write controls. Members see a read-only directory. A failed
role lookup disables write controls until the role can be verified.

Deleting a department cascades to employees in it. The dialog names the
department and explains the cascade before the user confirms. The browser
suite deletes synthetic records only.

[Workforce backend API](../modules/workforce.md)

## UI and fixes

- Responsive white and off-white surfaces, clear keyboard focus and
  accessible form labels.
- A separate retry state for company, permission and department request
  failures. A malformed list response displays an error.
- Distinct empty-directory and no-search-match states.
- Validated names, disabled duplicate submissions, inline errors and success
  feedback for changes.
- The existing Employees page can still use the shared department list hook.
  The selected-company filter is applied in the Departments page.

## Verification

Targeted Oxlint passed for the Departments page and its API module.

Authenticated REST checks on disposable PostgreSQL passed for listing,
creation, editing, deletion, member write denial and outsider isolation.
The browser passed creation, editing, search and company switching. It
showed the cascade warning before deletion. Deletion was exercised through
the authenticated API.
