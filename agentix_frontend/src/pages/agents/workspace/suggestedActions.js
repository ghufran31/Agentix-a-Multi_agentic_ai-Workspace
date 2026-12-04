export function responseActions(run, messageId, { demo, latest, ready, busy }) {
  if (demo || !latest || !run?.messageId || messageId !== run.messageId) return { suggestions: [], canRetry: false }
  const actionable = ready && !busy
  const suggestions = run.status === "completed" && Array.isArray(run.suggestedActions)
    ? run.suggestedActions.filter(action => action.kind === "inspect" || (actionable && action.kind === "prompt"))
    : []
  return { suggestions, canRetry: Boolean(
    actionable && ["completed", "failed"].includes(run.status) && run.retryTaskIds?.length,
  ) }
}
