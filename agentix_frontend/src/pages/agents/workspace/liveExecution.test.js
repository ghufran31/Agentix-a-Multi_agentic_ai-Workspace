import assert from "node:assert/strict"
import test from "node:test"
import { initialRun } from "./execution.js"
import { applyLiveEvent, isLiveActive } from "./liveExecution.js"
import { connectWorkspaceSocket, workspaceSocketUrl } from "./liveSocket.js"
import { officeAgentStatus } from "../../../components/office/officeState.js"

const event = (event_type, data = {}, run_id = "run") => ({
  event_type, data, run_id, timestamp: "2026-12-01T01:00:00Z", conversation_id: "chat",
})

test("configured production WebSocket URLs stay secure and local URLs stay local", () => {
  assert.equal(workspaceSocketUrl("wss://api.example.test/ws/chat/", "https://app.example.test"),
    "wss://api.example.test/ws/chat/")
  assert.equal(workspaceSocketUrl("", "http://localhost:5173"), "ws://localhost:5173/ws/chat/")
})

test("replay reconstructs parallel work, results, approvals and the persisted response", () => {
  const history = [
    event("run.queued"), event("run.started"), event("plan_summary", { tasks: [
      { task_id: "plan", capability: "project.plan", depends_on: [] },
      { task_id: "lookup", capability: "database.get_project", depends_on: [] },
      { task_id: "save", capability: "database.create_project", depends_on: ["plan"] },
    ] }),
    event("agent_started", { task_id: "plan" }),
    event("agent_started", { task_id: "lookup" }),
    event("tool_activity", { task_id: "lookup", capability: "database.get_project" }),
  ]
  let run = history.reduce(applyLiveEvent, initialRun)
  assert.deepEqual(run.tasks.map(({ status }) => status), ["running", "running", "waiting_dependency"])
  assert.equal(officeAgentStatus(run, "project"), "running")
  assert.equal(officeAgentStatus(run, "database"), "running")
  run = [
    event("agent_completed", { task_id: "lookup" }),
    event("agent_result", { task_id: "lookup", result: { project_id: 42 }, tools: ["get_project"] }),
    event("agent_completed", { task_id: "plan" }),
    event("approval_requested", { task_id: "save", approval_id: "review", summary: "Review",
      capability: "database.create_project", review: { project_name: "Synthetic" } }),
  ].reduce(applyLiveEvent, run)
  assert.equal(run.tasks[1].result.project_id, 42)
  assert.equal(run.tasks[1].tools[0].name, "get_project")
  assert.equal(run.tasks[1].tools[0].status, "completed")
  assert.equal(run.approval.status, "pending")
  assert.equal(run.approval.details.project_name, "Synthetic")
  assert.equal(run.approval.capability, "database.create_project")
  assert.equal(officeAgentStatus(run, "database"), "waiting_approval")
  assert.equal(isLiveActive(run), true)
  run = [
    event("approval.decision_queued"),
    event("run.resumed"),
    event("approval_resolved", { approval_id: "review", status: "rejected" }),
    event("task_blocked", { task_id: "save", error_code: "approval_rejected" }),
    event("response.delta", { text: "Draft ready. " }),
    event("response.delta", { text: "Save declined." }),
    event("run.completed", { text: "Draft ready. Save declined.", message_id: "stored" }),
  ].reduce(applyLiveEvent, run)
  assert.equal(run.approval.status, "rejected")
  assert.equal(run.tasks[2].status, "blocked")
  assert.equal(run.response, "Draft ready. Save declined.")
  assert.equal(run.messageId, "stored")
  assert.equal(isLiveActive(run), false)
})

test("office shows pending work when a later task for the same agent has already completed", () => {
  const tasks = [
    { agentId: "database", status: "waiting_approval" },
    { agentId: "database", status: "completed" },
  ]
  assert.equal(officeAgentStatus({ tasks }, "database"), "waiting_approval")
  tasks.push({ agentId: "database", status: "running" })
  assert.equal(officeAgentStatus({ tasks }, "database"), "running")
})

