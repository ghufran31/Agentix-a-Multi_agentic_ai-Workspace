import assert from "node:assert/strict"
import test from "node:test"
import { acknowledgeRunControl, canControlRun, workspaceReady } from "./liveControls.js"

const pending = { id: "run", status: "waiting", approval: { id: "approval", status: "pending" } }

test("active controls stay unavailable during replay and cannot inherit another chat's connection", () => {
  assert.equal(workspaceReady(false, "chat", { conversationId: "chat", status: "restoring" }), false)
  assert.equal(workspaceReady(false, "chat", { conversationId: "elsewhere", status: "connected" }), false)
  assert.equal(workspaceReady(false, "chat", { conversationId: "chat", status: "connected" }), true)
  assert.equal(workspaceReady(false, null, { status: "connecting" }), true)
})

test("approval and rejection lock the decision as soon as REST accepts it", () => {
  for (const action of ["approve", "reject"]) {
    assert.equal(canControlRun(pending, action, "stale-id"), false)
    assert.equal(canControlRun(pending, action, "approval"), true)
    const next = acknowledgeRunControl(pending, {
      action, approvalId: "approval", response: { run_id: "run", status: "queued" },
    })
    assert.equal(next.approval.status, "submitted")
    assert.equal(canControlRun(next, action, "approval"), false)
    assert.equal(canControlRun(next, "cancel"), true)
  }
})

test("REST acknowledgments preserve a newer approval or a journaled terminal result", () => {
  const complete = { ...pending, status: "completed", response: "Saved confirmation" }
  for (const run of [complete, { ...pending, approval: { id: "new", status: "pending" } }]) {
    assert.equal(acknowledgeRunControl(run, {
      action: "approve", approvalId: "approval", response: { run_id: "run", status: "queued" },
    }), run)
  }
  const cancelling = acknowledgeRunControl(pending, {
    action: "cancel", response: { run_id: "run", status: "cancelled", cancel_requested: true },
  })
  assert.equal(cancelling.status, "cancelling")
  assert.equal(canControlRun(cancelling, "cancel"), false)
  assert.equal(canControlRun(cancelling, "approve", "approval"), false)
})

test("retry only queues terminal runs with a server-authorized failed step", () => {
  const run = { id: "run", status: "completed", retryTaskIds: ["research"] }
  assert.equal(canControlRun(run, "retry"), true)
  assert.equal(canControlRun({ ...run, retryTaskIds: [] }, "retry"), false)
  assert.equal(acknowledgeRunControl(run, { action: "retry", response: { run_id: "run", status: "queued" } }).status, "queued")
})
