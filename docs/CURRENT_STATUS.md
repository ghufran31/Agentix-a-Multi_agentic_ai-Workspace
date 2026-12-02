# Current status

Updated: 2026-12-02

## Supervisor Database capability expansion · Phase 01

Completed the approved Phase 01 expansion: 31 company-scoped Database
adapters now cover project list/update/delete, employee CRUD, employee AI
profile CRUD, employee-skill assignment operations, department CRUD, skill
CRUD, and company AI-agent CRUD. The Supervisor registry contains 44
capabilities. Strict schemas, active-membership and writer-role checks,
approval-gated mutations, destructive reviews, and durable idempotency
receipts are in place. The approved business schema and existing project
retrieval/creation contracts are unchanged.

Initial offline verification passed 62 tests with one environment-dependent
skip on SQLite; a previous single live Groq read returned a synthetic
company-scoped department (2,359 tokens; 2.894 seconds). After PostgreSQL
became available, migrations 0004 and 0005 were applied as prerequisites and
0006 was applied to `Agentix`. All were verified as applied, including the
internal receipt table.

The committed registry baseline is 13 capabilities, not 10: two existing
Database operations plus 11 other capabilities. Adding 31 new Database
capabilities produces 44. The focused PostgreSQL capability and checkpoint
approval suites passed all 16 tests. A wider 80-test attempt initially had
eight errors and one failure because PostgreSQL connections were closed inside
`TestCase` transactions; the new capability fixtures now use
`TransactionTestCase`, and the focused rerun passed. The wider suite was not
rerun immediately after the fix. It has since passed 68 tests with one
environment-dependent skip, including capabilities, approvals, dispatch,
planning, and checkpoints. Django and migration-drift checks pass, and the
approved business schema remains unchanged. No new LLM request, push, or
deployment occurred.

## Employee Matching capability expansion · Phase 02

Completed Supervisor capabilities to save verified employee rankings after
approval; retrieve saved recommendations; update recommendation status;
assign approved employee or active AI-agent recommendations; and remove
project members after approval. Saving requires a direct `matching.rank`
`structured_output` reference and persists the actual XGBoost score/rank and
deterministic explanation. Mutations enforce company isolation, writer roles,
human approval, transactional idempotency receipts, stale-review checks, and
duplicate-assignment prevention. The project-member API also rejects
duplicate candidates while locking the project.

Focused PostgreSQL verification passed 110 tests across matching, database
capabilities, approval resume, dispatch, planner, project creation, and
projects. The mocked Supervisor workflow used the existing XGBoost artifacts
and verified persistence occurred only after approval. No business-schema
change or migration was needed; no live LLM request, push, or deployment
occurred.

## Project Agent capability expansion · Phase 03

Added seven Supervisor capabilities: paginated requirement listing and detail
retrieval, project-team assignment retrieval, existing-project analysis with
a typed proposed update, and approval-gated requirement creation, update, and
deletion. Skill and role values remain in the approved text fields; priorities
remain strings, and requirement deadlines are validated calendar dates.
Project-level priority and deadline changes reuse the existing Database
capability. Mutations enforce company isolation, writer roles, authenticated
approval, stale-review checks, transactions, and durable idempotency using the
existing internal receipt table. No business-schema changes or migrations
were made.

The Supervisor now registers 56 capabilities, counting the five Phase 02
Matching additions. PostgreSQL capability and mocked Project Agent approval/
resume verification results are recorded in the development log. No live
provider request, push, or deployment occurred.

## Manual Workspace AI Agent Management

Added a dedicated `/ai-agents` route and sidebar item for company-scoped
agent metadata. Writers can create, edit, and delete records; company members
can search and filter them read-only. The page uses existing APIs and schema,
keeps `/agents` as the AI Workspace, and warns that deleting an agent also
deletes related project assignments and recommendations. No schema or backend
behavior changed. Focused frontend tests and browser verification are recorded
in the development log.

## Current project-workflow verification

The Project → Database → PostgreSQL → Matching integration is implemented
behind the existing Supervisor and approval path. Offline verification on the
isolated PostgreSQL `test_Agentix` database ran 180 orchestrator tests:
171 passed and 9 were environment-dependent skips. Django checks, migration
checks, and diff hygiene passed. The approved workflow now carries a valid,
explicitly supplied ISO deadline through the Project Agent, mapper, approval,
and `Project.deadline`. The end-to-end mocked approval/resume test verified
the saved date and ran the existing XGBoost matcher successfully. Missing or
invalid dates are clarified before any save or matching. No live provider
request was made. Temporary business fixtures and this run's checkpoint rows
were removed; project, requirement, receipt, and checkpoint table counts were
zero afterward.

