import { initialRun } from "./execution.js"

const active = new Set(["queued", "running", "waiting", "cancelling"])
export const isLiveActive = (run) => active.has(run?.status)
const label = (value) => value?.replaceAll("_", " ") ?? ""
const agentId = (capability) => capability?.split(".")[0] ?? "supervisor"
const terminal = new Set(["completed", "failed", "cancelled"])

export function applyLiveEvent(run, event) {
  const { event_type: type, run_id: id, timestamp, data = {} } = event
  if (run.id !== id && type !== "run.queued") return run
  const patchTask = (changes) => ({
    ...run,
    tasks: run.tasks.map(task => task.id === data.task_id ? { ...task, ...changes } : task),
  })
  const taskTools = run.tasks.find(task => task.id === data.task_id)?.tools
  switch (type) {
    case "run.queued": return { ...initialRun, id, status: "queued", startedAt: timestamp }
    case "run.started":
    case "run.resumed": return { ...run, status: "running", startedAt: run.startedAt ?? timestamp }
    case "run.retry_queued": {
      const affected = new Set(data.task_ids ?? [])
      for (let size = -1; size !== affected.size;) {
        size = affected.size
        for (const task of run.tasks) {
          if (task.status === "blocked" && (!task.error || task.error === "prerequisite failed") &&
              task.dependencies?.some(id => affected.has(id))) affected.add(task.id)
        }
      }
      return { ...run, status: "queued", startedAt: timestamp, recovering: true,
        messageId: undefined, response: "", error: "", metrics: undefined,
        retryTaskIds: [], approval: null, tasks: run.tasks.map(task => affected.has(task.id)
          ? { ...task, status: task.dependencies?.length ? "waiting_dependency" : "queued",
            error: undefined, startedAt: undefined, completedAt: undefined, tools: [] } : task) }
    }
    case "planner_decision": return { ...run, stage: label(data.status), error: label(data.error_code) }
    case "conversation.general": return { ...run, stage: "general" }
    case "plan_validated": return { ...run, planValidated: true }
    case "plan_summary": return {
      ...run, tasks: (data.tasks ?? []).map(task => ({
        id: task.task_id, agentId: agentId(task.capability), title: task.capability, capability: task.capability,
        dependencies: task.depends_on ?? [], status: task.depends_on?.length ? "waiting_dependency" : "queued",
      })),
    }
    case "task_scheduled": return patchTask({ status: "queued" })
    case "agent_started": return patchTask({ status: "running", startedAt: timestamp })
    case "tool_activity": {
      const task = run.tasks.find(item => item.id === data.task_id)
      return patchTask({ tools: [...(task?.tools ?? []), { name: data.capability, status: "running" }] })
    }
    case "agent_result": return patchTask({ result: data.result, presentation: data.presentation,
      tools: data.tools?.length
        ? data.tools.map(name => ({ name, status: "completed" }))
        : taskTools?.map(tool => ({ ...tool, status: "completed" })) })
    case "agent_completed": return patchTask({ status: "completed", completedAt: timestamp, metrics: data.metrics })
    case "agent_failed":
    case "task_blocked": return patchTask({
      status: type === "agent_failed" ? "failed" : "blocked", completedAt: timestamp, error: label(data.error_code),
        tools: taskTools?.map(tool => ({ ...tool, status: "failed" })), metrics: data.metrics,
    })
    case "approval_requested": return {
      ...patchTask({ status: "waiting_approval" }), status: "waiting",
      approval: { id: data.approval_id, taskId: data.task_id, title: data.summary,
        capability: data.capability, details: data.review, expiresAt: data.expires_at, status: "pending" },
    }
    case "approval.decision_queued":
      return { ...run, status: "queued", approval: run.approval && { ...run.approval, status: "submitted" } }
    case "approval_resolved":
      return run.approval?.id === data.approval_id
        ? { ...run, approval: { ...run.approval, status: data.status } } : run
    case "run.cancel_requested": return { ...run, status: "cancelling" }
    case "response.delta": return { ...run, response: run.response + (data.text ?? "") }
    case "run.completed":
    case "run.failed":
    case "run.cancelled":
      return { ...run, status: type.split(".")[1], response: data.text ?? run.response,
        messageId: data.message_id, entityChoices: data.entity_choices, error: label(data.error_code),
        suggestedActions: data.suggested_actions,
        retryTaskIds: data.retry_task_ids ?? [], metrics: data.metrics,
        approval: run.approval?.status === "pending" || run.approval?.status === "submitted"
          ? { ...run.approval, status: type === "run.cancelled" ? "cancelled" : "closed" } : run.approval,
        tasks: run.tasks.map(task => terminal.has(task.status) || task.status === "blocked" ? task
          : { ...task, status: type === "run.cancelled" ? "cancelled" : "failed",
            tools: task.tools?.map(tool => ({ ...tool, status: type === "run.cancelled" ? "cancelled" : "failed" })) }) }
    default: return run
  }
}
