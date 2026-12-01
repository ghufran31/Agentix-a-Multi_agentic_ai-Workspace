# Dashboard backend analytics

Use GET /api/v1/companies/<id>/dashboard/ with the existing JWT bearer
authentication. Each authenticated company member can view the aggregate
dashboard. Nonmembers receive HTTP 404, including a Django superuser without
a membership in that company. Guests receive HTTP 401. The route only reads
data, and the existing entity-level endpoints continue to enforce writes.

## Response contract

| Field | Shape and semantics |
| --- | --- |
| totals | Integer employees, departments, projects and documents counts |
| department_distribution | Array of id, name and count, including departments without employees |
| availability_distribution | Array of key and count for available, partially_available, unavailable and unknown |
| employment_distribution | Array of key and count for active, inactive, on_leave and unknown |
| workload_distribution | Array of key and count for under_50, from_50_to_99, at_least_100 and unknown |
| project_status_distribution | Array of key and count for stored status groups, combined case-insensitively |
| recent_projects | Up to five records with id, name, status, deadline and created_at, newest first |
| upcoming_deadlines | Up to five project records in the same shape, due today or later |
| connected_integrations | Array of id, provider and account_name for connections recorded as connected |
| document_indexing | Integer indexed, stale and not_indexed document counts |

Project deadlines are ISO dates or null. Creation dates are ISO timestamps.
Upcoming deadlines are sorted by deadline then ID and exclude projects marked
complete, completed, cancelled or canceled. The documented project model uses
free-text status values. A blank custom status is grouped under an empty key.

The workload buckets use boundaries below 50, from 50 inclusive to below 100,
and 100 or higher. In particular, 99.99 falls in from_50_to_99. Missing
profiles count as unknown in the workforce distributions. Unrecognized
availability or employment values also count as unknown. The integration list
reflects stored connection metadata. Gmail and legacy Google rows return a
null `account_name` because the legacy integration record can contain a
personal mailbox address. The endpoint exposes no OAuth grants or credentials
and makes no provider health checks.

Document status matches the Documents module. An empty chunk set is not
indexed. A document is indexed when every chunk uses the current embedding
space and is stale when a stored chunk is incompatible. An empty company gets
zero totals, zeroed profile categories, and empty project, department and
integration lists.

## Query design and verification

The endpoint uses a fixed budget of eight database reads after authentication,
verified with the Django query counter. Conditional counts calculate workforce
distributions in one aggregate. The department and project queries aggregate
server-side. Document indexing uses existence checks by document ID and excludes
the vector and document text from the response. Recent and upcoming queries
fetch at most five records each. There is no model or migration change.

Run python manage.py test companies.test_dashboard from the backend directory
against a disposable database. Coverage includes actual JWT authentication,
empty companies, cross-tenant access, member access, documented charts,
deadline eligibility, integration filtering, document compatibility and the
query budget.

On disposable PostgreSQL, Cedar Analytics returned 6 employees, 3 departments,
3 projects, 3 documents, 2 deadlines, and one document in each indexing state.
The empty Harbor company returned zero totals. The Harbor owner received HTTP
404 for Cedar and HTTP 200 for Harbor. Five local Cedar HTTP samples took 88–117
ms each. These timings use a small synthetic dataset and include JWT and HTTP
overhead.
