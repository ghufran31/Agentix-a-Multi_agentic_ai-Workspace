# Skills and Employee AI Profiles

The Skills directory at `/workforce/skills` uses the shared active company.
It lists and searches the company's skills and supports creating, editing,
and removing them. The employee-name link opens the AI profile and skill
assignments at `/workforce/employees/<id>/profile`. If it belongs to another
accessible company, the page asks the user to switch to that company.

## API and permissions

| Operation | Endpoint |
| --- | --- |
| List and create skills | `GET, POST /api/v1/workforce/skills/` |
| Edit and delete a skill | `PATCH, DELETE /api/v1/workforce/skills/<id>/` |
| View and manage an AI profile | `GET, POST, PATCH, DELETE /api/v1/workforce/employees/<id>/profile/` |
| List and assign employee skills | `GET, POST /api/v1/workforce/employee-skills/` |
| Edit and remove an assignment | `PATCH, DELETE /api/v1/workforce/employee-skills/<id>/` |

Company members can read. Verified owners, admins and managers have write
controls, and Django enforces access and same-company relations on the
requests. The UI only offers currently unassigned skills from the selected
company. Deleting a catalog skill removes its assignments, and the
confirmation states that consequence.

Profile cards show job title, education, years of experience, performance,
workload, previous project score, completed projects, availability and
employment status. Skill rows show proficiency and years of experience.
The UI displays API numbers without inventing units or score scales. It
distinguishes a missing profile from request failures.

## Verification

Before frontend implementation, a disposable in-memory Django database and
DRF APIClient verified JWT sign-in, profile/skill/assignment CRUD, duplicate
profile rejection, member read-only access and outsider scope denial using
synthetic records and the real API views. Targeted Oxlint passed for the
changed workforce frontend files. Combined browser verification is tracked
with the Manual Workspace batch.

See [Workforce backend API](../modules/workforce.md).
