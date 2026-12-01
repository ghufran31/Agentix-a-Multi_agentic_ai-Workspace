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
