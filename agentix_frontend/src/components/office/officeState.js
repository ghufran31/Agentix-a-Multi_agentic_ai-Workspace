export const OFFICE_SPOTS = [
  { x: -7.1, z: -3.2, turn: 0, model: "suit", label: "Supervisor cabin" },
  { x: -2.8, z: -2.55, turn: 0, model: "casual", label: "Database" },
  { x: 0, z: -2.55, turn: 0, model: "creative", label: "Projects" },
  { x: 2.8, z: -2.55, turn: 0, model: "formal", label: "Matching" },
  { x: -2.8, z: 1.45, turn: 0, model: "formal", label: "Research" },
  { x: 0, z: 1.45, turn: 0, model: "suit", label: "Documents" },
  { x: 2.8, z: 1.45, turn: 0, model: "casual", label: "Gmail" },
]

const AGENT_PATTERNS = [
  /supervisor/i, /database/i, /project/i, /matching/i, /research/i, /rag|document retrieval/i, /gmail|email/i,
]

export function officeRoster(agents) {
  return AGENT_PATTERNS.map((pattern, index) => ({
    ...OFFICE_SPOTS[index],
    agent: agents.find(agent => !agent.future && pattern.test(agent.name)),
  }))
}

export function latestTask(run, agentId) {
  const tasks = [...(run?.tasks ?? [])].reverse().filter(task => task.agentId === agentId)
  for (const status of ["running", "waiting_approval", "queued", "waiting_dependency"]) {
    const task = tasks.find(task => task.status === status)
    if (task) return task
  }
  return tasks[0]
}

export function officeAgentStatus(run, agentId) {
  const direct = latestTask(run, agentId)
  if (direct) return direct.status
  if (agentId === "supervisor") {
    if (run?.status === "waiting") return "waiting_approval"
    if (run?.status === "cancelling") return "queued"
    if (["queued", "running", "completed", "partial", "failed", "cancelled"].includes(run?.status)) return run.status
  }
  return "idle"
}

export function supervisorPose(run) {
  if (run?.status !== "running") return undefined
  return run.tasks?.length ? "coordinating" : "planning"
}

export function statusLabel(status) {
  return {
    idle: "Idle", queued: "Queued", running: "Working", completed: "Complete", failed: "Failed",
    cancelled: "Cancelled", waiting_dependency: "Waiting for dependency",
    blocked: "Waiting for dependency", waiting_approval: "Waiting for approval",
  }[status] ?? status.replaceAll("_", " ")
}

export function statusColor(status) {
  return {
    running: "#4092ff", completed: "#36aa81", failed: "#e46973",
    waiting_approval: "#d99840", queued: "#8985d9",
  }[status] ?? "#8ea1ad"
}
