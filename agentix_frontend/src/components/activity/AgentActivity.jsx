import { useId, useState } from "react"
import { Activity, ArrowDownRight, BookOpen, ChevronDown, Clock3, Database, FolderKanban, GitBranch, Mail, Search, Sparkles, Users } from "lucide-react"
import { durationBetween, executionGroups, recentActivity, statuses, taskDescription, usageLabels } from "./activityPresentation.js"
import { ApprovalCard } from "./ApprovalCard"
import "./agentActivity.css"

const agentIcons = {
  supervisor: Sparkles,
  database: Database,
  project: FolderKanban,
  matching: Users,
  research: Search,
  rag: BookOpen,
  gmail: Mail,
}

function showValue(value) {
  if (typeof value === "string") return value
  return JSON.stringify(value, null, 2)
}

function Timestamp({ label, value }) {
  if (!value || !Number.isFinite(Date.parse(value))) return null
  const time = new Intl.DateTimeFormat(undefined, { timeStyle: "medium" }).format(new Date(value))
  return <span title={label}><time dateTime={value}>{time}</time></span>
}

function ExecutionTask({ task, agent, selected, onSelectAgent, dependencyNames, demo }) {
  const Icon = agentIcons[task.agentId] ?? Sparkles
  const duration = durationBetween(task.startedAt, task.completedAt)
  const hasTime = task.startedAt || task.completedAt
  const usage = usageLabels(task.metrics)

  return (
    <article className="aaw-task" data-status={task.status} data-selected={selected}>
      <header className="aaw-task-header">
        <button type="button" className="aaw-agent" aria-pressed={selected} onClick={() => onSelectAgent(task.agentId)}>
          <span className="aaw-agent-icon"><Icon size={16} aria-hidden="true" /></span>
          <span>{agent?.name ?? task.agentId}</span>
        </button>
        <span className="aaw-status"><span aria-hidden="true" />{statuses[task.status] ?? task.status}</span>
      </header>
      <h3>{taskDescription(task)}</h3>
      {task.activity && <p>{task.activity}</p>}
      {task.status === "waiting_dependency" && dependencyNames.length > 0 && (
        <span className="aaw-meta"><ArrowDownRight size={13} aria-hidden="true" /> {dependencyNames.join(", ")}</span>
      )}
      {hasTime && (
        <div className="aaw-meta">
          <Clock3 size={13} aria-hidden="true" />
          {task.startedAt && <>Started <Timestamp label="Started" value={task.startedAt} /></>}
          {task.completedAt && <>Ended <Timestamp label="Ended" value={task.completedAt} /></>}
          {duration && <span>· {duration}</span>}
        </div>
      )}
      {task.error && <p className="aaw-error">{showValue(task.error)}</p>}
      {usage.length > 0 && <p className="aaw-meta">{usage.join(" · ")}</p>}
      {task.retry != null && <p className="aaw-meta">Retry information · {showValue(task.retry)}</p>}
      {task.result != null && (
        <details className="aaw-details"><summary>{demo ? "Demo response" : "Specialist result"}</summary><pre>{showValue(task.result)}</pre></details>
      )}
      {task.tools?.length > 0 && (
        <details className="aaw-details">
          <summary>{demo ? "Demo tools" : "Tool activity"} ({task.tools.length})</summary>
          <ul>{task.tools.map((tool, index) => (
            <li key={tool.id ?? index}>
              {tool.name ? <><strong>{tool.name}</strong>{tool.status && <span> · {statuses[tool.status] ?? tool.status}</span>}</> : <pre>{showValue(tool)}</pre>}
              {tool.details != null && <pre>{showValue(tool.details)}</pre>}
            </li>
          ))}</ul>
        </details>
      )}
    </article>
  )
}