## Implemented

- Supervisor Phase 07 verified live OpenRouter structured replies and
  stabilized Project Agent failure reporting. Live multi-agent planning
  and Project specification generation remain open. See
  [Supervisor Phase 07](orchestrator/SUPERVISOR_PHASE_07.md).

- Supervisor Phase 06 adds an opt-in staff developer console and durable
  SSE replay for Supervisor executions. See
  [Supervisor Phase 06](orchestrator/SUPERVISOR_PHASE_06.md).

- Supervisor Phase 05 adds PostgreSQL checkpoints, scoped conversation
  continuity and mock-only approval interrupts. See
  [Supervisor Phase 05](orchestrator/SUPERVISOR_PHASE_05.md).

- Supervisor Phase 04 adds explicit real dispatch for four read-only or
  non-mutating capabilities. See [Supervisor Phase 04](orchestrator/SUPERVISOR_PHASE_04.md)
  for verification and live limitations.

- Supervisor Phase 03 connects conversational decisions to validated mock
  execution and deterministic result summaries. See
  [Supervisor Phase 03](orchestrator/SUPERVISOR_PHASE_03.md).

- Supervisor Phase 02 adds conversational decisions and validated OpenRouter
  planning through an inspection-only graph entry point. See
  [Supervisor Phase 02](orchestrator/SUPERVISOR_PHASE_02.md).

- Supervisor Phase 01 validates server-supplied plans and runs mock tasks
  through LangGraph. It has no live agent dispatch. See
  [Supervisor Phase 01](orchestrator/SUPERVISOR_PHASE_01.md).

- Agent 02, the independent Project Planning Agent, is implemented under
  `agentix_backend/orchestrator/agents/project/`. It uses the shared Groq
  factory, external Markdown prompt, seven deterministic planning tools, strict
  nested Pydantic outputs, multi-turn input, a standalone console, and
  read-only company skill-taxonomy matching. It cannot save projects or call
  other agents. The four specialists and Main Supervisor are integrated
  through the validated workflow described in
  [`docs/orchestrator/ARCHITECTURE.md`](orchestrator/ARCHITECTURE.md).

- The independent LangChain/Groq Database Agent is implemented under
  `agentix_backend/orchestrator/agents/database/` with a separate Markdown
  system prompt, Pydantic execution schemas, company-scoped tools, role
  checks, read-only context support, and a reusable standalone approval
  registry. It does not call the ML engine or implement a Supervisor graph.

- The `orchestrator` app preserves the existing `ml_engine` source and
  artifacts and provides four specialist agents, validated planning and
  execution, PostgreSQL checkpoints, and approval-backed project creation.
- Django project settings now use environment-provided secret and PostgreSQL
  credentials instead of checked-in values; local settings load them from the
  repository-root `.env` file.
- `.env.example` documents the required and optional PostgreSQL configuration
  placeholders and is allowed through the Git ignore rules.
- The `accounts` app uses Django's existing user model; it defines no models
  and registration creates no company or other business record.
- Registration, login, refresh, logout, and authenticated safe-profile API
  routes are implemented under `/api/v1/accounts/`.
- Simple JWT is configured for 15-minute access tokens and 7-day refresh
  tokens, with rotation and blacklist support.
- The `companies` app implements only the approved `companies` and
  `company_users` tables, with a unique creator, unique company membership,
  role choices, and the requested APIs.
- Company creation transactionally creates the creator's owner membership.
  All endpoints require authentication; reads require membership, and only
  owners may patch company details.
- The `workforce` app implements only the approved departments, employees,
  employee AI profiles, skills, and employee-skill tables and their
  authenticated CRUD APIs.
- Workforce reads are membership-scoped; owners, admins, and managers may
  write. Employee-skill links are validated to keep both records in the same
  company.
- The `documents` app implements only the approved `company_documents` table
  and authenticated, company-scoped document metadata CRUD APIs.
- Company members may read their documents; owners, admins, and managers may
  create, update, and delete. `file_path` is metadata only; no file upload or
  storage implementation is included.
