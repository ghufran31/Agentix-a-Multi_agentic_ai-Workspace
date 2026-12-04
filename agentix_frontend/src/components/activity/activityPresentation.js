export const statuses = {
  idle: 'Idle',
  queued: 'Queued',
  running: 'Running',
  waiting_dependency: 'Waiting for dependency',
  waiting_approval: 'Waiting for approval',
  completed: 'Completed',
  failed: 'Failed',
  cancelled: 'Cancelled',
}

export function executionGroups(tasks) {
  const groups = []
  const parallelGroups = new Map()

  for (const task of tasks) {
    if (!task.parallelGroup) {
      groups.push({ id: `task:${task.id}`, parallel: false, tasks: [task] })
      continue
    }
    if (!parallelGroups.has(task.parallelGroup)) {
      const group = { id: `parallel:${task.parallelGroup}`, parallel: true, tasks: [] }
      parallelGroups.set(task.parallelGroup, group)
      groups.push(group)
    }
    parallelGroups.get(task.parallelGroup).tasks.push(task)
  }

  return groups
}

export function durationBetween(start, end) {
  const started = Date.parse(start)
  const elapsed = Date.parse(end) - started
  if (!Number.isFinite(elapsed) || elapsed < 0) return null
  if (elapsed < 1000) return '<1 sec'
  const seconds = Math.floor(elapsed / 1000)
  if (seconds < 60) return `${seconds} sec`
  return `${Math.floor(seconds / 60)} min ${seconds % 60} sec`
}

export function usageLabels(metrics, { duration = false } = {}) {
  const labels = []
  const count = new Intl.NumberFormat()
  if (duration && Number.isFinite(metrics?.duration_ms) && metrics.duration_ms >= 0) {
    const seconds = metrics.duration_ms / 1000
    labels.push(seconds < 60 ? `${count.format(Math.round(seconds * 10) / 10)} sec elapsed`
      : `${Math.floor(seconds / 60)} min ${Math.floor(seconds % 60)} sec elapsed`)
  }
  if (Number.isInteger(metrics?.llm_calls) && metrics.llm_calls >= 0) {
    labels.push(`${count.format(metrics.llm_calls)} model ${metrics.llm_calls === 1 ? "call" : "calls"}`)
  }
  if (Number.isInteger(metrics?.total_tokens) && metrics.total_tokens >= 0) {
    labels.push(`${count.format(metrics.total_tokens)} tokens`)
  }
  const cost = metrics?.estimated_cost_usd
  if ((typeof cost === "number" || typeof cost === "string" && cost.trim()) &&
      Number.isFinite(Number(cost)) && Number(cost) >= 0) {
    labels.push(`${new Intl.NumberFormat(undefined, {
      style: "currency", currency: "USD", maximumSignificantDigits: 4,
    }).format(Number(cost))} est.`)
  }
  return labels
}