export function AgentActivity({ agents, run, selectedAgent, onSelectAgent, onApproval, demo = true, approvalBusy, approvalSubmission }) {
  const [expanded, setExpanded] = useState(false)
  const contentId = useId()
  const tasks = run?.tasks ?? []
  const groups = executionGroups(tasks)
  const completed = tasks.filter(({ status }) => status === "completed").length
  const agentById = new Map(agents.map((agent) => [agent.id, agent]))
  const taskById = new Map(tasks.map((task) => [task.id, task]))
  const approval = run?.approval
  const usage = usageLabels(run?.metrics, { duration: true })
  const approvalCard = approval && <ApprovalCard approval={approval} onApproval={onApproval} demo={demo}
    approvalBusy={approvalBusy} approvalSubmission={approvalSubmission} agentId={taskById.get(approval.taskId)?.agentId} />

  return (
    <section className="aaw-activity" aria-label="Agent activity">
      <header className="aaw-heading">
        <span className="aaw-heading-icon"><Activity size={18} aria-hidden="true" /></span>
        <p>{demo ? "Demo activity" : "Live execution"}</p>
        <span className="aaw-run-state">{statuses[run?.status ?? "idle"] ?? run.status}</span>
        {tasks.length > 0 && <button type="button" className="aaw-view-all" aria-expanded={expanded}
          aria-controls={contentId} onClick={() => setExpanded(value => !value)}>
          {expanded ? "Show less" : "View all"} <ChevronDown size={13} aria-hidden="true" />
        </button>}
      </header>
      <div id={contentId}>
      {expanded && usage.length > 0 && <p className="aaw-meta" aria-label="Workflow usage">{usage.join(" · ")}</p>}
      {tasks.length === 0 ? (
        <div className="aaw-empty">
          <GitBranch size={20} aria-hidden="true" />
          <strong>{run?.status === "running" ? "Waiting for specialist activity" : "No specialist activity"}</strong>
          <p>{demo ? "Start a demo conversation to see agents and their results here."
            : run?.error || "Specialist tasks appear here when the Supervisor dispatches them."}</p>
        </div>
      ) : !expanded ? (
        <ol className="aaw-compact">
          {recentActivity(tasks).map(task => {
            const Icon = agentIcons[task.agentId] ?? Sparkles
            return <li className="aaw-task aaw-compact-row" data-status={task.status}
              data-selected={selectedAgent === task.agentId} key={task.id}>
              <button type="button" className="aaw-agent" aria-pressed={selectedAgent === task.agentId}
                onClick={() => onSelectAgent(task.agentId)}>
                <span className="aaw-agent-icon" data-agent={task.agentId}><Icon size={15} aria-hidden="true" /></span>
                <span className="aaw-compact-copy"><strong>{agentById.get(task.agentId)?.name ?? task.agentId}</strong>
                  <span>{taskDescription(task)}</span>
                </span>
              </button>
              <span className="aaw-status"><span aria-hidden="true" />{statuses[task.status] ?? task.status}</span>
            </li>
          })}
        </ol>
      ) : (
        <>
          <div className="aaw-progress">
            <div><span>Workflow progress</span><span role="status">{completed} of {tasks.length} completed</span></div>
            <progress aria-label="Completed tasks" value={completed} max={tasks.length} />
          </div>
          <ol className="aaw-groups">
            {groups.map((group) => (
              <li key={group.id} className={group.parallel ? "aaw-parallel" : undefined}>
                {group.parallel && <p className="aaw-branch-label"><GitBranch size={14} aria-hidden="true" /> Parallel branch</p>}
                {group.tasks.map((task) => (
                  <div key={task.id}>
                    <ExecutionTask task={task} agent={agentById.get(task.agentId)} selected={selectedAgent === task.agentId} demo={demo}
                      onSelectAgent={onSelectAgent} dependencyNames={(task.dependencies ?? []).map((id) => taskById.get(id)?.title ?? id)} />
                    {approval?.taskId === task.id && approvalCard}
                  </div>
                ))}
              </li>
            ))}
          </ol>
        </>
      )}
      {(!expanded || !taskById.has(approval?.taskId)) && approvalCard}
      </div>
    </section>
  )
}