- The `integrations` app implements only the approved `connections` table and
  authenticated, company-scoped connection metadata CRUD APIs.
- Connection records expose provider, account label, and status metadata only;
  the app does not verify external connections or store credentials.
- The `agents` app implements only the approved `ai_agents` table and
  authenticated, company-scoped agent metadata CRUD APIs.
- Agent records do not execute autonomous tasks, call tools, or run AI
  workflows.
- The `projects` app implements only the approved `projects`,
  `project_requirements`, and `project_members` tables and authenticated,
  company-scoped CRUD APIs. Requirements and members are nested under their
  projects.
- Project-member assignments must contain exactly one employee or AI agent,
  and the candidate must belong to the same company as the project.
- The `recommendations` app implements only the approved `recommendations`
  table and authenticated company-scoped record APIs. It validates and
  database-enforces exactly one same-company employee or AI agent target.
- Recommendation records are stored as supplied; no generation or AI scoring
  algorithm is implemented.
- Django Admin is mounted at `/admin/`. Django's built-in User and Group
  administration remains enabled, and all implemented business models are
  registered with searchable, filterable lists and relationship-aware forms.
- The presentation-only `admin_center` app customizes Django Admin into the
  Agentix Master Control Center when `AGENTIX_ADMIN_CUSTOMIZATION_ENABLED`
  is true. It adds branding, design tokens, and a permission-aware dashboard
  of real model counts. It defines no business models or migrations.
- Focused accounts API tests have been added.
- The exact approved DBML is recorded in `docs/DATABASE_SCHEMA.md`.

## Verification

- `python manage.py check`: passed after the Agentix Master Control Center
  presentation was added; no issues reported.
- `python manage.py makemigrations --check --dry-run`: passed; no model
  changes detected (`admin_center` has no models).
- `python manage.py test admin_center --keepdb`: all 9 admin_center tests
  passed, including dashboard metrics, permission gating, empty business
  data, customized index rendering, company-owner denial without staff, and
  a subprocess check that `AGENTIX_ADMIN_CUSTOMIZATION_ENABLED=false`
  restores stock `django.contrib.admin`.
- Full suite `python manage.py test admin_center recommendations projects
  agents workforce companies accounts documents integrations --keepdb`:
  all 122 tests passed against the existing PostgreSQL `test_Agentix`
  database, which was preserved.
- The feature-flag subprocess test confirms that disabling customization
  selects Django's stock admin index template and preserves User, Group, and
  all implemented business model registrations.
- `python manage.py check`: passed after the Django Admin configuration.
- The Django Admin registry contains the built-in User and Group models and
  all 14 implemented business models.
- Five focused admin-form tests passed for employee-skill company matching,
  project-member/recommendation candidate and company validation, and
  department/employee/skill/project changes that could invalidate existing
  assignments or members.
- `python manage.py test accounts companies workforce documents integrations
  agents projects recommendations --keepdb`: all 113 tests passed after the
  admin relationship safeguards were added.
- `git diff --check`: passed.
- Admin changes require no migrations; no models or schema were changed.
- `python manage.py test accounts --verbosity 1`: **12 tests passed** against
  PostgreSQL's temporary `test_Agentix` database; Django removed that
  temporary test database after the run.
- `python manage.py check`: passed with no issues.
- `python manage.py makemigrations --check --dry-run`: passed; no model
  changes detected.
- `python manage.py check`: passed with configuration loaded from the root
  `.env` file and no process environment overrides.
- `python manage.py test accounts --verbosity 1`: all 12 tests passed with
  PostgreSQL and configuration loaded from the root `.env` file. Django
  removed its temporary test database after the run.
- `python manage.py check`: passed after adding `companies`.
- `python manage.py makemigrations --check --dry-run`: passed after applying
  the companies migration; no model changes detected.
- `python manage.py test companies accounts --verbosity 2`: all 23 tests
  passed against PostgreSQL's temporary `test_Agentix` database.
- `python manage.py migrate --noinput`: applied
  `companies.0001_initial` to the configured PostgreSQL database.
- All company route patterns were resolved in the automated test suite.
- Confirmed the configured database engine is PostgreSQL and its name is
  `Agentix`.
- `python manage.py check`: passed after adding workforce.
- `python manage.py makemigrations --check --dry-run`: passed with no
  ungenerated model changes after workforce migration generation.
