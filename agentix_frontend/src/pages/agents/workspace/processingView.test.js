import assert from "node:assert/strict"
import test from "node:test"
import { initialRun } from "./execution.js"
import { applyLiveEvent } from "./liveExecution.js"
import { elapsedSeconds, extendedProcessingNote, processingClock, processingView } from "./processingView.js"

const start = "2026-12-05T15:00:00.000Z"

test("the live timer advances even with missing or future server timestamps", () => {
  const now = Date.parse(start)
  assert.equal(processingClock(start, now - 120000, 100)(3200), 3)
  assert.equal(processingClock(undefined, now, 100)(2600), 2)
  assert.equal(processingClock(start, now + 12000, 100)(1150), 13)
})
const event = (event_type, data) => ({ event_type, data, run_id: "fixture", timestamp: start })
const queued = applyLiveEvent(initialRun, event("run.queued"))
const running = applyLiveEvent(queued, event("run.started"))
const planned = applyLiveEvent(running, event("plan_summary", {
  tasks: [{ task_id: "read", capability: "database.get_project" }],
}))

test("general chat tracks the response without a planner or specialist step", () => {
  const general = applyLiveEvent(running, event("conversation.general"))
  const view = processingView(general)
  assert.equal(view.state, "response")
  assert.deepEqual(view.steps.map(({ label }) => label), ["Received", "Response"])
  assert.deepEqual(view.activeAgents, [])
})

test("elapsed time follows replayed event timestamps and long planning stays honest", () => {
  assert.equal(running.startedAt, start)
  assert.equal(elapsedSeconds(running.startedAt, Date.parse(start) + 40800), 40)
  assert.equal(elapsedSeconds(undefined, Date.parse(start)), null)
  assert.equal(elapsedSeconds(start, Date.parse(start) - 5000), 0)
  const view = processingView(running)
  assert.deepEqual(view.steps.map(step => step.state), ["done", "current", "pending", "pending"])
  assert.deepEqual(view.activeAgents, [])
  assert.equal(extendedProcessingNote(view, 24), "")
  assert.match(extendedProcessingNote(view, 40), /longer to plan/)
})

test("only observed task starts show active specialists; settled results prepare the response", () => {
  assert.deepEqual(processingView(planned).activeAgents, [])
  const executing = applyLiveEvent(planned, event("agent_started", { task_id: "read" }))
  assert.deepEqual(processingView(executing).activeAgents, ["Database Agent"])
  const finished = applyLiveEvent(executing, event("agent_completed", { task_id: "read" }))
  assert.equal(processingView(finished).state, "response")
  assert.deepEqual(processingView(finished).activeAgents, [])
  const streaming = applyLiveEvent(finished, event("response.delta", { text: "Verified result" }))
  assert.equal(processingView(streaming).title, "Writing the response")
})

test("approval and connection loss pause visuals, and retry reuses its new start time", () => {
  const approval = applyLiveEvent(planned, event("approval_requested", { task_id: "read", approval_id: "review" }))
  assert.equal(processingView(approval).state, "approval")
  assert.equal(processingView(approval).animated, false)
  assert.equal(processingView(running, { connected: false }).animated, false)
  assert.equal(processingView(running, { connected: false, demo: true }).state, "planning")
  const retry = applyLiveEvent(planned, { ...event("run.retry_queued", { task_ids: ["read"] }), timestamp: "2026-12-05T15:01:00.000Z" })
  assert.equal(processingView(retry).title, "Retry queued")
  assert.equal(elapsedSeconds(retry.startedAt, Date.parse(start) + 61000), 1)
  assert.equal(processingView(applyLiveEvent(retry, event("run.started"))).state, "recovery")
  const failed = applyLiveEvent(running, event("run.failed"))
  assert.equal(processingView(failed).animated, false)
  assert.equal(processingView(failed).state, "failed")
})
