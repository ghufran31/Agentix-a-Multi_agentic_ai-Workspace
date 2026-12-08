import { agents } from "./execution.js"

const settled = new Set(["completed", "failed", "blocked", "cancelled"])
const names = new Map(agents.map(({ id, name }) => [id, name]))
const labels = ["Received", "Planning", "Specialists", "Response"]

export function elapsedSeconds(start, now) {
  const timestamp = Date.parse(start)
  return Number.isFinite(timestamp) ? Math.max(0, Math.floor((now - timestamp) / 1000)) : null
}

export function processingClock(start, wallNow, monotonicNow) {
  const serverStart = Date.parse(start)
  const elapsedAtReceipt = Number.isFinite(serverStart) ? Math.max(0, wallNow - serverStart) : 0
  return (tick) => Math.max(0, Math.floor((elapsedAtReceipt + tick - monotonicNow) / 1000))
}

export function processingView(run, { connected = true, demo = false } = {}) {
  const tasks = run.tasks ?? []
  const working = tasks.filter(task => task.status === "running")
  const activeAgents = [...new Set(working.map(task => task.agentId))]
    .map(id => names.get(id) ?? id).filter(Boolean)
  const planned = run.planValidated || run.stage === "plan" || tasks.length > 0
  const executed = Boolean(working.length || tasks.some(task => task.startedAt))
  const resultsReady = tasks.length > 0 && tasks.every(task => settled.has(task.status))
  const terminal = settled.has(run.status)
  const general = run.stage === "general"
  const responding = general || Boolean(run.response) || (resultsReady && !terminal)
  const paused = (!connected && !demo) || run.status === "waiting"
  const activeStep = run.status === "queued" ? 0 : responding ? 3 : planned ? 2 : 1
  const confirmed = [true, planned, resultsReady && executed, terminal && Boolean(run.response)]
  const steps = labels.map((label, index) => ({
    label, state: !terminal && index === activeStep ? (paused ? "paused" : "current")
      : confirmed[index] ? "done" : "pending",
  })).filter((_, index) => !general || index === 0 || index === 3)

  let state = "planning"
  let title = "Planning your request"
  let detail = "The Supervisor is deciding which steps your request needs."
  if (!connected && !demo) {
    state = "offline"
    title = "Live updates paused"
    detail = "The latest status will appear when the connection is restored."
  } else if (run.status === "waiting") {
    state = "approval"
    title = "Waiting for your approval"
    detail = "Review the requested action below to continue."
  } else if (run.status === "cancelling") {
    state = "cancelling"
    title = "Cancellation requested"
    detail = "Waiting for the workflow to stop."
  } else if (run.status === "failed" || run.status === "cancelled" || run.status === "completed") {
    state = run.status
    title = { failed: "Workflow ended with an error", cancelled: "Workflow cancelled", completed: "Workflow complete" }[state]
    detail = run.error || ""
  } else if (run.status === "queued") {
    state = "queued"
    title = run.recovering ? "Retry queued" : "Request received"
    detail = "Waiting for the execution worker."
  } else if (responding) {
    state = "response"
    title = run.response ? "Writing the response" : "Preparing the response"
    detail = general ? "" : "The Supervisor is assembling the available results."
  } else if (run.recovering && !activeAgents.length) {
    state = "recovery"
    title = "Resuming the workflow"
    detail = "Previously completed steps are retained."
  } else if (planned) {
    state = "execution"
    title = activeAgents.length ? "Specialists are working" : "Preparing specialist tasks"
    detail = activeAgents.length ? "" : "Waiting for the next task to start."
  }
  return { state, title, detail, steps, activeAgents, animated: !paused && !terminal }
}

export function extendedProcessingNote(view, seconds) {
  if (seconds === null || seconds < 25) return ""
  if (view.state === "planning") return "Complex requests can take longer to plan. Updates will appear here as they arrive."
  if (view.state === "execution") return "This workflow is still in progress. Results will appear as they arrive."
  return ""
}
