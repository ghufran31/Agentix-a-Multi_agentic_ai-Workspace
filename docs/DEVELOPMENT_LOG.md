# Development log

## 2026-12-06 — Exhibition result showcases

- Added specialist result cards for projects, requirements and teams;
  employees, profiles and departments; ranked recommendations; research,
  RAG and Gmail. The existing rich response renderer still covers all
  56 registered capabilities and retains large dataset tables.
- Matching cards show the returned ranks, model scores, workloads and
  skill coverage. Employee cards can surface skills from completed
  assignments for that same employee in the response. Research source
  cards use verified links. Gmail previews use public journal fields.
- Preserved save and assignment actions, approval controls and replay.
  Added no backend changes, dependencies or provider calls.
- Passed 27 focused frontend tests and the production build. Chrome
  rendered recorded-event fixtures in light and dark layouts and verified
  candidate comparison, document excerpts and the large-list table fallback.
  The build reported its large-chunk warning.

## 2026-12-06 — Living AI Office metrics and compact activity

- Added three cards beneath the standard Office viewport. Specialist
  availability comes from the existing roster. The capability count comes
  from the frontend catalog checked against the backend registry. Live
  workflows reflect the active conversation and exclude demo execution.
- The compact timeline prioritizes pending approvals, running tasks and
  failures. View all expands the same panel to show workflow progress,
  timestamps, tool activity, results and existing approval controls.
- Passed 24 focused frontend tests and the production build. Chrome
  verified light and dark styles, expanded details and the idle state using
  simulated events. The build reported its large-chunk warning.

## 2026-12-05 — Multilingual streaming live verification

- Used the remaining two of five allowed DeepSeek/OpenRouter requests after
  the transport fix. The Roman Punjabi ice-buoyancy response completed in
  9.12 seconds (933 tokens), published 33 deltas that matched the saved
  message, and dispatched no specialists. It correctly identified lower ice
  density but incorrectly described the crystal lattice as air gaps.
- A mixed-language request for active-company departments completed in
  3.13 seconds (6,898 tokens). The authorized Database Agent returned both
  synthetic department records, excluded the other company's record,
  and persisted the response and its delivery event.
- Enforced the remaining two-request cap at the HTTP transport. There were
  no retries or fallbacks. The original five-request allowance is exhausted.
  Verified delivery and persistence from the worker journal. The mixed-language
  lookup used the workspace fast path, so the semantic handoff remains
  verified by offline transport tests only.

## 2026-12-05 — Multilingual semantic routing

- Recent failed local turns missed the former greeting, script and workspace
  keyword checks, so the structured workspace planner received them and rejected
  their decisions. Removed the script shortcut and multilingual greeting list
  from the live routing decision.
- Clear routes keep their fast paths. For uncertain turns, one lightweight
  DeepSeek request either answers directly or uses an argument-free handoff.
  The authorized planner receives the original message and verified active
  company context. Speculative answer text is withheld if the model hands off.
- All three guarded OpenRouter attempts returned HTTP 200. The Punjabi analogy
  (6.14 s), misspelled Hinglish question (6.22 s), and Punjabi department lookup
  (1.28 s) failed in Agentix before publishing an answer or dispatching a
  specialist. The shared model disabled streaming, so LangChain returned a
  complete message and the route accessed a chunk-only field. Response token
  totals were unavailable after the failure.
- Explicitly enabled OpenRouter streaming for conversation and added support
  for complete message envelopes. All 55 focused offline tests passed,
  including mocked OpenRouter SSE covering both a direct reply and a handoff.
  Used three of five allowed live requests and ran only the three requested
  scenarios. The corrected path has no post-fix live result.

## 2026-12-05 — Two live general-to-workspace scenarios

- Scenario A calculated a 15% discount (₹2,040), used the same original
  price for a contextual 25% discount (₹1,800), and counted two actual
  departments through the Database Agent.
- Scenario B explained stack versus queue with a kitchen analogy, correctly
  resolved “the first one” to the stack in the next turn, and listed two
  actual company skills without inference.
- The arithmetic response used LaTeX delimiters that the chat displays as
  text. Updated the conversational prompt to use readable plain-text
  equations. The final live request returned the correct calculation with
  no LaTeX markup. Three focused offline tests passed after the prompt edit.
- Used five DeepSeek/OpenRouter requests and 1,963 reported tokens across
  both scenarios and the single formatting retest. No retries or fallback
  requests were needed. The hard cap was checked before transport, and the
  disposable PostgreSQL databases were removed.

## 2026-12-05 — Live Workspace general conversation

- Ordinary greetings, coding, math, explanations and conversational follow-ups
  can stream directly from low-reasoning DeepSeek through OpenRouter. The
  worker sends no tool schemas or specialist results to general chat. It uses
  up to four recent general turns and verifies active workspace membership.
  The UI displays a response stage without specialist activity.
- Workspace reads, research, pending operations and approvals retain their
  existing validation. The project directory now recognizes indirect list
  phrasing. Titles skip more greetings and clarify common request types
  without a model call. Manually set titles are preserved.
- Passed 44 offline backend tests, including the simulated five-request
  guard, and 13 frontend tests. Restarted local Django and the worker.
- The disposable PostgreSQL worker smoke passed five scenarios with four
  OpenRouter requests and no retries. Code generation took 3.78 seconds
  (200 tokens), the contextual edit 3.38 seconds (540), the Roman
  Urdu/Punjabi greeting 2.66 seconds (391), and the Urdu greeting 2.14
  seconds (391). The company project read took 0.61 seconds with no model
  request and returned the synthetic project through the Database Agent.
- Total reported usage was 1,522 tokens including 492 reasoning tokens.
  Streaming and persistence were verified through the journal. The smoke
  did not exercise live provider failover or an authenticated browser.

## 2026-12-05 — Conversation titles and sidebar

- New live conversations receive a short deterministic title from their first
  substantive saved user message. Greetings and acknowledgments are skipped.
  The run submission response updates the sidebar as soon as Django saves it.
- Manual renames are persisted separately from automatic naming, including a
  manual rename to “New chat.” Migration `0007` backfills default titles from
  each conversation's own user transcript. Existing custom titles are preserved.
  The old schema could not distinguish an intentional legacy “New chat” title
  from an untouched default.
- The sidebar groups history by local calendar day and exposes rename and
  delete through a single three-dot menu. It retains loaded-history search,
  selection, pagination and collapse behavior.
- Passed 25 PostgreSQL backend tests and nine focused frontend tests.
  The production build passed. Chrome verified grouping, menu, simulated
  rename and both themes. The local migration backfilled 13 titles, and
  Chrome displayed the saved history after reloading the signed-in Workspace.

## 2026-12-05 — Floating Supervisor Chat composer

- Replaced the standard and Immersive Workspace input with one floating
  composer. It expands for multiline drafts, caps its height within the
  viewport and stays in layout flow below the processing card and transcript.
- Preserved the existing keyboard shortcuts, conversation-scoped drafts,
  message submission and workflow controls. A synchronous guard blocks
  overlapping submissions. Cancellation appears for cancellable runs and
  preserves any unsent draft.
- Added light and dark styling, an animated focus accent, circular send and
  cancel controls, compact layouts and reduced-motion styling.
- Passed 14 focused frontend tests and the production build. Chrome verified
  light-theme expansion and keyboard submission and a compact dark layout
  with simulated cancellation and draft retention.

## 2026-12-05 — AI Workspace processing experience

- Added a shared Supervisor Chat processing card for the normal and immersive
  layouts. It shows an animated orb, an indeterminate progress track, elapsed
  time from replayable run timestamps and four execution stages.
- Specialist labels follow observed task starts from the same events used by
  Agent Activity and the Living AI Office. Planning and execution provide a
  check-in after 25 seconds. Approval and connection loss pause the animation,
  and retries start a new elapsed clock. Existing approval and retry actions
  remain in place.
- Added conversation-history skeletons, a brief response entrance and reduced
  motion styling. No new network requests or provider calls.
- Passed 16 focused frontend tests and the production build. Focused lint
  completed with the existing Workspace ref warning. Chrome verified the short
  light state, 41-second dark planning state, compact approval layout and a
  specialist label using simulated events. No backend workflow ran in Chrome.

## 2026-12-05 — Exhibition Supervisor reliability

- Local PostgreSQL diagnostics separated three failures. Run `1742aecd` ended
  at the old 4,096-token cap. Run `d227403a` supplied a literal
  `project_id` and a reference to `resolve_project.projects` in the
  same overview input. Run `223a3fdc` returned a tool decision with no
  grounded action after a structured recovery attempt.
- Restored OpenRouter DeepSeek V4.1 Flash 1017 as the Supervisor primary
  with low reasoning, an 8,192-token output cap and validated function
  calling. GPT-OSS 120B handles bounded decision recovery. GLM remains in
  the OpenRouter routing configuration, Groq remains the independent
  provider fallback, and Gemini still handles embeddings.
- Bounded staffing reviews and explicit project-ID comparisons can use
  deterministic read plans. Complex requests still use the planner.
  Company-scoped resolution handles each project before dispatch. Redundant
  reads can drop a conflicting binding backed by a verified project ID,
  while conflicting IDs and approval-required operations stay subject to
  strict validation. A non-actionable model reply can use the existing
  single decision recovery attempt.
- Passed 52 focused offline tests including PostgreSQL worker and recovery
  tests, plus one test of the live transport guard. Restarted local Django
  and the worker. The profile endpoint returned HTTP 401 without credentials.

- The first smoke attempt stalled before its planner ran. An offline
  reproduction showed that the LangGraph stream waiter occupies the only
  executor thread when concurrency is one. The graph now reserves at least
  two internal executor threads while the scheduler continues to enforce one
  specialist dispatch slot when configured. Eight PostgreSQL staffing and
  checkpoint regressions passed after the fix, and web and worker restarted.
- Live smoke passed all five scenarios using one of five allowed model
  requests. The guard counted requests at the HTTP transport before sending,
  stopped on quota, and disabled hidden OpenRouter model/provider routing
  for the smoke. DeepSeek returned a valid decision after 45.27 seconds
  with 8,400 input and 7,107 output tokens (6,740 reasoning).
- The staffing workflow finished in 46.58 seconds with project, requirement,
  team and real XGBoost ranking results. The workload follow-up (0.21 s),
  project comparison (0.67 s), approval and save (0.76 s), and Python skill
  search (0.45 s) used zero tokens. The recommendation table held zero rows
  before approval and two afterward. The disposable databases were cleaned up.
- Live model fallback was unnecessary in this run. The complex planning
  latency remains an exhibition constraint. Browser rendering was outside
  this worker-level smoke test.

## 2026-12-05 — Supervisor primary model switch

- The local Supervisor and both environment templates select OpenRouter
  `openai/gpt-oss-120b` with low reasoning effort and an 8,192-token output
  budget. Planning uses `function_calling` and validates `PlannerDecision`.
- The existing single recovery attempt for truncated or invalid structured
  output defaults to `deepseek/deepseek-v4.1-flash-1017`. Specialists still
  default to that DeepSeek model, and RAG still uses `gemini-embedding-2`.
- Verified effective settings and passed 51 offline tests. Mock HTTP
  requests confirmed the reasoning effort, output cap, decision tool and
  fallback model sent to OpenRouter.
- Restarted the local backend and worker after checking the queue was idle.
  The Django profile endpoint returned HTTP 401 without credentials and
  the worker stayed running. Live verification remains pending.

## 2026-12-05 — OpenRouter Supervisor reasoning budget

