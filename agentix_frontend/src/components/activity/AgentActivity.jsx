import { Activity, ArrowDownRight, BookOpen, Check, Clock3, Database, FolderKanban, GitBranch, Mail, Search, ShieldCheck, Sparkles, Users, X } from "lucide-react"
import { durationBetween, executionGroups, statuses, usageLabels } from "./activityPresentation.js"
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

function ReviewDetails({ value }) {
  if (Array.isArray(value)) return <ul>{value.map((item, i) => <li key={i}><ReviewDetails value={item} /></li>)}</ul>
  if (value && typeof value === "object") return <dl className="aw-result-facts">{Object.entries(value).map(([label, item]) =>
    <div key={label}><dt>{label.replaceAll("_", " ")}</dt><dd><ReviewDetails value={item} /></dd></div>)}</dl>
  return value == null ? "—" : String(value)
}

export function ApprovalCard({ approval, onApproval, demo, approvalBusy, showRaw = true }) {
  const pending = approval.status === "pending" || approval.status === "requested"

  return (
    <section className="aaw-approval" aria-label={demo ? "Simulated approval" : "Approval request"}>
      <header><ShieldCheck size={16} aria-hidden="true" /> {demo ? "Simulated approval" : "Approval request"}</header>
      <strong>{approval.title}</strong>
      {approval.details != null && (showRaw ? <pre>{showValue(approval.details)}</pre> : <ReviewDetails value={approval.details} />)}
      {pending ? (
        <div className="aaw-approval-actions">
          <button type="button" disabled={approvalBusy} onClick={() => onApproval(approval.id, "rejected")}><X size={14} /> Reject</button>
          <button type="button" disabled={approvalBusy} onClick={() => onApproval(approval.id, "approved")}><Check size={14} /> Approve</button>
        </div>
      ) : <span className="aaw-meta" role="status">{{
        approved: "Approved", rejected: "Rejected", cancelled: "Cancelled", submitted: "Decision submitted",
        expired: "Expired", invalid: "Invalid decision", closed: "Request closed",
      }[approval.status]}{demo ? " in demo" : ""}</span>}
    </section>
  )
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
      <h3>{task.title}</h3>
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

export function AgentActivity({ agents, run, selectedAgent, onSelectAgent, onApproval, demo = true, approvalBusy }) {
  const tasks = run?.tasks ?? []
  const groups = executionGroups(tasks)
  const completed = tasks.filter(({ status }) => status === "completed").length
  const agentById = new Map(agents.map((agent) => [agent.id, agent]))
  const taskById = new Map(tasks.map((task) => [task.id, task]))
  const approval = run?.approval
  const usage = usageLabels(run?.metrics, { duration: true })

  return (
    <section className="aaw-activity" aria-label="Agent activity">
      <header className="aaw-heading">
        <span className="aaw-heading-icon"><Activity size={18} aria-hidden="true" /></span>
        <p>{demo ? "Demonstration data" : run?.stage || "Live execution"}</p>
        <span className="aaw-run-state">{statuses[run?.status ?? "idle"] ?? run.status}</span>
      </header>
      {usage.length > 0 && <p className="aaw-meta" aria-label="Workflow usage">{usage.join(" · ")}</p>}
      {tasks.length === 0 ? (
        <div className="aaw-empty">
          <GitBranch size={20} aria-hidden="true" />
          <strong>No tasks yet</strong>
          <p>{demo ? "Start a demo conversation to see agents and their results here."
            : run?.error || "Specialist tasks appear here when the Supervisor dispatches them."}</p>
        </div>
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
                    {approval?.taskId === task.id && <ApprovalCard approval={approval} onApproval={onApproval} demo={demo} approvalBusy={approvalBusy} />}
                  </div>
                ))}
              </li>
            ))}
          </ol>
          {approval && !taskById.has(approval.taskId) && <ApprovalCard approval={approval} onApproval={onApproval} demo={demo} approvalBusy={approvalBusy} />}
        </>
      )}
    </section>
  )
}
