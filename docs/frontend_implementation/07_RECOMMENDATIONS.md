# Employee recommendations

The Manual Workspace page at `/recommendations` lists saved candidates for
a project in the selected company. Project details can link directly to
`/recommendations?project=<id>`. The selector resolves the requested project
only within the active company. Ranking order is ascending rank, with
descending stored score and ID as tie-breakers.

## API integration

| Request | Behavior |
| --- | --- |
| `GET /api/v1/recommendations/projects/<project_id>/` | Read saved recommendations for an accessible project |
| `POST /api/v1/recommendations/` | Add an employee or AI agent recommendation with a rank and decimal score |
| `PATCH /api/v1/recommendations/<id>/` | Update the candidate, rank, score, role, reason or status |
| `DELETE /api/v1/recommendations/<id>/` | Delete a saved recommendation after review |
| `GET /api/v1/projects/<project_id>/members/` | Check whether the candidate already has a team assignment |
| `POST /api/v1/projects/<project_id>/members/` | Assign one candidate and prefill the recommended role |

Owners, admins and managers with a verified membership can write.
Members have read-only access. The backend enforces the project company
and accepts exactly one of `employee` or `ai_agent` per record or assignment.
The frontend disables assignment for candidates already on the loaded team.
Update and removal of team assignments belong to Project Management.
Deleting a recommendation leaves the project and any assignment intact.

## Data and UI

The page resolves candidate names with authorized workforce and agent data.
Current availability comes from the employee's AI profile. Current skill
overlap compares employee skill assignments with the project's saved
requirement terms. This comparison can change after a recommendation is
saved and does not explain model behavior. The stored decimal score is
shown without assuming it is a percentage or a probability.

The responsive list has distinct loading, empty and error states. Recommendation
mutations refresh project-scoped recommendation caches. Assignment updates
the shared project team cache. The form validates the score shape and uses
the backend's editable fields.

The documented Recommendations REST API stores records. The model runs
inside the existing Matching Specialist and Supervisor, with no Manual
Workspace REST route that generates or saves a live ranking. This UI
offers a record editor and team assignment flow.

## Verification

- The isolated Django Recommendations and Matching suites passed 25 tests.
  The matching fixture used real employee and project records and verified
  real XGBoost scores against independent inference.
- Authenticated requests against the disposable Django API passed for
  listing, creation, exact decimal update, deletion, member read/write
  boundaries, outsider isolation and creating and removing a project
  assignment on a synthetic project.
- Targeted Oxlint passed for the recommendation page, components and API
  hooks. Combined browser results are tracked by the workspace coordinator.

[Recommendations API](../modules/recommendations.md) ·
[Projects API](../modules/projects.md) ·
[Employee Matching Specialist](../orchitecture_agent_docs/matching_agent.md)
