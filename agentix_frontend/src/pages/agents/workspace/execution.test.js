import assert from "node:assert/strict"
import test from "node:test"
import { applyEvent, demoPrompt, initialRun } from "./execution.js"
import { startMockRun } from "./mockAdapter.js"

function runDemo(prompt) {
  let run = initialRun
  let resolve
  const done = new Promise((callback) => { resolve = callback })
  const events = []
  const controller = startMockRun(prompt, (event) => {
    events.push(event)
    run = applyEvent(run, event)
    if (["approval_requested", "run_completed", "run_cancelled"].includes(event.type)) resolve()
  }, 1)
  return { get run() { return run }, done, events, controller }
}

test("demonstration overlaps discovery and respects project and matching dependencies", async () => {
  const demo = runDemo(demoPrompt)
  await demo.done
  const position = (type, taskId) => demo.events.findIndex((event) => event.type === type && event.taskId === taskId)
  assert.ok(position("agent_started", "database") < position("agent_completed", "research"))
  assert.ok(position("agent_started", "project") > position("agent_completed", "research"))
  assert.ok(position("agent_started", "matching") > position("agent_completed", "project"))
  assert.ok(position("agent_started", "matching") > position("agent_completed", "database"))
  assert.equal(demo.run.status, "completed")
  assert.ok(demo.run.tasks.every(({ status, result }) => status === "completed" && result))
  assert.match(demo.run.response, /Demonstration result/)
})

for (const decision of ["approved", "rejected"]) {
  test(`approval preview records ${decision} without changing records`, async () => {
    const demo = runDemo("Save the project after approval")
    await demo.done
    assert.equal(demo.run.tasks[0].status, "waiting_approval")
    demo.controller.resolve("wrong-id", decision)
    assert.equal(demo.run.approval.status, "pending")
    demo.controller.resolve("demo-approval", decision)
    assert.equal(demo.run.approval.status, decision)
    assert.equal(demo.run.tasks[0].status, decision === "approved" ? "completed" : "cancelled")
    assert.match(demo.run.response, /Nothing was saved/)
  })
}

test("stop cancels pending tasks and preserves a terminal state", async () => {
  const demo = runDemo(demoPrompt)
  demo.controller.stop()
  await demo.done
  demo.controller.stop()
  assert.equal(demo.run.status, "cancelled")
  assert.ok(demo.run.tasks.every(({ status }) => status === "cancelled"))
  assert.equal(demo.events.filter(({ type }) => type === "run_cancelled").length, 1)
})

test("records a simulated timeout as a failed task and run", async () => {
  const demo = runDemo("Simulate a research failure")
  await demo.done
  assert.equal(demo.run.status, "failed")
  assert.equal(demo.run.tasks[0].status, "failed")
  assert.match(demo.run.tasks[0].error, /Simulated specialist timeout/)
})

test("rejects malformed events and future agent plans", () => {
  const at = new Date().toISOString()
  assert.throws(() => applyEvent(initialRun, { type: "agent_started", at }), TypeError)
  assert.throws(() => applyEvent({ ...initialRun, status: "running" }, {
    type: "plan_created", at, tasks: [{ id: "future", agentId: "calendar", title: "Reserved", dependencies: [] }],
  }), TypeError)
})
