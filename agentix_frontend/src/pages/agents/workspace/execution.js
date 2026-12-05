export const demoPrompt = "Create a Flutter e-commerce project plan, research the latest technologies and find suitable employees."

export const agents = [
  ["supervisor", "Supervisor Agent", "Workflow coordination"],
  ["database", "Database Agent", "Company records"],
  ["project", "Project Agent", "Project specifications"],
  ["matching", "Employee Matching Agent", "Workforce recommendations"],
  ["research", "Research Agent", "Source research"],
  ["rag", "RAG Agent", "Document retrieval"],
  ["gmail", "Gmail Agent", "Email workflows"],
  ["tasks", "Task Management Agent", "Reserved workstation", true],
  ["calendar", "Calendar Agent", "Reserved workstation", true],
  ["documents", "Document Generation Agent", "Reserved workstation", true],
  ["slides", "Presentation Agent", "Reserved workstation", true],
].map(([id, name, role, future]) => ({ id, name, role, future }))

export const initialRun = { status: "idle", tasks: [], approval: null, response: "" }
const eventFields = {
  run_started: [],
  plan_created: ["tasks"],
  task_queued: ["taskId"],
  agent_started: ["taskId"],
  agent_activity: ["taskId", "activity"],
  agent_response_delta: ["delta"],
  agent_result: ["taskId", "result"],
  approval_requested: ["approval"],
  approval_resolved: ["approvalId", "decision"],
  agent_completed: ["taskId"],
  agent_failed: ["taskId", "error"],
  run_completed: [],
  run_cancelled: [],
}

const taskStatuses = new Set(["idle", "queued", "running", "waiting_dependency", "waiting_approval", "completed", "failed", "cancelled"])
const isText = (value) => typeof value === "string" && value.length > 0

function validPlan(tasks) {
  if (!Array.isArray(tasks) || tasks.length === 0 || tasks.some((task) =>
    !isText(task?.id) || !isText(task.title) || !taskStatuses.has(task.status)
    || !agents.some(({ id, future }) => id === task.agentId && !future)
    || !Array.isArray(task.dependencies))) return false
  const ids = new Set(tasks.map(({ id }) => id))
  return ids.size === tasks.length
    && tasks.every(({ id, dependencies }) => dependencies.every((dependency) => dependency !== id && ids.has(dependency)))
}

export function applyEvent(run, event) {
  const fields = Object.hasOwn(eventFields, event?.type) && eventFields[event.type]
  if (!fields || fields.some((key) => event[key] == null) || !Number.isFinite(Date.parse(event.at))) {
    throw new TypeError("Invalid workspace event")
  }
  if (event.type === "run_started") return { ...initialRun, status: "running", startedAt: event.at }
  if (run.status !== "running") return run
  if (event.type === "plan_created") {
    if (!validPlan(event.tasks)) throw new TypeError("Invalid workspace plan")
    return { ...run, tasks: event.tasks }
  }
  if (event.taskId !== undefined && !run.tasks.some(({ id }) => id === event.taskId)) {
    throw new TypeError("Unknown workspace task")
  }
  if (event.type === "approval_requested" && (!isText(event.approval.id)
      || !isText(event.approval.title) || event.approval.status !== "pending"
      || !run.tasks.some(({ id }) => id === event.approval.taskId))) {
    throw new TypeError("Invalid workspace approval")
  }
  if (event.type === "approval_resolved" && !["approved", "rejected"].includes(event.decision)) {
    throw new TypeError("Invalid workspace approval decision")
  }
  if (event.type === "agent_response_delta") return { ...run, response: run.response + event.delta }
  if (event.type === "run_completed") return {
    ...run, status: run.tasks.some(({ status }) => status === "failed") ? "failed" : "completed",
  }
  if (event.type === "run_cancelled") return {
    ...run, status: "cancelled",
    approval: run.approval?.status === "pending" ? { ...run.approval, status: "cancelled" } : run.approval,
    tasks: run.tasks.map((task) => ["completed", "failed", "cancelled"].includes(task.status)
      ? task : { ...task, status: "cancelled", completedAt: event.at }),
  }
  const update = (taskId, changes) => ({
    ...run, tasks: run.tasks.map((task) => task.id === taskId ? { ...task, ...changes } : task),
  })
  const { taskId, at } = event
  switch (event.type) {
    case "task_queued": return update(taskId, { status: "queued" })
    case "agent_started": return update(taskId, { status: "running", startedAt: at })
    case "agent_activity": return update(taskId, { activity: event.activity })
    case "agent_result": return update(taskId, { result: event.result, tools: event.tools })
    case "agent_completed": return update(taskId, { status: "completed", completedAt: at })
    case "agent_failed": return update(taskId, { status: "failed", error: event.error, completedAt: at })
    case "approval_requested": return {
      ...update(event.approval.taskId, { status: "waiting_approval" }), approval: event.approval,
    }
    case "approval_resolved":
      if (run.approval?.id !== event.approvalId || run.approval.status !== "pending") return run
      return {
        ...update(run.approval.taskId, { status: event.decision === "approved" ? "running" : "cancelled", ...(event.decision === "rejected" && { completedAt: at }) }),
        approval: { ...run.approval, status: event.decision },
      }
    default: return run
  }
}