test("all six specialist results drive their own office character and activity", () => {
  const capabilities = [
    "database.get_project", "project.plan", "matching.rank",
    "research.search", "rag.answer", "gmail.search",
  ]
  const tasks = capabilities.map(capability => ({
    task_id: capability.split(".")[0], capability, depends_on: [],
  }))
  let run = [
    event("run.queued"), event("run.started"), event("plan_summary", { tasks }),
    ...tasks.map(task => event("agent_started", task)),
  ].reduce(applyLiveEvent, initialRun)
  for (const task of tasks) assert.equal(officeAgentStatus(run, task.task_id), "running")

  for (const task of tasks) {
    const result = { count: 1 }
    run = [
      event("tool_activity", task), event("agent_completed", task),
      event("agent_result", { ...task, result, tools: [`${task.task_id}_tool`] }),
    ].reduce(applyLiveEvent, run)
    const row = run.tasks.find(item => item.id === task.task_id)
    assert.equal(officeAgentStatus(run, task.task_id), "completed")
    assert.deepEqual(row.result, result)
    assert.equal(row.tools[0].name, `${task.task_id}_tool`)
  }
  run = [
    event("response.delta", { text: "Six specialists completed." }),
    event("run.completed", { text: "Six specialists completed.", message_id: "stored" }),
  ].reduce(applyLiveEvent, run)
  assert.equal(run.response, "Six specialists completed.")
  assert.equal(run.messageId, "stored")
})

test("cancellation closes an undecided approval and a different run cannot update it", () => {
  const run = [
    event("run.queued"), event("approval_requested", { approval_id: "review" }),
    event("run.cancel_requested"), event("run.cancelled", { text: "Cancelled", message_id: "stored" }),
  ].reduce(applyLiveEvent, initialRun)
  assert.equal(run.status, "cancelled")
  assert.equal(run.approval.status, "cancelled")
  assert.equal(applyLiveEvent(run, event("response.delta", { text: "Foreign" }, "foreign")), run)
})

test("socket authenticates, replays by cursor, filters duplicates and refreshes credentials", async () => {
  const sockets = []
  class Socket {
    readyState = 1
    sent = []
    constructor(url) { sockets.push(this); this.url = url }
    send(frame) { this.sent.push(JSON.parse(frame)) }
    close() { this.readyState = 3; this.onclose?.({ code: 1000 }) }
    receive(frame) { this.onmessage({ data: JSON.stringify(frame) }) }
  }
  const received = []
  const statuses = []
  let token = "initial"
  const url = workspaceSocketUrl("https://api.example.test", "https://app.example.test")
  const stop = connectWorkspaceSocket({ url, conversationId: "chat", WebSocketImpl: Socket,
    getToken: () => token, renewSession: async () => { token = "refreshed" },
    onEvent: value => received.push(value.event_id), onStatus: status => statuses.push(status),
  })
  try {
    const first = sockets[0]
    assert.equal(first.url, "wss://api.example.test/ws/chat/")
    first.onopen()
    first.receive(event("chat.ready"))
    first.receive(event("chat.subscribed"))
    assert.equal(statuses.at(-1), "restoring")
    first.receive({ ...event("run.queued"), event_id: 3 })
    first.receive({ ...event("run.queued"), event_id: 3 })
    first.receive({ ...event("run.queued"), event_id: 4, conversation_id: "other" })
    first.receive(event("chat.replay_more"))
    first.receive(event("chat.replay_complete"))
    assert.equal(statuses.at(-1), "connected")
    assert.deepEqual(first.sent, [
      { type: "authenticate", access_token: "initial" },
      { type: "subscribe", conversation_id: "chat", after_event_id: 0, ack_replay: true },
      { type: "replay" },
    ])
    await first.onclose({ code: 4401 })
    await new Promise(resolve => setTimeout(resolve, 550))
    const next = sockets[1]
    next.onopen()
    next.receive(event("chat.ready"))
    next.receive({ ...event("run.queued"), event_id: 3 })
    next.receive({ ...event("run.started"), event_id: 8 })
    assert.deepEqual(next.sent, [
      { type: "authenticate", access_token: "refreshed" },
      { type: "subscribe", conversation_id: "chat", after_event_id: 3, ack_replay: true },
    ])
    assert.deepEqual(received, [3, 8])
  } finally {
    stop()
  }
})
test("retry replay preserves completed work and requeues blocked descendants", () => {
  const tasks = [
    { id: "later", status: "blocked", dependencies: ["child"] },
    { id: "saved", status: "completed", result: { id: 5 } },
    { id: "research", status: "failed", error: "timeout" },
    { id: "child", status: "blocked", dependencies: ["research"] },
  ]
  const run = { id: "run", status: "completed", messageId: "old", tasks }
  const retried = applyLiveEvent(run, { event_type: "run.retry_queued", run_id: "run", data: { task_ids: ["research"] } })
  assert.deepEqual(retried.tasks.map(task => task.status), ["waiting_dependency", "completed", "queued", "waiting_dependency"])
  assert.equal(retried.tasks[1], tasks[1])
  assert.equal(retried.messageId, undefined)
})