- An earlier `python manage.py test workforce companies accounts
  --verbosity 1` run passed all 40 tests against PostgreSQL's temporary
  `test_Agentix` database.
- After adding an additional role-permission test, a 41-test run was
  interrupted by five PostgreSQL connection errors when the local PostgreSQL
  service stopped. Once PostgreSQL was available again, the combined suite
  passed all 41 tests using the existing `test_Agentix` test database with
  `--keepdb`; the database was preserved.
- `python manage.py check`: passed with no issues.
- `python manage.py makemigrations --check --dry-run`: passed with no model
  changes detected.
- `python manage.py migrate --noinput`: applied
  `workforce.0001_initial` and `workforce.0002_alter_department_created_at_and_more`
  to the configured PostgreSQL database.
- All workforce route patterns were resolved successfully after the test run.
- Confirmed database engine `django.db.backends.postgresql` and name
  `Agentix`.
- `python manage.py migrate --noinput`: applied the Simple JWT blacklist
  migrations to the configured development database. Existing Django auth
  migrations were already applied; no business-schema migrations were added.
- `python manage.py showmigrations auth token_blacklist`: all listed auth and
  blacklist migrations are applied.
- Resolved all five requested account paths to their expected URL names.
- `python manage.py check`: passed after adding documents.
- `python manage.py makemigrations --check --dry-run`: passed with no model
  changes detected.
- `python manage.py migrate --noinput`: applied
  `documents.0001_initial` to PostgreSQL `Agentix`.
- `python manage.py test documents companies accounts workforce --verbosity
  2 --keepdb`: all 51 tests passed against the existing PostgreSQL
  `test_Agentix` test database, which was preserved.
- Both documents routes resolved successfully in the automated tests.
- Confirmed the configured database remains PostgreSQL `Agentix`.
- `python manage.py check`: passed after adding integrations.
- `python manage.py makemigrations --check --dry-run`: passed with no model
  changes detected.
- `python manage.py migrate --noinput`: applied
  `integrations.0001_initial` to PostgreSQL `Agentix`.
- `python manage.py test integrations companies accounts workforce documents
  --verbosity 2 --keepdb`: all 62 tests passed against the existing
  PostgreSQL `test_Agentix` test database, which was preserved.
- Both integrations routes resolved successfully, and the configured
  database remains PostgreSQL `Agentix`.
- `python manage.py check`: passed after adding agents.
- `python manage.py makemigrations --check --dry-run`: passed with no model
  changes detected.
- `python manage.py migrate --noinput`: applied `agents.0001_initial` to
  PostgreSQL `Agentix`.
- `python manage.py test agents companies accounts workforce documents
  integrations --verbosity 2 --keepdb`: all 75 tests passed against the
  existing PostgreSQL `test_Agentix` test database, which was preserved.
- Both agents routes resolved successfully, and the configured database
  remains PostgreSQL `Agentix`.
- `python manage.py check`: passed after adding projects; no issues reported.
- `python manage.py makemigrations --check --dry-run`: passed with no model
  changes detected.
- `python manage.py migrate --noinput`: applied
  `projects.0001_initial` to PostgreSQL `Agentix`; `showmigrations projects`
  reports the migration applied.
- `python manage.py test projects agents workforce companies accounts
  documents integrations --verbosity 2 --keepdb`: all 91 tests passed
  against the existing PostgreSQL `test_Agentix` test database, which was
  preserved.
- Project, requirement, and member route patterns resolved in the tests.
- Confirmed the configured database engine is PostgreSQL and its name is
  `Agentix`.
- `python manage.py check`: passed after adding recommendations; no issues
  reported.
- `python manage.py makemigrations --check --dry-run`: passed with no model
  changes detected.
- `python manage.py migrate --noinput`: applied
  `recommendations.0001_initial` to PostgreSQL `Agentix`.
- `python manage.py test recommendations projects agents workforce companies
  accounts documents integrations --verbosity 2 --keepdb`: all 108 tests
  passed against the existing PostgreSQL `test_Agentix` test database, which
  was preserved.
- Recommendation list, detail, and project-scoped list routes resolved in
  the test suite.
- Confirmed the configured database engine is PostgreSQL and its name is
  `Agentix`.

## Not implemented

Other frontend workflows remain in development. Agent records remain
company-scoped metadata and do not execute autonomous tasks, call tools, or
run AI workflows.