- The latest failed DeepSeek V4.1 Flash 1017 run exhausted its 4,096-token
  output budget on reasoning. OpenRouter documents reasoning controls for
  the exact model and reports a successful low-effort mitigation on the
  DeepSeek V4.1 Flash family.
  [OpenRouter research](https://openrouter.ai/blog/tutorials/reduce-token-usage-ai-agents/)
- `SUPERVISOR_OPENROUTER_REASONING_EFFORT` defaults to `low`.
  Set it to `high` or leave it blank to omit the setting.
  `SUPERVISOR_OPENROUTER_MAX_TOKENS` defaults to `8192`.
  The existing specialist output limit applies to specialist calls.
- A truncated or invalid structured response can trigger one extra OpenRouter
  request to `SUPERVISOR_OPENROUTER_DECISION_FALLBACK_MODEL`, which defaults to
  `openai/gpt-oss-120b`. Leave it blank to disable the attempt. The fallback
  observes the same workflow budget, schema validation, permissions and
  approval rules. An already-used model is skipped.
- All 51 focused offline tests passed. The mocked HTTP transport verified
  the nested reasoning field, 8,192-token cap, forced decision tool, and
  single alternate-model request. It also verified that an unauthorized
  fallback plan and a second invalid decision fail validation.

## 2026-12-05 — Windows frontend startup

- Chrome showed an invalid React hook call in `AuthBootstrap` after local
  startup. Vite served one React bundle to React DOM and another to Zustand.
  Vite now resolves the project root and source alias from the same canonical
  filesystem path, deduplicates React and React DOM, and requires port 5173.
- Chrome rendered the home page and the existing signed-in dashboard after
  Vite reloaded its configuration.

## 2026-12-05 — Restore full-context planning for complex workflows

- The latest local OpenRouter decision reached grounding with
  `finish_reason=tool_calls` and was rejected as `ungrounded_decision`.
  The request contained 10 capability schemas and no history. The run used
  4,419 tokens and dispatched no tasks. The rejected response was unavailable,
  so the logs cannot prove which omitted context affected the decision.
- After deterministic routing, model-backed planning now starts with the
  full authorized capability catalog and the Phase 6 history budget.
  Capability names, input and output fields, and approval flags are
  available on the first call. Detailed constraints still prioritize relevant
  operations and their prerequisites. The shortlist-dependent second pass is
  removed. Provider fallback still handles eligible provider failures.
- Validation still rejects ungrounded decisions before dispatch.
  Deterministic reads, ranking reuse, failed-workflow follow-up handling,
  compact worker payloads, scoped entity reuse and provider telemetry remain
  available.
- All 65 focused tests passed on disposable PostgreSQL. The actual worker
  used the full authorized catalog and previous turn on its first mocked
  planning call, performed real XGBoost matching, and used zero planner calls
  for the skill lookup and workload follow-up. Approvals, recovery, Django
  checks and `git diff --check` passed. No live provider calls were made.

## 2026-12-05 — Phase 7 staffing plan regression

- The local journal recorded an invalid staffing plan at 14,358 tokens
  across two OpenRouter calls in 70.9 seconds. Its follow-up used 11,422
  tokens across two calls in 43.2 seconds. Worker diagnostics showed
  `task_input_conflict_or_unknown` on `database.get_project.project_id`
  after full-catalog expansion on both turns. The model had supplied both
  a literal and a reference for the same field, and its response finished
  with `tool_calls`. The rejected plans were unavailable for inspection
  beyond those safe diagnostics.
- The staffing shortlist now includes the authorized project overview,
  requirements, team and ranking schemas. The single full-catalog expansion
  retains their constraints. The shortlist includes the verified output
  producers for project creation and recommendation saving when authorized.
  Parsing errors and truncated structured output cannot trigger expansion.
- The planner resolves the project in company scope before removing a
  redundant project ID binding from an existing-project read. Conflicting
  targets and write-related bindings receive normal strict validation. Safe
  planner diagnostics now survive in the workspace event journal.
- Workload follow-ups compare the last verified ranking without another model
  call. A failed workflow leaves no result for a dependent follow-up, even
  when an older ranking is still in the checkpoint.
- All 74 focused tests passed on disposable PostgreSQL. The actual workspace
  worker completed scoped project reads and real XGBoost ranking from one
  mocked planner call. It handled successful and failed workload follow-ups
  with zero further planner calls. Catalog fallback, malformed output,
  approval resume, checkpoint recovery, Django checks and `git diff --check`
  passed. Zero live provider calls were made.

## 2026-12-05 — Phase 7 token and execution efficiency

- Removed repeated Supervisor instructions and kept the schema, grounding,
  authorization, deadline, approval and dependency rules. Planning sends up to
  ten relevant schemas plus the remaining authorized names. A valid request for
  an omitted schema or an unsupported decision can expand once to the full
  authorized catalog. Low-confidence requests can start with the full catalog.
  Output token limits and provider routing policy remain in place.
- Straightforward employee skill search and counts use the existing
  company-scoped database capability without planning. PostgreSQL uses an
  EXISTS predicate so multiple matching assignments cannot duplicate employees.
  Repeated entity references resolve once per plan.
- Standalone requests omit old chat history. Follow-ups get up to four short
  messages and six prior result headers. Real checkpoints retain full outputs
  needed by supported follow-ups. Real worker dispatch carries only referenced
  fields, while full results stay available in current execution state.
- OpenRouter planning uses a stable opaque session ID per user, company and
  conversation for explicitly selected models. Usage telemetry records cache
  reads and writes when reported. Cache hits depend on the routed model and
  provider and were verified only with mocked responses.
  [OpenRouter prompt caching](https://openrouter.ai/blog/tutorials/prompt-caching-sticky-routing/)

| Synthetic benchmark | Before | After |
| --- | ---: | ---: |
| Complex planning payload, including decision tool | 28,149 bytes | 11,374 bytes |
| Estimated complex input tokens, bytes divided by four and rounded up | 7,038 | 2,844 |
| Median complex planning time, local mocked provider | 25.06 ms | 22.68 ms |
| Skill search planner calls per request | 1 | 0 |
| Median skill search planning time, local mocked provider | 21.03 ms | 1.88 ms |
| Four independent workers sharing one producer, serialized dispatch | 41,881 bytes | 1,785 bytes |
| Median dispatch preparation and serialization | 0.398 ms | 0.152 ms |

Planning measurements used 30 timed iterations per case after one warm-up
and a 10 ms simulated provider response. Dispatch measurements used 100 timed
iterations and a synthetic 10 KB source result. These are local estimates, not
provider token, cache-hit, or production latency measurements.

The broader regression run passed 153 tests, with one cache telemetry error
and one database-name-dependent skip. A final eight-test run passed both
cases and the new planner and SQL regressions on disposable PostgreSQL.
Django system checks and `git diff --check` passed. Zero live LLM calls.

## 2026-12-05 — Phase 6 final synthesis and staffing corrections

- The workspace adds a final comparison or staffing assessment to the
  streamed chat response. Project comparisons use returned statuses,
  priorities, deadlines, and requirement or team counts when available.
  Cross-source analysis can make one bounded Supervisor call to prioritize
  existing findings. Its output is restricted to validated indices into
  those findings, and a failed selection falls back to deterministic text.
- “Active projects,” “ongoing projects,” and “in-progress projects” use a
  company-scoped filter that matches stored `active`, `ongoing`,
  `in_progress`, `in-progress`, or `in progress` case-insensitively.
  Draft, on-hold, and completed records do not count as active. Other
  status filters remain exact, case-insensitive matches.
- Staffing analysis reads availability, workload, and skill coverage from
  the verified ranking. Contextual follow-ups reuse the checkpoint result.
  An unrequested employee ranking is omitted only when it is independent
  and supplies no inputs to another step.
- All 40 focused tests passed in 36 seconds on disposable PostgreSQL,
  including mocked synthesis, real scoped status counts, XGBoost checkpoint
  reuse, parallel workflow dispatch, and retry recovery. Django checks and
  `git diff --check` passed. Zero live provider requests were made.

## 2026-12-05 — Phase 6 multi-agent workflow reliability

- Persistent planning adds missing DAG edges implied by explicit output
  references. Plan validation still rejects unknown producers, cycles, and
  incompatible fields. Entity IDs must come from the corresponding verified
  output field, so counts cannot be used as record IDs.
- A workflow can keep multiple company-scoped project targets in the same
  plan. Matching checks saved deadlines per target. A multi-project request
  does not set a single active project for later turns.
- Read-only instructions are enforced before dispatch or approval. Plan
  validation rejects identical mutations. The scheduler also blocks a second
  mutation when distinct references resolve to the same approved operation
  after it has already completed in the workflow.
- Independent tasks continue to use the existing parallel scheduler. Approval
  decisions, checkpoint recovery, and the 56-capability registry are preserved.
- All 114 focused tests passed in 44 seconds against disposable PostgreSQL
  with checkpoint storage in the same test database. Coverage includes
  parallel execution, reference ordering, approval and retry recovery,
  duplicate suppression, and company isolation. Django checks and
  `git diff --check` passed. No live provider requests were made.

## 2026-12-05 — Human approval cards

- Chat, Immersive Workspace, and Agent Activity share one approval card.
  The card shows the responsible agent, affected records, proposed changes,
  and destructive warnings. Gmail reviews preserve recipient, message, and
  attachment details. The existing review payload is available in a
  collapsed technical section.
- Both controls disable during submission, and the existing workspace lock
  prevents duplicate requests across card instances. The card shows submitted,
  approved, or rejected states reported by the existing execution flow.
- All 26 focused frontend tests passed, along with targeted lint and
  `git diff --check`. Chrome verified light and dark cards, the narrow panel,
  technical disclosure, pending feedback, and both decisions using synthetic
  review data. No live execution or provider requests were made.

## 2026-12-05 — Phase 5 Research Agent reliability

- Two saved local failures exposed only `research_failed`. The earlier
  `invalid_summary` record lacked a finish reason and validation path.
  The historical root cause remains unknown. Mocked responses reproduced
  malformed output and OpenRouter truncation.
- The Supervisor routes straightforward public research without a planner
  call. Internal record lookups use workspace routing, and compound requests
  keep the existing workflow planner.
- Research uses the gateway's validated OpenRouter tool output and allows
  one shorter synthesis retry using the same evidence for invalid or
  truncated output. Provider rate limits stop recovery. Search and page
  budgets are unchanged.
- Brief requests use the standard evidence budget. Detailed requests can
  collect two primary pages. Follow-ups reuse cited checkpoint evidence.
  The existing chat report and replay preserve headings, verified inline
  citations, and titled links. Model-authored links are removed from prose.
- Passed 66 focused mocked backend tests on disposable PostgreSQL, 19
  frontend tests, Django system checks, and `git diff --check`. The
  frontend coverage check still accounts for all 56 capabilities.
  Live provider verification remains pending. No live requests were made.

## 2026-12-05 — Phase 4 manual verification corrections

- The local journal recorded `invalid_plan` for named-project matching. The
  deterministic matcher expected the word “project” before its name and omitted
  suitability modifiers. It now routes both title positions through the existing
  company-scoped project resolver before validating the ranking plan.
- Quantified save requests now use the verified ranking from the checkpoint.
  A mismatched count prompts for confirmation. The save plan runs only the
  approval-gated mutation, and journal replay renders its confirmation.
- Repeat assignments resolve the last successful assignment group and check
  current company-scoped project membership. An intact group gets an
  already-assigned confirmation. Missing context or changed membership prompts
  for clarification before any mutation.
- All 23 focused disposable PostgreSQL tests and 19 frontend tests passed.
  The checkpoint regression covers the three manual prompts, alternate
  wording, reopening, real XGBoost ranking, approvals and duplicate prevention.
  Django system checks passed. No live provider requests were made.

## 2026-12-05 — Contextual recommendations and assignments (Phase 4)

- Saving recommendations uses the verified ranking from the conversation checkpoint.
  Assignment can use saved recommendations when the conversation has no prior
  ranking. Named assignments resolve each employee against the active company.
- Saving and assigning retain human approval. Repeated requests reuse existing
  recommendations and skip existing team memberships. Chat shows compact
  confirmations and keeps detailed results in Agent Activity.
- Acknowledgements retain the clarification and any selectable records for the
  first two replies. A third consecutive acknowledgement clears it without
  dispatching a task. The acknowledgement count survives conversation reopening.
- All 23 focused tests passed on disposable PostgreSQL, including matching
  mutations and Supervisor continuation. All 18 focused frontend tests passed.
  Django system checks passed. No live provider calls were made.
- Restarted the local Django backend and workspace worker after confirming the
  queue was idle. The authenticated profile endpoint returned the expected HTTP
  401 for an anonymous request, and the worker stayed running with no startup errors.

## 2026-12-05 — Department-filtered employee rankings (Phase 3 follow-up)

- Fixed deterministic routing that changed the singular word “department” to
  “departments” during typo normalization. Department suffix and ID qualifiers
  now tolerate singular/plural forms without altering department names.
- The company-scoped entity resolver now auto-selects a unique partial
  department match; multiple candidates still require the existing explicit
  selection flow. Other entity types retain their existing selection behavior.
- Focused mocked regressions passed for the reported ranking request, full and
  partial department names, department IDs, ambiguous choices and selection
  resume, company isolation, and existing non-department entity behavior.
  The focused set passed all 3 tests.
- Related Supervisor continuation and grounding suites ran 26 tests: 25 passed.
  The only failure is the previously documented, unrelated repeated-“Okay”
  project-ID clarification issue. Django checks passed, migration drift check
  reported no changes, and `git diff --check` passed.
- Restarted the Django backend and workspace execution worker using the
  existing local configuration. The admin and frontend returned HTTP 200,
  Redis returned `PONG`, PostgreSQL accepted connections, and backend and
  worker processes were present after restart. The startup batch emitted
  non-interactive input-redirection notices; service health was verified
  independently.
- No live or paid inference, schema changes, push, deployment, or Phase 4 work.

## 2026-12-05 — Supervisor rankings and project retrieval (Phase 3)

- General employee rankings now use company-scoped database records and
  include stable rank, employee name, department, job title, experience,
  performance score, availability, and current workload. Ranking queries
  select the department and AI profile relations together, avoiding per-row
  lookups. Department-name requests resolve through the existing
  company-scoped entity resolver. Project-specific XGBoost matching is
  unchanged.
- Broadened deterministic ranking phrasing and routed detailed project-list
  requests to the existing `database.list_projects` capability. The existing
  project summary supplies descriptions, statuses, priorities, and dates
  within its existing pagination limits. Recognized requests bypass LLM
  planning.
- Rich Workspace results render ordered employee lists as a ranked table with
  all requested columns, including unavailable values. No business schema or
  migrations changed.
- Focused backend regressions passed: 28 tests across database capabilities,
  Supervisor grounding, and the persistent ranking workflow. The new query
  count regression confirms employee pages use a constant number of queries.
  The focused frontend suite passed all 9 tests; targeted lint and the
  production build passed. Existing CSS at-rule and large-chunk warnings
  remain. Django system checks passed, `makemigrations --check --dry-run`
  reported no changes, and `git diff --check` passed.
- Restarted the backend and execution worker using the existing local startup
  script. Admin and frontend returned HTTP 200; Redis returned `PONG`,
  PostgreSQL accepted connections, and the required ports were listening.
  The batch script emitted stdin-redirection notices in its non-interactive
  launch, so service readiness was verified independently.
- A broader 39-test run included one unrelated failure:
  `test_repeated_acknowledgements_end_the_clarification_without_dispatch`
  retains a pending project-ID clarification after repeated “Okay” replies.
  An isolated rerun reproduced it; it does not exercise ranking or project
  listing and was left unchanged.
- All provider behavior was mocked or bypassed; no paid or live inference,
  business-schema migration, push, deployment, or Phase 4 work occurred.

## 2026-12-05 — Supervisor intent routing (Phase 2)

- Replaced the narrow capability-help phrase shortcut with provider-free
  intent routing for general conversation, capability and informational
  questions, business requests, contextual follow-ups, topic changes, and
  cancellations. Capability answers are assembled from the caller's visible
  authorized registry after runtime filtering, without a planning call.
- Broadened deterministic simple-read phrasing and minor-typo handling while
  keeping the existing capability routes. Contextual follow-ups retain recent
  messages; new topics and independent requests do not inherit stale pending
  drafts. Added intent-aware Supervisor guidance and architecture notes.
- Preserved authorization, company scoping, grounding, plan validation, and
  approval checks. Focused mocked regressions passed: 51 tests in 9.235
  seconds across planner, grounding, approval, and persistent follow-up tests.
  Django system checks and `git diff --check` passed. No live or paid inference
  calls were made.
- No confirmed issues remain in the focused scope. Free-form ambiguous inputs
  still defer to the planner, and provider behavior was not live-tested.

## 2026-12-05 — Phase 2 manual verification follow-up

- The two latest manual run records ended with `ungrounded_decision`; their
  persisted planner events contain the error code but no intent classification.
  The backend and worker processes had started at 02:06, before the Phase 2
  intent and planner files were updated at 02:24. They were therefore running
  the pre-Phase-2 route: both prompts fell through to model planning, whose
  ungrounded direct response was correctly rejected by the existing safeguard.
- No queued, running, or approval-waiting runs existed before restart. The
  backend and worker were restarted from the existing local startup script
  after the Phase 2 files were in place. Their new processes use `.venv-ml`;
  ports 8000, 5173, 6379, and 5432 are listening, the admin and frontend
  returned HTTP 200, Redis returned `PONG`, and Django system checks passed.
- Added a mocked queue-to-worker regression for both exact prompts and a typo
  greeting. It runs the persistent real-mode Supervisor, checks the
  checkpointed `capability_question` and `general_conversation` decisions,
  verifies zero LLM calls and no grounding failure, and confirms each response
  is completed and persisted. The focused routing, grounding, approval,
  follow-up, and worker suite passed 52 tests in 10.081 seconds;
  `git diff --check` passed.
- The grounding guard, authorization, company scoping, and approval behavior
  were not weakened. No live or paid inference calls, pushes, or deployments
  occurred.

## 2026-12-05 — Structured-output failure diagnostics

- Recent Supervisor failures finished with OpenRouter `finish_reason=length`
  at the configured 1,024-token output cap, then failed to produce a complete
  decision. The local cap is now 4,096. This confirms truncation for those
  failures; it does not establish a model-compatibility problem.
- Planner capability context omitted input bounds. A persisted
  `project.list_requirements.limit` validation error showed a value above the
  schema's maximum of 25. The planner context and prompt now expose numeric,
  length, item, property and pattern constraints. Existing schemas and
  validation remain unchanged.
- `ungrounded_decision` is an intentional authorized-action grounding guard,
  not a parser failure. Its failure stage and reason are now logged while the
  guard remains intact. Shared model-call logs normalize safe finish reasons;
  planner and Research diagnostics include sanitized stage, provider/model,
  and validation details without prompts, raw replies, source contents, or
  credentials.
- Research diagnostics also distinguish provider errors, parsing, summary
  validation, evidence grounding, and source extraction error codes. The
  original failed research run retained only `invalid_summary`; its raw
  response, finish reason and validation cause were not recorded. Therefore
  the exact original Research failure remains unresolved; diagnostics should
  identify the failure stage on a future run.
- Focused mocked regressions passed: 75 tests in 5.254 seconds, followed by
  18 gateway/factory tests in 1.604 seconds, plus a focused Research dispatch
  diagnostics test. Django system checks passed and the effective local
  `OPENROUTER_MAX_TOKENS` setting was 4,096. No live inference calls were
  made.

## 2026-12-05 — OpenRouter generation gateway

- Defaulted both generation roles to OpenRouter with an explicit three-model
  chain, provider price ceilings and optional independent Groq fallback.
  Verified the model IDs and advertised capabilities in the public catalog.
  Gemini embedding configuration and existing vectors were preserved.
- Added a no-inference catalog and credit check and a separately authorized,
  capped Phase B smoke command. Reported provider cost and reasoning tokens
  are captured when present. Optional budgets apply per graph invocation.
- All 52 focused tests passed on disposable PostgreSQL with mocked providers,
  including pgvector retrieval, continuation and the approval-to-matching
  workflow. Compose configuration and diff checks passed. No paid inference
  was performed.
- Aligned older test fixtures with deterministic greeting and ranking routes.
  The project approval fixture now initializes its own checkpoint schema.
- The full backend run discovered 454 tests on disposable PostgreSQL.
  It passed 439 and skipped 13 gated by production or dedicated checkpoint
  settings. Two stale expectations failed and passed their targeted reruns
  after correction. The reruns still verify actual XGBoost ordering and
  exactly-once approval writes with a persisted streamed response.

## 2026-12-04 — Supervisor intent routing

- Pending drafts previously consumed almost any free-text turn, and planner
  outputs without a usable action or question became generic clarifications.
  The router now separates new requests, follow-ups and cancellations, keeps
  schema-driven questions, and closes repeatedly unresolved drafts. Greetings
  and simple reads bypass the planner, including supported minor typos.
- General employee rankings use company-scoped recorded profile metrics,
  with performance score as the default. Project-fit requests still use
  Matching and require an authorized project. Both paths use the existing
  capability validation and approval controls.
- All 50 focused tests passed on disposable PostgreSQL and mocked providers.
  Coverage included the 56-capability grounding matrix, checkpoint reopening,
  company isolation, deterministic ranking and project approval. A separate
  mocked regression confirmed a research follow-up can escape a pending
  entity clarification. No live API requests were made.

## 2026-12-04 — Office cupboards and seated visits

- Turned both cupboards toward the office and moved them closer to the back
  wall with clearance from the window frame. Meeting chairs face the table.
- Meeting and lounge visitors sit in separate places, alternate seated
  gestures, and stand before returning to their desks. Seat height and
  approach coordinates are shared with the furniture layout.
- All 20 focused frontend tests passed. Chrome showed the repositioned
  cupboards and both sets of seated guests, then confirmed their return to
  typing after synthetic task assignments. Idle activity remains client-side.

## 2026-12-04 — Frosted office name tags

- Floating agent names reuse the shared glass style with a darker translucent
  tint for contrast in dark mode. The label placement test passed. Chrome
  verified the glass and status indicators in both themes and workspace modes.

## 2026-12-04 — Coffee mug rendering fix

- Reproduced the oversized beige object with the shipped character rigs. The
  hand bone inherited a roughly 100× scale, which enlarged both the mug
  geometry and its grip offset. The attachment now compensates for that scale
  while following the animated hand.
- All 12 focused office tests passed, including character and mug bounds
  sampled across every clip on all four GLBs. Chrome verified the coffee pose
  in normal and immersive viewport fullscreen, plus walking, meetings, lounge
  visits, and the return to desk typing with synthetic execution state.

## 2026-12-04 — Autonomous office activity

- Idle characters now choose walk timings and shared visits locally. Meeting
  guests alternate gestures, the coffee visitor lifts a mug, and the lounge
  visitor pauses and looks around. Uninvolved characters can still use their
  own aisles. Shared visits use designated participants and routes.
- A scene-level motion controller reserves visit participants, checks spacing,
  and sends assigned characters back to their original workstations. The
  existing run state drives planning, coordination, typing and waiting poses.
  Idle poses create no requests, execution events, or model usage.
- All 19 focused frontend tests passed. Chrome showed walking, meetings,
  coffee and lounge poses, and verified that a synthetic task interrupted
  a meeting and returned Research to typing. Production build passed with
  the existing CSS at-rule and bundle-size warnings.

## 2026-12-04 — Immersive Living AI Office

- Fullscreen office now opens the existing chat and 3D canvas side by side.
  Chat starts at roughly one third of the desktop viewport, supports pointer
  and keyboard resizing, and can collapse. On narrow screens it overlays the
  office. Agent Activity remains available from the chat header.
- Switching layouts keeps the same mounted chat and office and leaves the
  conversation, WebSocket, and workflow lifecycle in the workspace page.
  Browsers that decline native fullscreen use the viewport layout.
- All 21 focused frontend tests passed. Chrome verified the viewport fallback
  in light and dark themes with synthetic history and a pending approval. The
  draft, visible message and single office canvas survived the layout change.
  The narrow-screen check verified chat collapse and reopening. The production
  build passed with the existing CSS at-rule and bundle-size warnings.

## 2026-12-04 — Workspace environment guidance

- Documented concurrency, specialist model overrides, and token pricing in the
  backend environment templates and Dokploy guide. Start with parallelism of
  two on the current Oracle VPS (2 vCPUs, 12 GB RAM). The default remains four.
- Configuration checks confirmed blank LLM settings parse as empty maps and
  Compose passes defaults and example overrides to both web and worker.

## 2026-12-04 — Workspace actions, recovery, and performance

- Workspace chat now offers context-aware actions from authorized, completed
  results. Suggestions are deterministic, replayable, and tied to the latest
  reply. Write suggestions start the normal approval flow. Execution detail
  review is available as a fallback for new capability types.
- The latest workflow can retry eligible temporary read or generation failures
  from its PostgreSQL checkpoint, up to twice. It keeps successful tasks and
  approval decisions, and reconsiders descendants blocked by those failures.
  Failed writes, mail sends, and interrupted or uncertain runs are excluded.
- Independent tasks run with a default cap of four per workflow. Approved
  writes run individually. Matching context retrieval uses three PostgreSQL
  queries instead of four, and deterministic routes skip building the planner
  payload. Recovery verification reused the plan and executed the approved
  write once across both attempts.
- Agent Activity displays elapsed time, model calls, reported tokens, and
  costs only when applicable rates and usage are available. Set
  `AGENTIX_WORKFLOW_PARALLELISM` to configure the cap.
  `LLM_TASK_MODELS` accepts a JSON object keyed by capability with
  `provider` and `model` values. `LLM_PRICING_USD_PER_MILLION` accepts
  operator-verified rates keyed by `provider:model` with `input` and
  `output` values. The existing gateway defaults and fallbacks still apply.
- Focused verification used mocked providers. The 38-test backend run exposed
  one incomplete research fixture. After correction, the three targeted
  PostgreSQL tests passed. Thirteen frontend tests passed, and seven streaming
  tests passed on the final replay rerun. Chrome verified suggestions, retry
  controls, and metrics in both themes using synthetic results. The production
  build passed with CSS and bundle-size warnings. No live provider requests
  were made.


## 2026-12-04 — Supervisor entity resolution

- Added company-scoped resolution for employee, project, department, skill,
  and AI agent IDs and names. Employee codes and job titles, and AI agent
  types, are also searchable. Unique exact matches resolve directly.
- Partial, fuzzy, and ambiguous matches appear as selectable rich results.
  The conversation checkpoint retains the original operation. Selections
  are checked against the current choices, and writes still require the
  existing human approvals.
- Exact and partial lookups query the company dataset. Fuzzy suggestions
  scan up to 2,000 company records and show up to eight suggestions.
  Entity search makes no model calls.
- Passed 50 focused PostgreSQL and mocked-planner tests, two final schema
  checks, and all 48 frontend tests. Verified stale choice rejection,
  conversation reopen, company isolation, and human approval for a named
  write target. The frontend production build passed with existing warnings.

## 2026-12-04 — Supervisor clarification and continuation

- Reproduced the matching follow-up failure with a mocked planner on
  PostgreSQL. A saved clarification retained only the request and deadline,
  so the next turn planned again and could fail input validation.
- Live planning now checkpoints a draft and its missing required input.
  The Supervisor asks for that field, validates the reply against the
  capability schema, and resumes the same operation. Broad or ambiguous
  clarifications retain a bounded history of replies.
- Project replies are checked against the active company before binding.
  Unavailable projects keep the clarification open without revealing
  whether they exist elsewhere. Dispatch still uses the existing validation,
  authorization, and approval gates.
- The broader offline run passed 60 tests and skipped 11 that require the
  `test_Agentix` database name. All 15 tests in the separate disposable
  `test_Agentix` run passed, including those approval and transaction tests.
  The opaque Gmail ID schema check also passed. No live provider calls.

## 2026-12-03 — Manual Workspace Projects redesign

- Redesigned the project directory, detail page, and forms with local light
  and dark styles. Added grid and list views, combined filters, sorting, and
  status, priority, and deadline indicators.
- Derived directory totals, active, completed, and overdue counts from the
  selected company's API rows. Completed and cancelled projects do not count
  as overdue.
- Verified desktop light and dark themes and a 390 px layout in local Chrome
  using synthetic API fixtures. Checked directory controls, owner and
  read-only views, project creation and editing, requirement creation,
  assignment form visibility, and the delete review.
- All 47 frontend tests passed. Lint and the production build passed with
  existing warnings outside the Projects section.

## 2026-12-03 — Grounded research reports in Workspace chat

- Reused Tavily, the public webpage reader, and the existing structured
  synthesis call. Detailed comparisons can read a second distinct page
  within the existing tool budget.
- Research findings now render as a complete report with headings, inline
  citations, and titled source links. The full report streams to chat and
  persists in the assistant message and replayable rich result.
- Explicit follow-ups can reuse verified sources from the conversation
  checkpoint with one synthesis call and no additional searches.
- Passed 58 focused backend tests with disposable PostgreSQL and mocked
  providers, plus all 44 frontend tests. The production frontend build
  passed with existing warnings. No live provider requests were made.

## 2026-12-03 — Rich matching results, follow-ups, and counts

- Matching cards show real employee identity and profile fields from the
  company-scoped ranking batches, with unchanged scores and factual
  skill and role explanations.
- Save, ordinal employee lookup and assignment follow-ups resolve verified
  conversation checkpoints. Writes still pass through approval and receipt
  checks. Assignment requires saved recommendations and reviews pending status
  changes before employee assignments.
- Count-only responses use the specialist's full total and omit the chat
  table. Mixed or ordinary list requests continue to display their results.
- Passed 74 focused backend tests on disposable PostgreSQL and 43 frontend
  tests. Verified actual XGBoost scores, checkpoint reopen, separate human
  approvals, and count-only response persistence. The production frontend
  build passed with existing warnings. No live provider requests were made.

## 2026-12-03 — Supervisor selection and response grounding

- Routed straightforward company and project record lookups through the
  authorized adapters without a planning call. Kept all 56 capabilities
  available through the existing registry and authorization rules.
- Prevented unexecuted planner prose from being published as live results.
  Bound omitted project IDs for read tasks from trusted context while rejecting
  mismatches and leaving write targets subject to existing validation.
- Extended streamed summaries with returned counts, record identifiers and
  mutation receipts. The frontend and event contracts were preserved.
- Passed 82 focused tests with disposable PostgreSQL and mocked providers.
  The real department adapter verified company isolation, ordered response
  deltas and the persisted message. No live provider requests were made.

## 2026-12-03 — AI Workspace visual refinement

- Refined the chat, floating composer, conversation sidebar, rich results,
  approval presentation, and execution timeline in both themes.
- Adjusted office lighting and framing. Projected labels prioritize selected
  and active characters, avoid collisions, and fall back to an accessible
  agent roster when space is tight. Fixed a minimum-height rule that clipped
  the canvas and camera controls inside the desktop panel.
- All 41 frontend tests passed, including capability renderer coverage,
  WebSocket replay, approvals, office navigation, and label placement. Lint
  and the production build completed with existing warnings.
- Reviewed the actual Workspace components in local Chrome using the built-in
  synthetic demo. Checked both themes, sidebar collapse, keyboard panel
  resizing, office fullscreen, and the completed four-task timeline. Live
  provider calls and production data were outside this visual verification.

## 2026-12-03 — Rich Workspace responses

Supervisor chat renders typed result views for all 56 registered capabilities.
It shows tables, profiles, rankings, citations, message headers, and mutation
receipts. The existing approval action is available in chat with a structured
review. Unknown capabilities use a scalar-field fallback.

The existing ordered journal associates rich results with the saved assistant
message on replay. New presentation fields come from validated specialist
outputs. Gmail message bodies, mailbox IDs, attachments, and page tokens stay
out of the new presentation fields. Older events use the fields they recorded.
No provider calls were added.

Ten focused frontend tests and two backend projection tests passed. The
production build passed with existing CSS and chunk-size warnings. A local
browser fixture verified a department table and count bars, an employee rank,
a page citation, a Gmail thread, and a mutation result. Live provider and
deployed Workspace checks were outside this verification.

## 2026-12-03 — Supervisor planning request size

Captured the actual Groq SDK JSON body offline for the 56-capability registry.
The original body used 55,365 bytes without history and 73,713 bytes with 12
synthetic history turns. Capability schemas occupied 37,229 bytes before
message escaping. The response-tool schema occupied 1,752 bytes.

The compact planner catalog retains all authorized capability names, input
names, output references, and approval indicators. It adds type and enum hints
for up to eight capabilities relevant to the request. Planner history is
capped at 2,400 UTF-8 bytes. The same wire fixtures now use 22,128 and 24,644
bytes. The Groq Supervisor completion limit is capped at 3,072 tokens.

Simple greetings bypass the provider. An unchanged payload rejected with
HTTP 413 is suppressed for 60 seconds in the configured Django cache. The
planner logs only sizes and sanitized diagnostics. The production rejection
body and account-specific threshold were unavailable.

One live `openai/gpt-oss-120b` request selected `database.list_projects` from
the complete catalog in 1.97 seconds. Groq reported 4,519 input and 201 output
tokens. The plan was validated without dispatching it.
All 51 focused planner, gateway, integrated graph, and persistent Supervisor
unit tests passed. Django's system check passed.

## 2026-12-02 — End-to-end workflow verification · Phase 05

Confirmed a Workspace authorization gap: `workspace_grants` omitted the
Matching capability sets. Company members now receive Matching reads, while
writer roles receive Matching mutations together with the existing
`projects.write` and `approvals.decide` permissions. Added a role-grant
regression and a Supervisor test proving disposable project deletion is
approval-gated: rejection preserves the project, and approval deletes it.
Updated the Phase 05 guide to reflect the later approval-gated real adapters.
No business schema or migrations changed.

- Focused PostgreSQL verification passed **13 tests in 41.404 seconds**:
  Workspace capability grants and approval APIs, approved project planning
  and XGBoost matching, recommendation save/status/assignment, Project
  requirement updates, and project-deletion approval/rejection.
- A preceding focused Workspace/Matching run passed **18 tests**. The
  frontend approval suites had already passed **36/36 tests**; no browser
  session was run.
- Tests use mocked Supervisor plans and synthetic fixtures. Matching scores
  are produced by the existing XGBoost model, not an LLM. No migrations,
  push, or deployment occurred.
- A synthetic live Project Agent workflow was attempted with Groq retries
  disabled, but the Django interactive-shell wrapper reported syntax errors
  while serializing its final result. Its workflow outcome, provider status,
  request count, token usage, and duration could not be recovered. The
  isolated `test_Agentix` database was subsequently verified clean (zero
  companies, projects, recommendations, and Workspace conversations). No
  further provider calls were made; live end-to-end verification remains
  unconfirmed and is postponed until paid API credits are available.

## 2026-12-02 — Supervisor integration verification · Phase 04

Verified the complete 56-capability registry against its real adapters: all
56 capabilities have matching handlers, all handlers bind, and there are no
stale handler registrations. Every input and output contract is a Pydantic
schema with extra fields forbidden and generates a JSON schema. Added
regressions for per-capability permission visibility, approval visibility,
and a typed Database → Project → Matching dependency plan. Existing
capability suites exercise the authenticated approval and mutation flows.
No integration defect was reproduced and no runtime behavior change was
needed.

- `manage.py test orchestrator.test_database_capabilities
  orchestrator.agents.matching.test_capabilities
  orchestrator.test_project_capabilities orchestrator.test_workspace_runs
  orchestrator.test_supervisor_console orchestrator.test_supervisor_planner
  orchestrator.test_real_dispatch orchestrator.test_persistent_supervisor
  orchestrator.test_project_creation_workflow --keepdb`: 116 tests run,
  106 passed and 10 skipped.
- The focused Supervisor planner suite passed all 24 tests, including the
  catalog and cross-agent dependency regressions. Django system checks passed.
- All provider behavior was mocked or offline; no live API requests,
  migrations, push, deployment, or Phase 05 work occurred.

## 2026-12-02 — Project Agent capability expansion · Phase 03

Registered seven Project capabilities for company-scoped requirement
retrieval, team-assignment details, existing-project analysis, and
approval-gated requirement create/update/delete. Added strict contracts,
bounded project snapshots, role and membership checks, stale approval review,
transactional idempotency receipts, and Supervisor/Workspace result and grant
projections. Requirement skills and roles remain approved-schema text fields;
read outputs also enforce field length bounds instead of truncating stored
values. No business models or migrations changed. The complete Supervisor
registry contains 56 capabilities, including all five Phase 02 Matching additions.

- `manage.py test orchestrator.test_project_capabilities
  orchestrator.test_workspace_runs orchestrator.test_supervisor_console
  --keepdb`: 24 tests run, 15 passed and 9 skipped.
- After tightening strict Project capability response bounds, the focused
  PostgreSQL test run passed all 7 Project capability tests.
- Focused Project and Phase 01/02 registry rerun: 11 tests passed, including
  the updated registry-count assertions and mocked approval/resume workflow.
- A broader 116-test regression run initially had two failures because the
  Phase 01/02 registry tests still expected 49 capabilities; those assertions
  now expect 56 and the focused rerun passed. The first workflow test also
  exposed an adapter approval-argument mismatch, fixed before the passing
  workflow rerun.
- The initial PostgreSQL test invocation could not create `test_Agentix`
  because it already existed; subsequent runs used `--keepdb` and preserved
  that database. `manage.py check`, `makemigrations --check --dry-run`, and
  `git diff --check` passed.
- All provider responses were mocked. No live LLM request, business-schema
  migration, push, or deployment occurred.

## 2026-12-01 — Manual Workspace AI Agent Management

Added a separate `/ai-agents` management route and sidebar entry while
preserving `/agents` for the AI Workspace. The company-scoped directory
supports search, status filtering, role-based CRUD, form validation, and
explicit deletion warnings for dependent project assignments and
recommendations. No schema or backend behavior changed.

- `node --test tests/agent-management.test.js`: 3 tests passed.
- Targeted `oxlint` and the production frontend build passed. Build output
  retains existing CSS at-rule and large-chunk warnings; full lint also reports
  existing warnings outside the changed files.
- Mock-backed local browser verification passed create, edit, delete, search,
  member read-only controls, light/dark theme toggling, and preservation of the
  `/agents` AI Workspace route. Its unrelated workspace API requests were not
  mocked and returned 502 during the route check; no workspace code changed.

## 2026-11-30 — Workspace WebSocket transport

Added JWT-authenticated Channels subscriptions, a Redis channel layer and
Uvicorn startup. Verified private conversation delivery and reconnect against
local Redis. See [WebSocket infrastructure](ai_workspace_implementation/08_WEBSOCKET_INFRASTRUCTURE.md).

## 2026-11-30 — Private Workspace conversation history

Added authenticated, company-scoped conversation and message APIs and connected
the Workspace sidebar. Reopened saved transcripts after refresh and sign-out.
See [conversation persistence](ai_workspace_implementation/07_CONVERSATION_PERSISTENCE.md).

## 2026-11-30 — Chat-first Living Workspace layout

Moved the office and compact activity timeline into a resizable right column
and pinned the composer below the chat scroll area. Verified the desktop,
tablet and mobile layouts, fullscreen office and linked agent selection.

## 2026-11-30 — Centralized LLM gateway

Moved Gmail and RAG generation under the shared specialist provider selection.
Added optional Cerebras, bounded planning history, and metadata-only usage
logging. Two live Groq requests validated structured planning and streaming.
See the [LLM gateway guide](llm_implementation/01_CENTRALIZED_LLM_GATEWAY.md).

## 2026-11-30 — Living Office graphics recovery

Stabilized WebGL setup and added context-loss recovery. Verified mode switches
and forced WebGL context loss and restoration in Balanced and Efficient.
Seven focused tests, focused lint, and the production build passed. The trigger
for the original intermittent loss was not reproduced.

## 2026-11-30 — Living Office idle visits

Added two-agent conversations, coffee and lounge visits, and task-driven
return to assigned desks using the existing office rigs and walking clips.

## 2026-11-30 — Living Office character movement

Added procedural skeletal clips, staggered idle walks on separated routes,
and desk-return behavior linked to task state. Verified seven-agent movement,
chair docking, and dispatch during an idle walk. All 19 frontend tests passed.
See [character movement and animations](ai_workspace_implementation/05_CHARACTER_MOVEMENT_AND_ANIMATIONS.md).

## 2026-11-30 — Living AI Workspace prototype

Replaced the active AI Workspace route with a 3D office, Supervisor Chat and
agent timeline driven by one mock event adapter. The protected preview uses
the existing authentication, company selection and theme controls. Verified
parallel and dependent tasks, both simulated approval outcomes, and round-trip
Manual Workspace navigation. All 16 frontend tests passed. See the
[verification guide and screenshots](ai_workspace_implementation/04_FRONTEND_VERIFICATION.md).

## 2026-11-30 — Manual Workspace analytics dashboard

Added the company-scoped dashboard endpoint and redesigned the Manual Workspace
view around server-calculated workforce, project, document and integration
metrics. The existing creation forms open directly from authorized dashboard
shortcuts. Verified company isolation and fixture counts on disposable PostgreSQL,
and checked company switching, form entry, themes and responsive widths in the
browser. All 124 backend regressions and 7 frontend tests passed. See the
[backend contract](dashboard_implementation/01_BACKEND_ANALYTICS.md) and
[frontend guide and screenshots](dashboard_implementation/02_FRONTEND_DASHBOARD.md).

## 2026-11-28 — Synthetic demo company seeding

Added an opt-in Django command for an isolated demo company, workforce,
and projects with model-compatible matching requirements. See the
[Dokploy seeding instructions](deployment/DOKPLOY.md#seed-a-demo-company-after-deployment).

## 2026-11-23 — Dokploy production deployment preparation

Added an ARM64-targeted Django and PostgreSQL/pgvector Compose stack, an
isolated production settings profile, persistent checkpoint provisioning,
and an operations guide. See the [Dokploy deployment guide](deployment/DOKPLOY.md).

## 2026-11-22 — Groq Supervisor root structured-output failure

Recovered a root Pydantic `model_type` error from the failed Flutter
checkpoint. Changed the Groq Supervisor response format to one typed
function call and added safe parser-stage diagnostics. See
[the provider guide](orchestrator/LLM_PROVIDERS.md#supervisor-groq-structured-decision-troubleshooting).

## 2026-11-22 — Supervisor clarification continuity

Preserved the original request and user-provided deadlines in real
conversation checkpoints. Kept project approval on the authenticated graph
interrupt and retained safe plan-validation details in checkpoints.
See [multi-turn deadlines and approval](orchestrator/SUPERVISOR_PHASE_06.md#multi-turn-deadlines-and-write-approval).

## 2026-11-22 — Disposable Supervisor console write testing

Added an opt-in console write flag with live `test_Agentix` checks on the
ORM, checkpoints and journal. Added project approval review and creation
result projections, prepared five synthetic ranking candidates, and verified
22 workflow and console tests without live providers. See
[the browser test guide](orchestrator/SUPERVISOR_PHASE_06.md#disposable-browser-test-for-project-creation).

## 2026-11-22 — Supervisor invalid-plan diagnostics

The prior single live Supervisor response reached the static plan validator
and returned `invalid_plan`; its proposed plan was not persisted, so the exact
rejected rule cannot be reconstructed. No further provider requests were made.

Static validation now emits server-side structured diagnostics with a stable
rule and error code, and safe task/capability/dependency/reference identifiers
where available. Pydantic failures include bounded field locations and error
types, never input values. Public planning and execution errors remain generic.
The Supervisor prompt now documents the valid
`project.plan → database.create_project → matching.rank` chain and its
top-level output references.

Offline verification confirms that the three-task plan passes real-adapter
planning validation; the Project Agent `structured_output` resolves into the
strict creation schema, the create output's `project_id` resolves into
matching, and the trusted deadline remains `2027-03-30`. Approval capability
visibility and the `projects.write`, `projects.read`, and `workforce.read`
permissions remain enforced.

Verification:
- Full orchestrator suite: 186 tests, 177 passed and 9 skipped.
- Django system checks passed.
- `git diff --check` passed.
- No live provider requests or business database writes were made.

## 2026-11-22 — Single live Supervisor workflow attempt

The Supervisor deadline guard now accepts unambiguous month-name dates and
normalizes them to ISO form; the explicit `March 30, 2027` case is covered by
the planner tests. Before creating fixtures, the live runner forced Django
and checkpoint connections to `test_Agentix` and verified both against the
loopback PostgreSQL server. The repository's default `Agentix` connection was
only inspected read-only.

Exactly one user request was sent to Groq (`openai/gpt-oss-120b`). The
Supervisor returned `planning_error` with `invalid_plan` after one response
(1,808 input tokens, 920 output tokens; finish reason `stop`). The structured
plan failed static validation, but the current planner reports only the
generic code, so the specific rejected constraint and a Pydantic location
were not available. No provider HTTP error or rate-limit diagnostic was
reported. The Project Agent did not run; no approval was reached, no project
or requirements were saved, and matching was not invoked. No retry or second
live request was made.

The temporary owner, company, membership, department, 12 skills, five
employees, profiles, and assignments were removed. Exact-ID checks found no
fixture rows; the run's checkpoint, write, and blob rows were zero, and
project/requirement/receipt totals returned to baseline. Focused planner
regressions passed (19 tests); the previously completed full offline suite
remains 171 passed and 9 skipped.

## 2026-11-22 — Project deadline flow and offline verification

Added an optional ISO date deadline to the Project Agent specification,
validated its calendar value, and instructed the agent never to infer or
invent one. The Supervisor binds the deadline only from an explicit user
request, passes it through Project planning and the approved create input,
and rejects a specification that does not match that trusted date. For a
new project-and-matching request without a valid date, it asks before
dispatching agents or opening a write approval. For existing-project matching,
the date is loaded from the authorized company-scoped project record.
The mapper and approved creation transaction save it to `Project.deadline`;
the date is also included in the approval review and durable idempotency
payload. No business schema or matching features changed.

Verification on disposable PostgreSQL `test_Agentix`:
- Full orchestrator suite: 180 tests run, 171 passed, 9 environment-dependent
  tests skipped.
- Django system checks passed.
- `makemigrations --check --dry-run` reported no changes.
- `git diff --check` passed.
- Approved mock workflow persisted the requested deadline and completed
  matching with the existing XGBoost model.
- Missing and invalid deadlines were clarified before Project Agent
  execution or database writes.
- No live provider calls were made; project, requirement, receipt, and
  checkpoint table counts were zero after the run.

## 2026-11-22 — Project workflow verification

Verified the Supervisor project-creation path on the local, isolated
PostgreSQL `test_Agentix` database. Corrected the approval-required capability
visibility, retained trusted execution identity through the write adapter,
required a matching approval record at real dispatch, accepted the validated
Project Agent output envelope for dependent task references, and enforced
company-scoped skill lookup instead of trusting generated taxonomy claims.
Requested skill and role names are saved only in the approved requirement text
fields; no business schema or matching artifacts changed.

Added PostgreSQL coverage for approval pause/resume/rejection, no pre-approval
write, retry and concurrent duplicate recovery, transaction rollback,
conflicting payloads, capability authorization, matching handoff, and
checkpoint cleanup. The matching handoff reaches the saved project ID, but
the existing matcher refuses inference when `Project.deadline` is absent. The
Project Agent schema and requested scenario provide no explicit deadline, so
no date was synthesized and the real-provider test was not started.

Verification:
- 169 orchestrator tests passed; 9 environment-dependent tests were skipped.
- Django system check passed.
- Migration check and disposable-database migration plan showed no pending
  changes.
- `git diff --check` passed.
- PostgreSQL identity was `test_Agentix` on local loopback; all temporary
  business rows and the test's checkpoint rows were absent after cleanup.
- Zero live LLM requests and zero provider tokens were used.

## 2026-11-22 — Project creation and employee matching workflow

Added `database.create_project` to the Supervisor capability registry with a
Pydantic project specification input and strict creation output. A deterministic
mapper converts supported Project Agent fields into `projects` and
`project_requirements` records. It resolves existing company skills, reports
unresolved skills, and preserves the complete specification in workflow results.

Real persistent execution now supports approval gates. Approval review payloads
show the project name, description, roles, skills, saved fields, and persistence
status. Rejection and expiration block dependent matching.

Added `ProjectCreationReceipt` with a company-plus-operation unique constraint.
The operation identity covers company, thread, execution, and task. The stored
canonical mapping enables duplicate recovery and conflicting-payload rejection.
The project and requirements are committed atomically in the same transaction
as the receipt.

Verification:
- 160 orchestrator tests passed; 9 environment-dependent tests were skipped.
- Django system check passed.
- Migration check reported no pending model changes.
- `git diff --check` passed.
- No real provider call was made during implementation.

## 2026-11-22 — Supervisor simplification refactor

Made the agent registry the source of capability schemas and real adapter
bindings. Removed the duplicated `CONTRACTS` table from real dispatch, added
registry-bound real adapters, and replaced the Project Agent's index-based
tool-result pairing with `tool_call_id` correlation.

Extracted Supervisor initialization, execution, finishing, observation,
scheduling, and routing into dedicated graph modules while preserving the
public builder functions and mock, real, planning, and persistent modes.
Updated the orchestrator architecture documentation.

Verification after the refactor:
- 156 orchestrator tests passed; 9 environment-dependent tests were skipped.
- Django `manage.py check` passed.
- `makemigrations --check --dry-run` reported no changes.
- `git diff --check` passed.
- No migrations or business database writes were added.

The exactly-one live Supervisor preflight did not dispatch an API request.
The isolated PostgreSQL `test_Agentix` database contained no active owner
company membership fixture, and creating such a fixture would have written
business data. The live test was stopped before provider invocation.

## 2026-11-22 — Parallel Project synthesis rejection

Recovered HTTP 413 and Groq `rate_limit_exceeded` from the failed Project
branch of a real parallel run. Preserved that specific classification in the
adapter and console, and reproduced it alongside successful mocked Research.
See the [Project Agent guide](orchestrator/PROJECT_AGENT.md#parallel-flutter-request).

## 2026-11-22 — Project structured-output shape and field diagnostics

Distinguished LangChain response envelopes from bare Project specifications.
Enforced strict scalar validation on first parse and added schema-bounded
location and type diagnostics to logs, checkpoints, and console events.
See the [Project Agent guide](orchestrator/PROJECT_AGENT.md#structured-output-field-diagnostics).

## 2026-11-22 — Project Agent diagnostic propagation

Recovered Pydantic `model_type` and finish reason `stop` from the repeated
Flutter request. The console execution API and new SSE entries now preserve
the safe Project error details from the checkpoint. See the
[Project Agent guide](orchestrator/PROJECT_AGENT.md#repeated-flutter-request).

## 2026-11-22 — Flutter Project Agent validation failure

Recovered the failing live console checkpoint and confirmed the Project
Agent received its model responses before failing output validation. Added
safe parser categories, finish reasons, and console stage reporting.
The historical response shape could not be reconstructed. See the
[Project Agent guide](orchestrator/PROJECT_AGENT.md#flutter-console-failure-diagnosis).

## 2026-11-22 — Gemini and Supervisor provider fallback

Added the Gemini Developer API integration and configurable planning-only
fallback between Groq, Gemini, and OpenRouter. All 148 distinct orchestrator
tests passed across disposable PostgreSQL runs. No live provider calls were
made. See [LLM provider configuration](orchestrator/LLM_PROVIDERS.md).

## 2026-11-22 — Supervisor real-mode stabilization

OpenRouter returned two valid decisions. Groq rate-limited Project Agent
synthesis after the tool-planning phase. Added safe stage diagnostics and
validated the read-only console path offline. Across disposable PostgreSQL
runs, 134 distinct tests passed. See
[Supervisor Phase 07](orchestrator/SUPERVISOR_PHASE_07.md).

## 2026-11-22 — Phase 04 stabilization

Traced Research failure to Groq HTTP 400 `tool_use_failed` after a successful
Tavily search and source read. Separated structured synthesis from research
tool use, fixed equivalent root URL grounding, and preserved safe failure
diagnostics. Live Research returned a verified Python documentation citation.
The Project adapter passed a complete mocked specification run, but its one
live test returned no valid specification. All 112 orchestrator tests passed.
See [Phase 04 verification](orchestrator/SUPERVISOR_PHASE_04.md#stabilization-verification)
for usage and limitations.

## 2026-11-22 — Supervisor Phase 04 real specialist adapters

Added an explicit real execution mode with four fixed adapters, active
membership checks, output validation, mapped errors, and provider usage
metadata. The existing mock and planning-only entry points remain.

All 107 orchestrator tests passed on in-memory SQLite, including nine adapter
tests. Django checks and diff hygiene passed. The controlled ORM and
XGBoost integration passed on disposable fixtures. The Research integration
made one Tavily search and received two Groq responses but produced no
validated findings. No OpenRouter requests or production database writes
were made. See [Supervisor Phase 04](orchestrator/SUPERVISOR_PHASE_04.md).

## 2026-11-22 — Supervisor Phase 03 integrated mock execution

Connected planner decisions to the existing validated mock scheduler and
added typed result aggregation and a deterministic assistant reply. Prior
results are kept separate from the current run. Fixed an integrated state
schema mismatch that prevented a mock preflight rejection from surfacing
its final decision.

All 98 orchestrator tests passed on in-memory SQLite, including 10 new
integrated tests. The focused Supervisor run passed all 43 tests. Django
checks and diff hygiene passed. No providers, real specialist agents, or
PostgreSQL writes were used. See
[Supervisor Phase 03](orchestrator/SUPERVISOR_PHASE_03.md).

## 2026-11-22 — Supervisor Phase 02 conversational planner

Added a planning-only LangGraph entry point, five typed conversation outcomes,
an authorized capability catalog, and independent validation of proposed plans.
The original Phase 01 mock executor remains available. Prior messages and results
remain in state, and only bounded history and result metadata enter the prompt.

All 88 orchestrator tests passed on in-memory SQLite, including 13 Phase 02 and
20 Phase 01 tests. Django checks and diff hygiene passed. The first live
`openrouter/free` request returned HTTP 429 and a structured planning error.
The second scenario was skipped. No specialists ran and no external database
was written to. See [Supervisor Phase 02](orchestrator/SUPERVISOR_PHASE_02.md).

## 2026-11-22 — Supervisor Phase 01 foundation

Added the reusable mock-only LangGraph, typed state and task results,
trusted runtime context, specialist capability registry, and deterministic
plan validation. Thread barriers proved independent tasks overlapped
and their validated outputs reached a dependent task after fan-in.

The orchestrator passed 73 tests with in-memory SQLite, including 55
existing regressions. The final focused foundation suite passed 20 tests.
Django checks, the PostgreSQL migration dry run, dependency checks, and
diff hygiene passed. No live agents, provider calls, or PostgreSQL writes
were used. See [Supervisor Phase 01](orchestrator/SUPERVISOR_PHASE_01.md).

## 2026-11-22 — OpenRouter provider

Added the official LangChain OpenRouter adapter to the shared factory. Groq
remains the default. Independent Supervisor and specialist settings select
provider and model. OpenRouter accepts explicitly free routes, requires
requested capabilities, and surfaces sanitized errors without retrying.
OpenRouter structured results use tool arguments validated by Pydantic.

OpenRouter lists Nemotron 3 Ultra and 3.5 Lightning free variants as
tool-capable without native JSON schema. Use `openrouter/free` as an
opt-in smoke-test candidate until a specific model passes live checks.
No OpenRouter credential was configured, so no live requests were sent.
Fifteen offline tests passed, including five factory tests. Mocked HTTP
responses exercised the actual SDK for chat, Pydantic task plans, tool
arguments, usage metadata, and HTTP 429/404/503 without retries.
Dependency and diff checks passed. No database writes were performed.

## 2026-11-22 — Agent 05 Tavily search

Replaced DDGS with Tavily Basic through HTTPX. The search tool preserves
provider source metadata, reports credit usage when available, and surfaces
missing credentials, timeout, authentication, and quota errors. The existing
Tavily environment value was present and left unchanged.

All 10 focused Research Agent tests passed. Django checks, dependency checks,
and diff hygiene passed. The live verification and PostgreSQL regression
commands did not return results after the escalated execution was denied.

## 2026-11-22 — Agent 05 integration diagnostics

Confirmed a direct DDGS timeout and empty results from eight DDGS searches
during the two requested live verification turns. Groq tool calling worked
on the configured model and the earlier HTTP 400 did not reproduce.
Added sanitized provider error fields, retained streamed diagnostics, and
stopped the agent locally after search failure. No live sources were returned.
See [Research Agent live integration findings](orchestrator/RESEARCH_AGENT.md#live-integration-findings).

## 2026-11-22 — Agent 05 Research Agent

Added standalone LangChain research with DDGS DuckDuckGo search, a public
HTTP(S) reader with address pinning and redirect checks, typed findings,
and citation validation against tool evidence from the current turn.
See [Research Agent](orchestrator/RESEARCH_AGENT.md) for command usage.

Attempted exactly two live Groq scenarios, the Flutter update request and
the Django REST Framework versus FastAPI comparison. Each returned
`BadRequestError`. The console observed no model responses or token usage
and could not validate a live report. Direct DuckDuckGo probes for both
topics returned no usable URLs, so live page extraction was not exercised.
Agent 05 remains pending successful live verification.

## 2026-11-22 — Agent 03 conversation fixes

The console retains the last validated matching result until reset. Ranking
comparisons use the saved scores, skill overlap, and exact role-match flags.
The response describes observed features without attributing causality.
Missing projects return a validated `not_found` result.

Two turns ran live against synthetic PostgreSQL fixtures. The follow-up
recovered the prior project but reran ranking and returned no comparison
(1,702 tokens). The invalid project returned `not_found` (1,198 tokens).
The follow-up renderer was corrected afterward and tested locally with both
tool and no-tool responses. The live run used four requests and 2,900 tokens.
The synthetic database created by this run was removed successfully.

## 2026-11-22 — Agent 03 minimal live verification

Ran the existing `test_matching_agent` console on an isolated PostgreSQL
database with synthetic fixtures and the configured `openai/gpt-oss-120b`.
The run used a 768-token completion limit and disabled provider retries.
It sent exactly three prompts and received five Groq responses. Token usage
was 2,672 input and 1,121 output tokens, or 3,793 total. No quota error occurred.

| Prompt | Observed outcome | Requests | Tokens |
| --- | --- | ---: | ---: |
| Find the top 2 employees for project 1. | Ranking tool returned fixture employees 2 and 1 in order, with verified scores 0.2738877534866333 and 0.14778979122638702. | 2 | 1,574 |
| Why is the first employee ranked higher than the second? | No tool call. Console asked for a project ID and supplied no explanation. | 1 | 966 |
| Find employees for project 999999999. | Context tool was called. Console returned an empty failed result, but replaced the missing-project error with a generic request for a project ID. | 2 | 1,253 |

All 38 orchestrator tests passed on a separate fresh PostgreSQL database.
The legacy `ai_model` suite still has two previously observed setup errors
when deserializing its separate joblib artifact (`input stream corrupted`).
The live console database teardown reported two open sessions and left the
synthetic test database in place. Agent 03 remains partially live-verified.

## 2026-11-22 — Independent Project Planning Agent

Implemented Agent 02 with LangChain `create_agent`, the shared Groq factory,
an external system prompt, strict nested project-specification schemas, seven
read-only planning tools, multi-turn input, validated clarification and
unsupported outcomes, company skill-taxonomy matching, and a standalone
scenario console. The agent never writes project data, fabricates saved IDs,
calls the Database Agent, performs employee matching, or modifies `ml_engine`.

Groq rejects native JSON response mode when combined with tools. The runtime
therefore uses a tool-capable conversational pass followed by a tool-free
native JSON-schema validation pass. Live testing found and fixed written and
hyphenated deadline extraction, completion truncation, Groq response-strategy
compatibility, excess validator context, unverified skill taxonomy labels, and
Windows UTF-8 console output.

Verification on the final local implementation:

- 23 focused Project Agent tests passed against PostgreSQL `test_Agentix`.
- All 10 existing Database Agent regression tests passed in the same run (33
  combined tests).
- `manage.py check` passed with no issues.
- `makemigrations --check --dry-run` reported no changes.
- `pip check`, Python compilation, and `git diff --check` passed.
- No `ml_engine` source or artifact was modified.

Live Groq verification used `openai/gpt-oss-120b`. A detailed food-delivery
scenario completed with validated structured output (6 model requests and 6
responses). A basic e-commerce clarification completed (2 requests and 2
responses); a deterministic formatter was then added to show its validated
questions. The technology-selection run made 3 requests: the two tool-agent
responses succeeded, while the JSON-schema validation request was rejected
after the organization reached its 200,000-token daily limit. The remaining
multi-turn, revision, role/skill, planning, persistence-refusal, and long-input
live scenarios could not be run after that provider quota failure. Because the
final risk schema and deterministic clarification formatting were added after
the successful calls, the complete A–I matrix still requires a quota-reset
rerun. Agent 02 therefore remains in verification rather than being marked
2/10 complete. No Agent 03 or Supervisor work was started.

## 2026-11-22 — Real Groq verification

The real Database Agent was tested against the isolated PostgreSQL
`test_Agentix` database using `openai/gpt-oss-120b`.

Six read-only API calls passed for capability explanation, department listing,
Python-skill employee search, active-project listing, department head-count
summarization, and cross-company access denial. Nine subsequent write,
follow-up, approval, and invalid-request calls passed or failed exactly as
intended.

Live verification created department ID 1075 as "AI Development", read it
through conversation memory, renamed it to "AI Research", verified both
states through Django ORM, prepared and rejected deletion, prepared and
approved deletion, and verified that the row was removed through Django ORM.
An invalid department ID was rejected safely.

A tool-result serialization defect was found and fixed. Tool successes now
return JSON-serializable result dictionaries instead of Pydantic instances
that LangChain exposed as non-structured string representations. The
configuration was changed from the unavailable `llama-3.3-70b-versatile`
model ID to `openai/gpt-oss-120b`. No live Groq key or private configuration
was written to the repository.

## 2026-11-22 — Independent Database Agent

Implemented the first specialist Database Agent under the existing
`orchestrator` app. Added the LangChain `create_agent` interface, Groq LLM
factory, external Markdown system prompt, Pydantic execution schemas,
trusted database execution context, company and role authorization, bounded
ORM tool registrations, conversation context handling, and standalone approval
records for destructive operations.

Implemented tools cover departments, employees and AI profiles, employee
skill relationships, skills, projects and requirements/member assignments,
company information and memberships, stored recommendation records,
department/project summaries, and duplicate detection. The agent does not use
raw SQL, call `ml_engine`, generate recommendations, retrain the model,
build a LangGraph Supervisor, or modify the approved business schema.

Verification:
- `python manage.py check`: passed.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- `python manage.py test orchestrator --keepdb --verbosity 2`: 10 focused tests
  passed against the existing PostgreSQL `test_Agentix` database.
- `python -m pip check`: passed with no broken requirements.
- No live Groq request was sent in automated tests.

## 2026-11-22 — Orchestrator reset to clean baseline

Removed the experimental orchestration implementation from the Django app.
Preserved the ML source, model artifacts, app migrations, and existing
database. Removed the test chat route and Groq settings and trimmed the
requirements manifest to the Django/backend and ML runtime dependencies. The
former orchestration progress and architecture notes are historical only.

Before cleanup, all 13 ML engine loading, prediction, feature, eligibility,
and ranking tests passed. After cleanup, `manage.py check`,
`makemigrations --check --dry-run`, and `pip check` passed. A direct load and
reference prediction returned class 1 with score 0.9938563704. All six ML
source files and both model artifact hashes matched their pre-cleanup values.
Two generated `.pyc` cache files were refreshed by the pre-cleanup test run;
the model code and artifacts were not changed.

## 2026-11-22 — Supervisor developer chat

Added a default-off staff testing route with authenticated session
ownership, live company scope, and CSRF-protected turns and approvals.
See [Phase 09 progress](orchestrator/PROGRESS.md) for verification.

## 2026-11-22 — Employee Matching Agent

Added matching over a verified database prerequisite using the existing
eligibility, feature, inference, and ranking engine. See
[Phase 08 progress](orchestrator/PROGRESS.md) for verification and limitations.

## 2026-11-22 — Trusted caller context and Database Agent

Added verified Django caller context, scoped conversation access, and five
bounded read capabilities for workforce and project data. See
[Phase 07 progress](orchestrator/PROGRESS.md) for verification and limitations.

## 2026-11-22 — Supervisor integration and stabilization

Added end-to-end mock capability tests. Isolated worker invocation from
parent checkpoint configuration and enforced object-shaped handler results.
See [Phase 06 progress](orchestrator/PROGRESS.md) for verification.

## 2026-11-22 — Recovery, limits, and approval

Added structured task failures, bounded retries for explicitly idempotent
capabilities, and configurable scheduling limits. Checkpointed runs now pause
for authorized approval and resume from the saved task records. See
[Phase 05 progress](orchestrator/PROGRESS.md) for verification and limitations.

## 2026-11-22 — Supervisor conversation checkpointing

Added checkpoint injection, an ownership-gated conversation service, and
safe restoration of completed turns. Interrupted executions require
recovery. See [Phase 04 progress](orchestrator/PROGRESS.md).

## 2026-11-22 — Supervisor developer console and SSE

Added staff-only Django conversation and approval endpoints, an HTML console,
and a replayable event journal driven by LangGraph updates. Verified all nine
Phase 06 tests and all 122 prior orchestrator tests across disposable
PostgreSQL runs. See [Supervisor Phase 06](orchestrator/SUPERVISOR_PHASE_06.md)
for startup, event contracts, and recovery limits.

## 2026-11-22 — Supervisor Phase 05 PostgreSQL checkpoints and approvals

Added signed, company-scoped conversation threads, PostgreSQL checkpoint
storage and single-use LangGraph approval interrupts for mock execution.
The isolated PostgreSQL run passed all 122 orchestrator tests, including
10 Phase 05 cases. Real dispatch remains read-only. See
[Supervisor Phase 05](orchestrator/SUPERVISOR_PHASE_05.md) for setup,
verification and recovery limits.

## 2026-11-22 — Dependency-aware Supervisor execution

Added LangGraph task fan-out and result merging, dispatch authorization,
validated handler contracts, and run history. See
[Phase 03 progress](orchestrator/PROGRESS.md) for verification.

## 2026-11-22 — Supervisor planning

Added structured Groq planning, trusted capability filtering, and deterministic
plan validation to the Supervisor graph. See
[Phase 02 progress](orchestrator/PROGRESS.md) for verification.

## 2026-11-22 — Supervisor foundation

Added the deterministic LangGraph foundation and its dependency pins.
All 26 orchestrator tests, Django system checks, and the dependency check
passed. See [Phase 01 progress](orchestrator/PROGRESS.md) for the version
changes and implementation decisions.

## 2026-11-21 — Orchestrator shared LLM Factory

### Changes

- Added `orchestrator/core/config.py`, `llm_factory.py`, `exceptions.py`, and
  package initialization.
- Added Groq configuration through Django settings and environment variables:
  `GROQ_API_KEY`, `GROQ_MODEL_NAME`, and `GROQ_TEMPERATURE`.
- Added the reusable, thread-safe cached `get_llm()` factory for Groq.
- Added LangChain Groq 1.2.1 to the root Python requirements.
- Added factory tests using mocked `ChatGroq` initialization only.
- Did not add agents, LangGraph, shared memory, APIs, models, migrations,
  database writes, or external startup calls.

### Verification

- `python manage.py test orchestrator --verbosity 2`: 19 tests passed.
- `python manage.py check`: passed; no issues reported.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- `.venv-ml python -m pip check`: no broken requirements found.

## 2026-11-21 — Orchestrator Phase 3 employee matching

### Changes

- Reused the previously tested exploratory feature, eligibility, and ranking
  algorithms inside `orchestrator/ml_engine/`.
- Implemented read-only company-isolated ORM snapshot assembly for project
  candidates, exact 16-feature extraction, owner-specified hard exclusions,
  verified predictor integration, and deterministic probability ranking.
- Kept feature mapping marked `EXPLORATORY_UNVERIFIED`; missing profiles,
  skills, roles, requirements, deadlines, proficiency, and years are blocked
  rather than imputed.
- Added focused synthetic-object tests for exact feature order/calculations,
  eligibility, ranking, company isolation, missing data, and prediction
  integration.
- Did not change Django models, migrations, APIs, recommendations, project
  members, or any database records.

### Verification

- `python manage.py test orchestrator --verbosity 2`: 13 tests passed.
- `python manage.py check`: passed; no issues reported.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- No compatibility issues were found in the shared Python 3.13 `.venv-ml`.

### Remaining uncertainty

- The original training feature-generation source and label-generation process
  remain unavailable. The implemented text parsing, exact skill matching,
  arithmetic means, role matching, deadline calculation, and unit usage are
  therefore exploratory adaptations of the previously tested implementation,
  not verified production training formulas.

## 2026-11-21 — Orchestrator model loader and predictor

### Changes

- Added cached loading of the fitted preprocessor and native XGBoost artifact
  inside `orchestrator/ml_engine/loader.py`.
- Added exact 16-feature validation and saved-estimator batch prediction inside
  `orchestrator/ml_engine/predictor.py`.
- Did not add feature extraction, eligibility, ranking, database queries,
  APIs, retraining, or model-artifact modifications.

### Verification

- `python manage.py test orchestrator --verbosity 2`: 6 tests passed.
- `python manage.py check`: passed; no issues reported.
- The Colab reference sample produced class `1` with positive probability
  `0.9938563704`, matching the previously verified result.

## 2026-11-21 — Empty orchestrator app

### Changes

- Created the `orchestrator` Django app inside `agentix_backend`.
- Registered `orchestrator` in `INSTALLED_APPS`.
- Left the app without models, migrations, APIs, agents, or other functionality.

### Verification

- `python manage.py check`: passed; no issues reported.
- `python manage.py makemigrations --check --dry-run orchestrator`: passed;
  no migrations or model changes were detected.

## 2026-10-19 — Initial accounts app

### Changes

- Inspected the existing Django project, settings, URL configuration,
  dependencies, virtual environment, repository status, and local PostgreSQL
  listener.
- Added the `accounts` app using Django's existing user model without custom
  user or business models.
- Added registration with Django password validation and hashing; token
  obtain, refresh, and blacklist endpoints; and an authenticated safe profile
  endpoint.
- Configured Simple JWT for 15-minute access tokens, 7-day refresh tokens,
  rotation, and blacklist-after-rotation.
- Moved Django secret and PostgreSQL connection credentials to environment
  variables.
- Added accounts API tests and project documentation, including the approved
  DBML schema.

### Verification

- `python manage.py test accounts --verbosity 1`: **12 tests passed** using
  the PostgreSQL test database. The test runner created and removed
  `test_Agentix`; it did not delete development data.
- The initial test run exposed two test expectation/setup mistakes (the
  duplicate-username fixture used another username, and Simple JWT logout
  responds with HTTP 200). Both tests were corrected, and the full suite
  passed on rerun.
- `python manage.py check`: passed with no issues.
- `python manage.py makemigrations --check --dry-run`: passed with no model
  changes detected.
- `python manage.py migrate --noinput`: applied the pending Simple JWT
  blacklist migrations to the configured database; no business tables were
  introduced.
- `python manage.py showmigrations auth token_blacklist`: all migrations
  applied after migration.
- Resolved all five accounts endpoint paths successfully.

### Known issues

- `DJANGO_SECRET_KEY` must be set in the runtime environment. PostgreSQL
  connection variables are also read from the runtime environment.

## 2026-10-19 — Root dotenv configuration

### Changes

- Added `python-dotenv` and load the repository-root `.env` before reading
  settings.
- Kept PostgreSQL as the database backend and made `DB_PASSWORD` explicitly
  required alongside `DJANGO_SECRET_KEY`. Database name, user, host, and port
  retain their defaults when unset.
- Added a placeholder-only `.env.example` and updated `.gitignore` so `.env`
  remains ignored while `.env.example` can be committed.
- Updated the README with Windows instructions for copying and configuring
  `.env`.

### Verification

- `python manage.py check`: passed with configuration loaded from root
  `.env`, after clearing process environment overrides.
- `python manage.py test accounts --verbosity 1`: all 12 tests passed
  against PostgreSQL using root `.env` configuration; the temporary test
  database was removed by Django.
- `git check-ignore .env`: confirmed the local environment file is ignored.
- `.env.example` is not ignored and contains placeholder values only.

## 2026-10-19 — Companies app

### Changes

- Added only `companies.Company` and `companies.CompanyUser`, mapped to the
  approved `companies` and `company_users` table names and using Django's
  configured user model.
- Added the authenticated company create/list/detail/patch/member APIs.
  Company creation atomically creates an owner membership; membership-scoped
  reads return 404 for inaccessible company IDs.
- Chose owner-only company updates as the least-privilege rule. Admin,
  manager, and member roles may read accessible company data but may not
  update company details.
- Added the initial companies migration and focused API/database tests.

### Verification

- `python manage.py check`: passed.
- `python manage.py makemigrations --check --dry-run`: passed with no changes
  remaining after migration generation.
- `python manage.py migrate --noinput`: applied
  `companies.0001_initial` to PostgreSQL `Agentix`.
- `python manage.py test companies accounts --verbosity 2`: all 23 tests
  passed against PostgreSQL's temporary `test_Agentix` test database.
- Tests cover owner creation and atomic rollback, authorized and unauthorized
  reads, owner/admin/manager/member update permissions, duplicate creator and
  membership prevention, unauthenticated requests, input validation, and
  route resolution.
- No other business app or table was added.

## 2026-10-19 — Workforce app

### Changes

- Added the five approved workforce models with explicit DBML table names,
  relationships, nullability, defaults, and uniqueness constraints.
- Added authenticated CRUD routes for departments, employees, nested
  employee AI profiles, company skills, and employee-skill assignments.
- Scoped workforce reads to the caller's company memberships. Owners,
  admins, and managers can write; members are read-only. Write permission is
  checked against the specific company for object changes.
- Validated relationship IDs against companies where the user has write
  permission and rejected employee-skill links crossing company boundaries.
- Preserved same-company employee-skill integrity when department, employee,
  or skill company relationships are changed.
- Added the initial workforce migration and endpoint, constraint, and
  cross-company authorization tests.

### Verification

- `python manage.py check`: passed with no issues.
- `python manage.py makemigrations --check --dry-run`: passed with no
  ungenerated model changes.
- `python manage.py migrate --noinput`: applied
  `workforce.0001_initial` and
  `workforce.0002_alter_department_created_at_and_more` to PostgreSQL
  `Agentix`; the latter preserves database-side `now()` defaults for
  workforce timestamps.
- An earlier `python manage.py test workforce companies accounts
  --verbosity 1` run passed all 40 tests against PostgreSQL's temporary
  `test_Agentix` database; Django removed the temporary test database.
- After adding another role-permission test, the subsequent 41-test run
  failed with five database connection errors when the PostgreSQL Windows
  service stopped.
- After PostgreSQL became available again, `python manage.py test workforce
  companies accounts --verbosity 2 --keepdb` passed all 41 tests against the
  existing PostgreSQL `test_Agentix` database. The database was preserved by
  `--keepdb`.
- `python manage.py check` and `python manage.py makemigrations --check
  --dry-run` both passed after the recovery.
- Resolved every workforce route and confirmed the active Django database
  configuration uses `django.db.backends.postgresql` with name `Agentix`.
- No documents, connections, AI agents, projects, recommendations, or other
  unapproved business models were added.

## 2026-10-19 — Documents app

### Changes

- Added only the approved `CompanyDocument` model, mapped to
  `company_documents` with the approved fields, relation, and timestamp
  defaults.
- Added authenticated list/create and detail/retrieve/update/delete routes
  under `/api/v1/documents/`.
- Scoped reads to company memberships and writes to owners, admins, and
  managers. Company IDs supplied on writes are restricted to companies where
  the requester has a writable membership; inaccessible document IDs return
  404.
- Implemented `file_path` as nullable metadata only; no file upload or
  storage behavior is claimed.
- Added documents API and permission tests and registered the app and routes.

### Verification

- `python manage.py check`: passed with no issues.
- `python manage.py makemigrations --check --dry-run`: passed with no
  ungenerated model changes.
- `python manage.py migrate --noinput`: applied
  `documents.0001_initial` to PostgreSQL `Agentix`.
- `python manage.py test documents companies accounts workforce --verbosity
  2 --keepdb`: all 51 tests passed against the existing PostgreSQL
  `test_Agentix` test database; it was preserved.
- Both document URL patterns resolved successfully in the automated tests.
- No integrations, agents, projects, recommendations, or other unapproved
  apps or business tables were added.

## 2026-10-19 — Integrations app

### Changes

- Added only the approved `Connection` model mapped to the `connections`
  table, including the company relation, provider metadata, `disconnected`
  status default, and nullable `connected_at`.
- Added authenticated connection list/create and detail/retrieve/update/delete
  routes under `/api/v1/integrations/`.
- Scoped reads to company members and writes to owners, admins, and managers.
  Company IDs supplied on create/update must belong to a company where the
  requester has a writable membership; inaccessible records return 404.
- Limited this app to connection metadata. It does not establish or verify
  external provider connections or store credentials, API keys, or tokens.
- Added the initial migration, API tests, and integrations module
  documentation.

### Verification

- `python manage.py check`: passed with no issues.
- `python manage.py makemigrations --check --dry-run`: passed with no
  ungenerated model changes.
- `python manage.py migrate --noinput`: applied
  `integrations.0001_initial` to PostgreSQL `Agentix`.
- `python manage.py test integrations companies accounts workforce documents
  --verbosity 2 --keepdb`: all 62 tests passed against the existing
  PostgreSQL `test_Agentix` test database; it was preserved.
- Both integration URL patterns resolved successfully.
- No agents, projects, recommendations, or other unapproved apps/tables were
  added.

## 2026-10-19 — Agents app

### Changes

- Added only the approved `AIAgent` model mapped to `ai_agents`, with the
  company relation, metadata fields, `active` status default, and
  current-timestamp defaults.
- Added authenticated agent list/create and detail/retrieve/update/delete
  routes under `/api/v1/agents/`.
- Scoped reads to company members and writes to owners, admins, and managers.
  Company IDs supplied on create/update must belong to a company where the
  requester has a writable membership; inaccessible records return 404.
- Limited the app to agent records and metadata. It does not execute
  autonomous tasks, call tools, run AI workflows, or handle credentials.
- Added the initial migration, API tests, and agents module documentation.

### Verification

- `python manage.py check`: passed with no issues.
- `python manage.py makemigrations --check --dry-run`: passed with no
  ungenerated model changes.
- `python manage.py migrate --noinput`: applied `agents.0001_initial` to
  PostgreSQL `Agentix`.
- `python manage.py test agents companies accounts workforce documents
  integrations --verbosity 2 --keepdb`: all 75 tests passed against the
  existing PostgreSQL `test_Agentix` test database; it was preserved.
- Both agent URL patterns resolved successfully.
- No projects, recommendations, or other unapproved apps/tables were added.

## 2026-10-19 — Projects app

### Changes

- Added only the approved `Project`, `ProjectRequirement`, and `ProjectMember`
  models mapped to their exact DBML table names and existing `Company`,
  `Employee`, and `AIAgent` model classes.
- Added authenticated project CRUD and nested project requirement and member
  CRUD routes under `/api/v1/projects/`.
- Scoped project and nested-resource queries to the user's company
  memberships. Owners, admins, and managers can write; members can read.
- Validated that a project member references exactly one employee or AI
  agent, that the candidate belongs to the project's company, and that
  company changes cannot invalidate existing project-member assignments.
- Added the initial migration and project API tests.

### Verification

- `python manage.py check`: passed with no issues.
- `python manage.py makemigrations --check --dry-run`: passed with no
  ungenerated model changes.
- `python manage.py migrate --noinput`: applied `projects.0001_initial` to
  PostgreSQL `Agentix`; the migration is recorded as applied.
- `python manage.py test projects agents workforce companies accounts
  documents integrations --verbosity 2 --keepdb`: all 91 tests passed
  against the existing PostgreSQL `test_Agentix` test database; it was
  preserved.
- Project, requirement, and member route patterns resolved in the tests.
- Confirmed the configured database remains PostgreSQL `Agentix`.

## 2026-10-19 — Recommendations app

### Changes

- Added only the approved `Recommendation` model and `recommendations` table,
  referencing the existing `Project`, `Employee`, and `AIAgent` models.
- Added database and serializer validation requiring exactly one employee
  or AI-agent target.
- Added authenticated list/create and detail/retrieve/update/delete routes,
  plus a project-scoped recommendation listing route.
- Scoped all record and project queries through company membership. Owners,
  admins, and managers can write; members can read. Candidate targets are
  checked against the project's company.
- The app stores recommendation records only; no recommendation-generation
  or AI-scoring algorithm was added.
- Added the initial migration, API tests, and module documentation.

### Verification

- `python manage.py check`: passed with no issues.
- `python manage.py makemigrations --check --dry-run`: passed with no
  ungenerated model changes.
- `python manage.py migrate --noinput`: applied
  `recommendations.0001_initial` to PostgreSQL `Agentix`.
- `python manage.py test recommendations projects agents workforce companies
  accounts documents integrations --verbosity 2 --keepdb`: all 108 tests
  passed against the existing PostgreSQL `test_Agentix` test database; it was
  preserved.
- Recommendation list, detail, and project-scoped list routes resolved in
  the tests.
- Confirmed the configured database is PostgreSQL `Agentix`.

## 2026-10-20 — Django Admin configuration

### Changes

- Registered the existing company, workforce, document, connection, AI agent,
  project, and recommendation models in their app admin modules. Accounts
  continues to use Django's standard registered User and Group administration;
  it defines no models.
- Added useful list columns, searches, filters, ordering, relationship
  selectors, read-only timestamps, and company/project/employee inlines.
- Added admin form validation for employee-skill company consistency and
  project-member/recommendation one-candidate and same-company rules. Existing
  database constraints and API behavior are unchanged.
- Confirmed the existing root URL configuration mounts Django Admin at
  `/admin/`.

### Verification

- `python manage.py check`: passed with no issues.
- Confirmed the Django Admin registry includes Django's built-in User and
  Group plus all 14 implemented business models.
- `python manage.py test accounts companies workforce documents integrations
  agents projects recommendations`: the initial run could not create its
  temporary test database because `test_Agentix` already existed and the
  non-interactive confirmation prompt could not be answered. No database was
  deleted.
- Reran the requested app suite with `--keepdb`: all 108 tests passed against
  the existing PostgreSQL `test_Agentix` test database, which was preserved.
- Five focused admin-form tests passed for employee-skill company matching,
  project-member/recommendation candidate and company validation, and
  department/employee/skill/project changes that could invalidate existing
  assignments.
- The final full app suite passed all 113 tests with `--keepdb`, preserving
  the existing PostgreSQL `test_Agentix` test database.
- `git diff --check`: passed.
- No migration was created; Django Admin configuration did not change models
  or the approved database schema.

## 2026-10-20 — Agentix Master Control Center (admin presentation)

### Changes

- Added presentation-only `admin_center` app with `AgentixAdminSite`,
  permission-aware dashboard metrics, branded templates, and CSS design
  tokens. No business models or migrations were added.
- Wired `AGENTIX_ADMIN_CUSTOMIZATION_ENABLED` in settings so disabling the
  flag (and restarting) restores stock Django Admin presentation while
  keeping all existing model registrations.
- Documented architecture, flag behavior, and rollback in
  `docs/ADMIN_CUSTOMIZATION.md`. Existing app-level `admin.py` files were
  left as the source of model administration.

### Verification

- `python manage.py check`: passed with no issues.
- `python manage.py makemigrations --check --dry-run`: passed; no model
  changes detected.
- `python manage.py test admin_center --keepdb`: all 9 tests passed against
  the existing PostgreSQL `test_Agentix` database.
- `python manage.py test admin_center recommendations projects agents
  workforce companies accounts documents integrations --keepdb`: all 122
  tests passed against the existing PostgreSQL `test_Agentix` database,
  which was preserved.
- Strengthened the feature-flag subprocess test to verify that disabled
  customization resolves Django's stock admin index template and preserves
  User, Group, and all 14 business-model registrations.
- Added enabled-mode coverage for the complete admin model registry.
- `git diff --check`: passed.
- Uncommitted prior README/status/log admin-registration notes were
  preserved and extended rather than reverted.

### Document RAG

Added company-scoped document chunk indexing with Gemini Embedding 2, pgvector cosine retrieval, and Groq answers with verified source quotes. The original metadata table is unchanged. See [RAG Agent](RAG_AGENT.md) for setup and verification.

All seven focused RAG tests passed, including pgvector ranking, tenant
isolation, deduplication and deletion. Live Gemini and Groq checks and
the manual Supervisor browser test passed with synthetic data. Docker
configuration checks and ARM64 parser wheel resolution passed.

### Gmail and Google OAuth

Added encrypted user/company Google grants, expiring OAuth attempts and
durable Gmail delivery receipts in separate integration tables. Gmail read,
local summary, draft and approved send tasks reuse the Supervisor. The
existing connection metadata schema remains intact. See
[Gmail Agent](GMAIL_AGENT.md) and [OAuth setup](GOOGLE_OAUTH_SETUP.md).

Verification covered 52 integration, real-dispatch and graph-foundation
tests in the initial PostgreSQL run. The seven focused Gmail tests passed
after the final changes. The browser approval review and rejection passed
with a mocked planner and disabled delivery. Live Google verification
requires an authorized test account and configured OAuth credentials.

### Manual Workspace authentication and company management

Updated the React authentication screens and session client for verified
profile loading, shared JWT rotation and sign-out cleanup. Added company
selection, first-company creation, member roles and confirmed-owner editing.
The backend API contract is unchanged. Verified both modules through a real
browser against disposable Django, four frontend session tests and 23
Django account and company regression tests. See
[Authentication](frontend_implementation/01_AUTHENTICATION.md) and
[Company Management](frontend_implementation/02_COMPANY_MANAGEMENT.md).

### Manual Workspace departments and document indexing

Added company-scoped department management and document indexing screens.
Documents can request persisted index status without changing the default
metadata contract. Verified department CRUD, browser permissions, and
synthetic PDF, DOCX and TXT indexing with disposable PostgreSQL/pgvector.
All 37 focused Django tests and four frontend session tests passed.

### 2026-11-29 — Integrations frontend marketplace

Replaced the generic Integrations metadata form with a responsive
provider marketplace at `/integrations`. Added provider catalog and
health React Query hooks, reusable provider logos/cards, search, category
and status tabs, active-company refresh, theme support, loading states,
reconnection controls, and confirmed disconnection.

Gmail uses the real authorize/reconnect, health, callback, and disconnect
contracts. OAuth browser callbacks now return to the configured frontend
Integrations route with success or error query parameters, while JSON
callback behavior remains available to non-browser callers.

Added the integration presentation tests and frontend implementation
documentation. The frontend suite passed 7 tests, the production build
passed, and lint reported only existing unrelated warnings. The Django
OAuth callback suite passed 14 focused tests and Django migration/system
checks passed. Visual browser validation loaded all nine provider cards
and correctly showed Gmail as available and the remaining providers as
Coming Soon.

### 2026-11-29 — Integrations Phase 01 backend audit

Completed a read-only audit of the Google OAuth, Gmail, legacy connection
metadata, database, API, and configuration implementation. The 18 focused
mocked OAuth and integration tests passed against the existing
`test_Agentix` PostgreSQL database with `--keepdb`; Django checks and
migration-drift checks passed. PostgreSQL development database connectivity
was confirmed. No live Google or Gmail action was performed and no migration
was applied or source code changed.

The local Google OAuth variables are absent, and
`integrations.0002_gmaildelivery_googleoauthattempt_googlegrant` is pending
on the development database. The detailed findings are recorded in
[Integrations Phase 01 audit](integrations_implementation/01_BACKEND_AUDIT_AND_CONFIGURATION.md).

### 2026-11-29 — Integrations Phase 02 backend implementation

Applied the existing `integrations.0002_gmaildelivery_googleoauthattempt_googlegrant`
migration to the local PostgreSQL `Agentix` database. The migration added no
duplicate models and all four integration tables are present. Django migration
drift and system checks pass.

Added a JWT-authenticated provider catalog at
`/api/v1/integrations/providers/` for Gmail, Google Calendar, Google Drive,
Google Docs, Google Sheets, Trello, GitHub, Notion, and Discord. Gmail is the
only implemented provider; the remaining providers are marked Coming Soon.

Added a Gmail reconnect route, provider health diagnostics, actual grant
authorization status, granted capabilities, account email, and legacy
`connections` reconciliation. Verified `GoogleGrant` rows remain authoritative;
legacy metadata cannot manually claim Gmail is connected without an OAuth
grant.

Disconnection deletes the local grant and synchronizes legacy metadata.
Automatic token refresh remains internal. The 24 focused integration and OAuth
tests passed with mocked providers against the preserved `test_Agentix`
PostgreSQL database.

No live Google action was performed and no provider credentials were invented.
The local OAuth variables remain intentionally unconfigured. See
[Phase 02 implementation](integrations_implementation/02_BACKEND_IMPLEMENTATION.md).

## 2026-12-01 — Workspace execution and streaming

Added a separate Supervisor worker, durable run and event records, reconnect
replay, and final transcript persistence. The WebSocket Redis read timeout now
exceeds the channel layer blocking poll. The synthetic live smoke test verified
Groq planning and WebSocket delivery through final response persistence. The
planner did not dispatch a specialist, leaving live task execution and response
deltas unverified. See the [workspace streaming guide](ai_workspace_implementation/09_LIVE_AGENT_EXECUTION_AND_STREAMING.md).

All 23 focused tests passed with disposable PostgreSQL and Redis. Django and Git whitespace checks passed.

## 2026-12-01 — Workspace approvals and cancellation

Workspace runs persist and replay project approval requests. Authorized decisions
resume the same PostgreSQL checkpoint. Rejection blocks the proposed write, while
cancellation stops future dispatch and preserves the event journal and transcript.
The existing project operation receipt protects against repeated writes.
All 27 focused tests passed with disposable PostgreSQL and local Redis.
See the [workspace streaming guide](ai_workspace_implementation/09_LIVE_AGENT_EXECUTION_AND_STREAMING.md).

## 2026-12-01 — Live Workspace frontend

Connected chat, activity, approval and cancellation controls, and office
state to the existing execution APIs. Replay restores workflow state and
approvals when the browser reconnects. Demo execution uses a separate local
transcript. All 27 frontend tests and the production build passed. A synthetic
browser run verified the Groq reply and replay after refresh. Groq requested
clarification, leaving live specialist dispatch and response deltas unverified.
See the [frontend live integration guide](ai_workspace_implementation/10_FRONTEND_LIVE_INTEGRATION.md).

## 2026-12-01 — Workspace integration verification

Bound explicit project IDs in authenticated company scope before planning.
Added replay completion acknowledgements, redacted public response deltas,
and synchronized agent activity and approval controls with durable events.
The live browser lookup completed in 4.864 seconds using 3,209 Groq tokens.
The browser restored an approval after refresh and created one disposable
project through the real adapter using a mocked draft. Queued cancellation
passed. All 73 focused backend tests and 31 frontend tests passed.

## Workspace final responses

Workspace summaries now stream checked specialist findings and safe failure reasons
as readable text. The final transcript matches the streamed text. Detailed
results stay in Agent Activity, and summary generation uses no additional model
request. Nine focused PostgreSQL run and approval tests passed.

## Six-specialist Workspace verification

Verified real specialist dispatch with mocked external providers, disposable
PostgreSQL, and real XGBoost ranking. Added Research tool and cited-source
activity details, admitted only read capabilities for configured Workspace
Gmail connections, and tested all six office states. The specialist, shared
Workspace, and frontend suites passed. No new provider requests were made.
Recorded permanent testing and provider-budget rules in the root `AGENTS.md`.

## Agentix V1 deployment rehearsal

Prepared separate Docker images for React/Nginx and Django ASGI, with a
one-shot migration service, Redis, and a draining Supervisor worker. Added
private shared media storage and a cross-site OAuth handoff for the production
domains. The disposable Compose upgrade, worker, persisted WebSocket history,
checkpoint recovery, and PostgreSQL dump/restore passed. Verified the ARM64
frontend under emulation and resolved the ARM64 backend wheels. See the
[V1 deployment guide](deployment/V1_DEPLOYMENT_GUIDE.md) for verification limits
and Dokploy instructions.

## Frontend Docker endpoint defaults

The ARM64 frontend image built without build arguments. The generated bundle
contained both production endpoints. Dokploy can override them with non-empty
build arguments. Local Vite settings are unchanged.

## 2026-12-01 — Supervisor Database capability expansion · Phase 01

Expanded the Supervisor's company-scoped Database capabilities with 31
adapters: project list/update/delete; employee CRUD; employee AI-profile CRUD;
employee-skill assignment list/assign/update/remove; department CRUD; skill
CRUD; and company AI-agent CRUD. The total registered capability count is 44.
Inputs and outputs use strict bounded contracts. Reads require no approval;
mutations require the relevant writer role and human approval. Destructive
reviews include related records and are revalidated at dispatch. Transactional
receipts provide idempotent retries and reject changed retry payloads.

The existing project-retrieval and project-creation contracts were preserved.
The only migration adds an internal mutation receipt and makes the internal
project-creation receipt survive project deletion; no approved business table
or field changed. The migration ran only against the disposable SQLite test
database and was not applied to the development database.

The focused capability module passed 11 tests. The combined capability,
real-dispatch, Supervisor-planner, and persistent-Supervisor suite passed 62
tests with one environment-dependent skip. Django system and migration drift
checks passed. The test run used in-memory SQLite because local PostgreSQL
was unavailable; PostgreSQL-checkpoint tests could not initialize with that
backend. A single live synthetic Supervisor read passed using Groq model
`openai/gpt-oss-120b`: 2,054 input tokens, 305 output tokens, 2,359 total,
2.894 seconds elapsed. No 429 occurred. No push or deployment was performed.

### PostgreSQL verification follow-up — 2026-12-01

The committed registry contains 13 capabilities before this expansion: two
existing Database capabilities and 11 other capabilities. The 31 new
Database registrations therefore produce 44 total. The earlier figure of 10
does not match the committed registry; if intended as the same total, it was
an undercount.

The requested local PostgreSQL verification could not proceed. `Agentix` is
configured on `localhost:5432`, but `postgresql-x64-18` was stopped and the
port was unreachable. Starting the service was denied because this session
cannot open it. No migration was applied in this session; the database's
migration state could not be queried, and no PostgreSQL-specific tests were
run. The SQLite results above remain the latest successful test results.

### PostgreSQL verification resumed — 2026-12-01

After the owner started PostgreSQL, verified access to local development
database `Agentix` on `localhost:5432`. Applied orchestrator migrations 0004
and 0005 as dependencies, then applied
`0006_alter_projectcreationreceipt_project_and_more`. Confirmed all three
migrations are recorded and the WorkspaceRun, WorkspaceRunEvent, and
DatabaseMutationReceipt tables exist. Django checks and
`makemigrations --check --dry-run` passed; `docs/DATABASE_SCHEMA.md` remains
unchanged.

Ran 16 focused tests on a uniquely named disposable PostgreSQL test database:
all passed, covering Database mutations, company/role isolation, approval,
rejection, stale destructive review, idempotent retry, and PostgreSQL
checkpoint resume. Django destroyed the disposable test database after the
run. Workspace event notification warnings occurred because notification
delivery was unavailable; durable event replay remained available.

The first wider 80-test run had eight errors and one failure because the new
capability tests used `TestCase` while dispatch closes old PostgreSQL
connections. Changed the fixture base to `TransactionTestCase`; the focused
16-test PostgreSQL rerun passed. The wider capability, approval, dispatch,
planner, and checkpoint rerun later passed 68 tests with one
environment-dependent skip. No live LLM request, push, or deployment was
made.

## 2026-12-02 — Employee Matching capability expansion · Phase 02

Added five Supervisor Matching capabilities: persist employee recommendations
from a genuine `matching.rank` result after human approval; retrieve saved
recommendations; update status; assign an approved recommendation for an
employee or active AI agent; and remove a project member after approval.
Saving requires a direct `matching.rank.structured_output` dependency, so
planner-supplied scores or candidate lists cannot be persisted. The existing
eligibility, feature extraction, preprocessing, XGBoost artifact, and ranking
algorithm are unchanged.

Matching mutations enforce active company membership, owner/admin/manager
permissions, exact approval identity, review freshness, transactions, and
durable idempotency receipts in the existing internal receipt table. Employee
assignments recheck current eligibility; AI-agent assignments require active
same-company metadata and an approved recommendation. Project-row locks plus
candidate checks prevent duplicate assignments in both Supervisor handlers
and project-member API create/update operations. No business migration was
required.

Verification on PostgreSQL `test_Agentix`: the wider Phase 01 regression set
passed 68 tests with one environment-dependent skip. The Phase 02 focused
combined matching, database capability, approval, dispatch, planner, project
creation, and projects suite passed 110 tests. Its mocked Supervisor workflow
used the existing XGBoost artifacts and verified that no recommendation rows
were written before approval, that saved decimal scores/ranks came from the
matcher, and that retries, status changes, retrieval, employee/AI-agent
assignment, removal, company isolation, and duplicate prevention behaved as
expected. Workspace event notification warnings occurred, but events remained
replayable. No live LLM/provider requests, push, or deployment occurred.

## 2026-12-05 — Local Workspace Redis and response recovery

The local Workspace WebSocket failures were caused by Ubuntu WSL stopping after
the one-shot Redis health check. Redis then became unreachable from the Windows
Django ASGI process at `127.0.0.1:6379`. The local launcher now starts a
minimized keepalive process after checking Redis, keeping WSL and its Redis
service available while the local stack runs.

The reported request was not queued: PostgreSQL showed it had been claimed by
the worker and ended with `planning_error` / `ungrounded_decision` after the
planner response. The run did not dispatch specialist tasks. Its terminal
failure event and safe assistant message were persisted, but the unavailable
WebSocket prevented the browser from receiving them live. The request's
recorded usage was 8,907 input and 286 output tokens. No request was retried.

Verification: 18 focused Django workspace-run and WebSocket tests passed with
the real local Redis channel layer, including replay of a persisted terminal
response after a missed notification. Seven focused frontend socket/replay
tests passed. The local launcher recognized the existing services without
starting duplicates, and Redis remained reachable from Windows. Mocked tests
made no provider requests; no production database rows were changed.

## 2026-12-06 — Supervisor contextual memory

The Workspace worker now searches up to 16 prior completed turns in the
same conversation. It keeps up to five general exchanges, prioritizing the
immediate exchange and older messages that share terms with the request.
For contextual analysis it selects up to four distinct, verified read
results from the existing execution journal. The history and evidence
projections have separate 5,500-byte and 7,600-byte limits. Evidence is
dated, field-filtered, and checked against current workspace membership
and capability grants. Mailbox data, contact details and document excerpts
are excluded. Fresh reads and mutations still go through the authorized
Supervisor. Checkpoints, approvals, model configuration and schema are
unchanged.

Live smoke testing used a disposable PostgreSQL database with synthetic
department records. The initial specialist lookup returned both departments
in 0.49 s with zero LLM calls. OpenRouter DeepSeek then made five HTTP
requests with 4,196 input and 582 output tokens, including 377 reasoning
tokens. A transport guard blocked further requests. Reported usage cost
was US$0.000433875.

| Contextual scenario | Live result | Tokens | Wall time |
| --- | --- | ---: | ---: |
| Explain a previously retrieved lab | Passed | 775 | 3.37 s |
| Compare two verified departments | Passed | 880 | 3.08 s |
| Explain a result in Roman Urdu | Passed | 956 | 2.02 s |
| Identify a missing budget field | Passed | 1,026 | 2.23 s |
| Summarize results after reopening | Failed before the final fix | 1,141 | 4.22 s |

The four successful responses emitted replayable deltas, persisted their
assistant message, and dispatched no new specialists. The reopened-chat
request missed the stored evidence because the query used a plural and
introduced the reference with “using the previous results.” DeepSeek handed
off to the workspace planner, whose outbound request was blocked by the
live test cap. The fix recognizes historical references and matches simple
plurals. The exact scenario and two variations were added to the mocked
worker regression suite. There was no live retest after the cap was reached.

Final verification: all 35 focused PostgreSQL tests passed, including the
reopened-chat regression. Django checks and Git whitespace checks passed.
The local backend and worker were restarted with the final fix, and the
Django login route returned HTTP 200.

## 2026-12-06 — New Chat welcome and prompt cards

Replaced the welcome sparkle with a CSS recreation of the exhibition
poster’s Agentix wordmark. Six prompt cards cover employee matching,
projects, web research, indexed company documents, Gmail and general
assistance. Each updates the existing composer draft and leaves submission
to the user. The cards adapt to the available chat width in both workspace
modes and respect light, dark and reduced-motion preferences.

Seven focused frontend tests passed. A local Chrome fixture rendered the
production welcome component and existing composer in wide light and
compact dark layouts. All six cards supplied distinct drafts. Keyboard
activation and editing worked, and the submission counter stayed at zero.
The production build passed with existing CSS and bundle-size warnings.
Focused lint reported the existing Workspace ref warning. No provider
calls were made.

## 2026-12-07 — Live document RAG verification

- A synthetic upload produced a searchable pgvector index in disposable
  PostgreSQL. Earlier checks confirmed cross-company access was denied
  and deletion removed the document and all indexed chunks.
- Both live Supervisor runs used the real planner. The supported question
  returned the correct facts with a verified quote in 15.16 s. The missing
  answer returned no supporting evidence and no citation in 12.49 s.
- Both runs delivered the result and final response through the authenticated
  ASGI WebSocket using Redis and persisted the transcript. All 23 focused
  frontend tests passed. Browser rendering was not retested.
- The run used five generation requests and 10,633 tokens, including a
  successful independent Groq connectivity probe. Gemini handled three
  separate embedding requests.
- Earlier provider failures ended before an HTTP response. The original
  transport details and the complete breakdown of the earlier 76.56 s
  run were unavailable. The failures did not recur. No application
  changes were needed, and the disposable database was removed.

## 2026-12-07 — Company document upload size

Raised the per-file PDF, DOCX, and TXT upload limit from 5 MiB to 8 MiB
in the Documents UI and indexing API. Existing extraction and indexing
limits are unchanged. The multipart API regression covers a file at the
new limit and rejection of a file one byte over it.
All 17 document tests passed on disposable PostgreSQL with mocked
embeddings. Focused frontend lint and the production build passed.

## 2026-12-08 — Live 8 MiB document smoke test

The authenticated multipart endpoint accepted an exact 8 MiB synthetic TXT
file in 1.33 s and reported one indexed chunk. The file contained a short
memo padded with whitespace to exercise the file-size boundary. In
18.24 s the live Supervisor returned the correct inspection interval and
gasket material with an exact quote. The reply persisted. The successful
run used two OpenRouter requests (5,181 tokens) and two Gemini embedding
requests, one for the document and one for the query.

An earlier DNS failure exposed an uncaught exception from Gemini's default
HTTP transport. RAG now supplies the HTTP client whose transport errors
it already handles. A regression verifies the bounded retry and sanitized
error. All 18 document tests passed on disposable PostgreSQL. The
disposable test databases were removed.

## 2026-12-08 — OpenRouter document embeddings and chat timer

OpenRouter now defaults to OpenAI Text Embedding 3 Small at 768 dimensions.
The live probes found that it returned 768 dimensions in 1.02 s, compared
with 4.75 s for Qwen3 Embedding 8B and 1.78 s for BGE-M3 at 1,024 native
dimensions. OpenRouter routing is pinned to the selected upstream. Gemini
remains an explicit alternative with its original index identity and
transport error handling.

The `reindex_documents` command previews or atomically rebuilds one
company's stale indexes from retained text. Incompatible spaces are
excluded from search. No database migration is required.

Two live uploads stored two 768-dimensional vectors in disposable
PostgreSQL. The relevant document ranked first, and the real Supervisor
returned the expected facts with an exact citation and persisted the
response in 12.83 s. The total budget used seven embedding requests
(120 reported input tokens) and two generation requests (5,243 tokens).
One early upload attempt exposed OpenAI's bare model name in an otherwise
valid response. The pinned OpenAI route now accepts that expected alias.

The chat timer uses the browser's monotonic clock after initialization.
It advances when the server timestamp is ahead of the browser clock or
missing, and retains elapsed time for a replayed past start. The original
production clock offset was not independently verified.
All 20 document tests and 12 focused frontend tests passed. Compose
validation, focused frontend lint, and the production build also passed.

Release review verified identical embedding settings across the Compose
web, worker, and migration services. Oversized embedding space identifiers
now fail validation before indexing. All 21 document tests passed on
disposable PostgreSQL with mocked providers. No additional live requests
were made during release review.
