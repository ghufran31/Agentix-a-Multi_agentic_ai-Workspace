# Company management

The Manual Workspace Company page at `/company` lists companies visible to the
signed-in user, displays the selected company, shows its members, and lets
owners edit company details. An account can create one company and can also
belong to companies owned by other users.

## API integration

All requests use the shared authenticated API client and the existing Django
company routes.

| Request | Frontend behavior |
| --- | --- |
| `GET /api/v1/companies/` | Load accessible companies and populate the Active company selector. |
| `GET /api/v1/companies/<id>/` | Load the selected company’s authorized server record. |
| `GET /api/v1/companies/<id>/members/` | Show member names and roles and identify the signed-in user’s role. |
| `POST /api/v1/companies/` | Create the company, select it, and refresh the list. Django assigns ownership. |
| `PATCH /api/v1/companies/<id>/` | Save name, industry, description, email, phone and address for a confirmed owner. |

The PATCH response contains editable fields only. The cache merges those fields
into the full company record, retaining the ID and read-only metadata. Company
queries are keyed by authenticated user and company ID. Selection is in memory
for the current session and only resolves to an accessible company. Signing
out clears selection. Other Manual Workspace modules retain their existing
company behavior, including any first-company defaults.

## UI and permissions

- The switcher, overview, forms and member list use responsive cards, clear
  labels, keyboard-visible focus and existing theme tokens.
- The page distinguishes loading, unavailable company data, empty membership,
  and create or edit validation errors. Save shows progress and duplicate
  submissions are disabled while a request is pending.
- Editing is visible to a confirmed company owner. Creator metadata alone
  does not grant write permission. Admin, manager and member roles can view
  the company. Django enforces authorization and cross-company isolation.
- Employee and project counts use existing read APIs and include only
  records associated with the selected company.
- Company deletion, invitations, ownership transfer and role changes have no
  corresponding backend endpoints in the current contract.

See [Companies backend API](../modules/companies.md).

## Verification

Targeted Oxlint passed for the company API, store and page. Live HTTP checks
against the disposable Django instance backed by in-memory SQLite verified the following.

- The unauthenticated list returned HTTP 401.
- A user with access to two companies saw both and had a distinct role in each.
- A member update returned HTTP 403. An outsider received HTTP 404 for detail,
  member listing and updates.
- A freshly registered account had no companies. Company creation returned
  HTTP 201, created an owner membership and retained the authenticated creator.
- Owner update returned HTTP 200, and a subsequent detail request confirmed the
  change. A second creation attempt for that creator returned HTTP 409.

The API checks used synthetic accounts and wrote only to the disposable
database. The combined browser test verified a company switch between owner
and member roles, confirmed the member had no edit control, saved an owner
edit and checked it after reload, and created a company for a newly
registered account. The browser confirmed owner access on the new company.
Frontend build and lint passed with existing warnings outside these modules.
