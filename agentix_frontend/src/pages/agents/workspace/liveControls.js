import { isLiveActive } from "./liveExecution.js"

export function workspaceReady(demo, conversationId, connection) {
  return demo || !conversationId || (
    connection.conversationId === conversationId && connection.status === "connected"
  )
}

export function canControlRun(run, action, approvalId) {
  if (action === "retry") return Boolean(run?.id && ["completed", "failed"].includes(run.status) && run.retryTaskIds?.length)
  if (!run?.id || !isLiveActive(run) || run.status === "cancelling") return false
  if (action === "cancel") return true
  return (action === "approve" || action === "reject") && run.status === "waiting"
    && run.approval?.status === "pending" && run.approval.id === approvalId
}

export function acknowledgeRunControl(run, { action, approvalId, response }) {
  if (!run || run.id !== response.run_id || !canControlRun(run, action, approvalId)) return run
  if (action === "retry") return { ...run, status: response.status }
  // Keep the active view until the journal delivers the final transcript and task states.
  if (action === "cancel" && response.cancel_requested) return { ...run, status: "cancelling" }
  if (action !== "cancel" && response.status !== "waiting") {
    return { ...run, status: "queued", approval: { ...run.approval, status: "submitted" } }
  }
  return run
}
