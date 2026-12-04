import assert from "node:assert/strict"
import test from "node:test"
import { initialRun } from "./execution.js"
import { applyLiveEvent } from "./liveExecution.js"
import { responseActions } from "./suggestedActions.js"

const suggestions = [
  { kind: "prompt", label: "Save recommendations", prompt: "Save recommendations.", approval_required: true },
  { kind: "inspect", label: "Review execution details" },
]
const controls = { demo: false, latest: true, ready: true, busy: false }

test("terminal event replay gives the latest reply its deterministic actions", () => {
  const queued = applyLiveEvent(initialRun, { event_type: "run.queued", run_id: "run-1" })
  const complete = applyLiveEvent(queued, {
    event_type: "run.completed", run_id: "run-1",
    data: { message_id: "reply", suggested_actions: suggestions },
  })
  assert.deepEqual(responseActions(complete, "reply", controls), { suggestions, canRetry: false })
  assert.deepEqual(responseActions(complete, "previous", controls).suggestions, [])
  assert.deepEqual(responseActions(complete, "reply", { ...controls, latest: false }).suggestions, [])
})

test("only local inspection remains available offline and active runs expose no retry", () => {
  const disconnected = responseActions({ status: "completed", messageId: "reply", suggestedActions: suggestions },
    "reply", { ...controls, ready: false })
  assert.deepEqual(disconnected.suggestions, [suggestions[1]])
  for (const status of ["queued", "running", "waiting", "cancelled"]) {
    assert.equal(responseActions({ status, messageId: "reply", retryTaskIds: ["web"] }, "reply", controls).canRetry, false)
  }
  assert.equal(responseActions({ status: "failed", messageId: "reply", retryTaskIds: ["web"] }, "reply", controls).canRetry, true)
})
