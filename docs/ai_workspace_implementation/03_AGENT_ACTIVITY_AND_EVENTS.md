# Agent activity and approvals

`AgentActivity` in `agentix_frontend/src/components/activity/AgentActivity.jsx`
renders the current execution snapshot used by the workspace chat and 3D office.
It receives state and callbacks from the workspace. Its buttons do not call
Django, an AI provider, or an external service.

| Input | Role |
| --- | --- |
| `agents` | Array of agent records with `id`, `name`, and `role`. |
| `run.tasks` | Ordered task records with `id`, `agentId`, `title`, and `status`. |
| `task.parallelGroup` | Explicit branch ID shared by concurrent tasks. |
| `task.dependencies` | Prerequisite task IDs displayed while the task waits. |
| `task.startedAt`, `task.completedAt` | ISO timestamps used for the local-time display and elapsed duration. |
| `task.activity`, `task.result`, `task.tools`, `task.error`, `task.retry` | Optional display values from the event adapter. |
| `run.approval` | `null` or a simulated action with `id`, `taskId`, `title`, `details`, and `status`. |
| `selectedAgent`, `onSelectAgent(id)` | Shared selection between the activity list and the office. |
| `onApproval(id, decision)` | Submits `approved` or `rejected` to the mock adapter. |

Task statuses include idle, queued, running, waiting for dependency, waiting
for approval, completed, failed, and cancelled. Progress counts completed
tasks out of the displayed plan. Native disclosure controls open demo
responses and tool summaries. Returned details are displayed as text.

Parallel tasks share a marked branch only when the adapter supplies a group
ID. The timeline retains the supplied order within each group. Approval
cards display the proposed action and supplied details before enabling either
decision, and remain visible with their final decision when retained in state.

## Event adapter

`startMockRun(prompt, onEvent)` in
`agentix_frontend/src/pages/agents/workspace/mockAdapter.js` supplies events
to `applyEvent(run, event)` in `execution.js`. Every event carries a
`type` and an ISO `at` timestamp.

| Events | Additional fields |
| --- | --- |
| `run_started`, `run_completed`, `run_cancelled` | None |
| `plan_created` | `tasks` |
| `task_queued`, `agent_started`, `agent_completed` | `taskId` |
| `agent_activity` | `taskId`, `activity` |
| `agent_response_delta` | `delta` |
| `agent_result` | `taskId`, `result`, optional `tools` |
| `agent_failed` | `taskId`, `error` |
| `approval_requested` | `approval` |
| `approval_resolved` | `approvalId`, `decision` |

The mock controller exposes `stop()` and `resolve(id, decision)`. A future
transport can map its user-facing messages and event fields to this boundary.
Any real approvals would require server-side authorization and idempotency.

## Verification

Run `npm test` from `agentix_frontend` to verify branch grouping and duration
formatting. See [frontend verification](04_FRONTEND_VERIFICATION.md) for the
integrated browser and build results.
