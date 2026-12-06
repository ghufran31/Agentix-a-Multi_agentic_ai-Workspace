import { CalendarDays, ClipboardList, FolderKanban, Layers, Users } from "lucide-react"
import { readable } from "./richResults.js"
import "./projectShowcase.css"

const compactLimit = 4
const list = value => Array.isArray(value) ? value : []
const labels = value => (Array.isArray(value) ? value : typeof value === "string" ? value.split(/[,;\r\n]+/) : [])
  .map(item => (typeof item === "string" ? item : item?.name)?.trim()).filter(Boolean)

function Tags({ label, values }) {
  const items = [...new Set(labels(values))]
  if (!items.length) return null
  return <div className="aw-proj-tags"><strong>{label}</strong><ul aria-label={label}>
    {items.map(item => <li key={item}>{item}</li>)}
  </ul></div>
}

function DueDate({ date }) {
  if (!date) return null
  const isoDate = /^\d{4}-\d{2}-\d{2}$/.test(date)
  const parsed = isoDate ? Date.parse(date) : NaN
  const label = Number.isFinite(parsed)
    ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeZone: "UTC" }).format(parsed)
    : date
  return <span className="aw-proj-date"><CalendarDays size={14} aria-hidden="true" /> Due <time dateTime={isoDate ? date : undefined}>{label}</time></span>
}

function Badges({ priority, status }) {
  if (!priority && !status) return null
  return <div className="aw-proj-badges">
    {status && <span>{readable(status)}</span>}
    {priority && <span data-priority={priority.toLowerCase()}>Priority: {readable(priority)}</span>}
  </div>
}

function ProjectCard({ record, compact = false }) {
  const description = record.description?.trim()
  const hasDescriptionDetails = compact && description?.length > 140
  const hasDetails = hasDescriptionDetails || record.start_date || record.id != null
  const hasCounts = Number.isInteger(record.requirement_count) || Number.isInteger(record.member_count)
  return <article className="aw-proj-card" data-compact={compact || undefined}>
    <div className="aw-proj-heading">
      <span className="aw-proj-icon"><FolderKanban size={18} aria-hidden="true" /></span>
      <div><h5>{record.name || (record.id != null ? `Project #${record.id}` : "Project")}</h5>
        {record.project_type && <p className="aw-proj-subtitle">{readable(record.project_type)}</p>}</div>
    </div>
    <Badges priority={record.priority} status={record.status} />
    {description && <p className={hasDescriptionDetails ? "aw-proj-snippet" : "aw-proj-description"}>{description}</p>}
    {(record.deadline || hasCounts) && <div className="aw-proj-meta">
      <DueDate date={record.deadline} />
      {Number.isInteger(record.requirement_count) && <span><ClipboardList size={14} aria-hidden="true" />
        {record.requirement_count} {record.requirement_count === 1 ? "requirement" : "requirements"}</span>}
      {Number.isInteger(record.member_count) && <span><Users size={14} aria-hidden="true" />
        {record.member_count} {record.member_count === 1 ? "team member" : "team members"}</span>}
    </div>}
    {hasDetails && <details className="aw-proj-details">
      <summary>Project details</summary>
      {hasDescriptionDetails && <p>{description}</p>}
      <dl>
        {record.id != null && <div><dt>Project ID</dt><dd>{record.id}</dd></div>}
        {record.start_date && <div><dt>Start date</dt><dd><time dateTime={record.start_date}>{record.start_date}</time></dd></div>}
      </dl>
    </details>}
  </article>
}

function RequirementCard({ record }) {
  const description = record.requirement ?? record.description
  const hasDetails = description?.length > 180
  return <article className="aw-proj-card" data-compact>
    <div className="aw-proj-heading">
      <span className="aw-proj-icon"><ClipboardList size={17} aria-hidden="true" /></span>
      <div><h5>{record.identifier ?? (record.id != null ? `Requirement #${record.id}` : "Requirement")}</h5>
        {record.project_id != null && <p className="aw-proj-subtitle">Project #{record.project_id}</p>}</div>
    </div>
    <Badges priority={record.priority} />
    {description && <p className={hasDetails ? "aw-proj-snippet" : "aw-proj-description"}>{description}</p>}
    {record.deadline && <div className="aw-proj-meta"><DueDate date={record.deadline} /></div>}
    <Tags label="Technical skills" values={record.required_skills} />
    <Tags label="Required roles" values={record.required_roles} />
    {hasDetails && <details className="aw-proj-details"><summary>Full requirement</summary><p>{description}</p></details>}
  </article>
}

function TeamCard({ record }) {
  return <article className="aw-proj-card" data-compact>
    <div className="aw-proj-heading">
      <span className="aw-proj-icon"><Users size={17} aria-hidden="true" /></span>
      <div><h5>{record.candidate_name || "Assigned team member"}</h5>
        {record.role && <p className="aw-proj-subtitle">{record.role}</p>}</div>
    </div>
    <Badges status={record.status} />
    {record.member_type && <p className="aw-proj-subtitle">{readable(record.member_type)}</p>}
  </article>
}

function PageRange({ view }) {
  if (!Number.isInteger(view.total)) return null
  const offset = view.offset ?? 0
  return <p className="aw-proj-page">{offset + 1}–{offset + view.rows.length} of {view.total}</p>
}

function CardList({ view, Card }) {
  return <><PageRange view={view} /><div className="aw-proj-grid">
    {view.rows.map((record, index) => <Card key={record.id ?? record.project_member_id ?? record.identifier ?? index}
      record={record} compact />)}
  </div></>
}

function Specification({ view, ResultTable }) {
  const spec = view.specification
  const requirements = list(spec.functional_requirements)
  const milestones = list(spec.milestones)
  return <div className="aw-project-showcase">
    {view.text && <p>{view.text}</p>}
    <ProjectCard record={spec} />
    {(labels(spec.required_skills).length > 0 || labels(spec.required_roles).length > 0 ||
      labels(spec.technology_stack?.choices).length > 0) && <section className="aw-proj-stack">
      <h5><Layers size={15} aria-hidden="true" /> Technical scope</h5>
      <Tags label="Required skills" values={spec.required_skills} />
      <Tags label="Required roles" values={spec.required_roles} />
      <Tags label="Technology choices" values={spec.technology_stack?.choices} />
    </section>}
    {requirements.length > 0 && <details className="aw-proj-details aw-proj-section">
      <summary>Functional requirements ({requirements.length})</summary>
      {requirements.length <= compactLimit ? <CardList view={{ rows: requirements }} Card={RequirementCard} />
        : <ResultTable view={{ title: "Functional requirements", rows: requirements, keys: ["identifier", "description", "priority"] }} />}
    </details>}
    {milestones.length > 0 && <details className="aw-proj-details aw-proj-section">
      <summary>Milestones ({milestones.length})</summary>
      <ResultTable view={{ title: "Milestones", rows: milestones,
        keys: ["name", "objective", "estimated_duration_weeks"] }} />
    </details>}
  </div>
}

export function ProjectShowcase({ view, ResultTable }) {
  if (view.kind === "specification" && view.specification) return <Specification view={view} ResultTable={ResultTable} />
  const Card = { project: ProjectCard, requirement: RequirementCard, team: TeamCard }[view.kind]
  if (!Card) return null
  if (view.rows && (!view.rows.length || (view.total ?? view.rows.length) > compactLimit)) {
    return <ResultTable view={view} />
  }
  return <div className="aw-project-showcase">
    {view.rows ? <CardList view={view} Card={Card} /> : view.record && <Card record={view.record} />}
  </div>
}
