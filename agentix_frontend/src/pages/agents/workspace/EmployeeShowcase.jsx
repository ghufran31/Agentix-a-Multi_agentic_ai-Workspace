import { Activity, BadgeCheck, Building2, ChevronDown, Clock3, GalleryVerticalEnd, UserRound } from "lucide-react"
import { readable } from "./richResults.js"
import "./employeeShowcase.css"

const present = value => typeof value === "number" && Number.isFinite(value) ||
  typeof value === "string" && Boolean(value.trim())

const joined = (...values) => values.filter(present).join(" · ")
const label = value => present(value) ? readable(String(value)) : null

function ShowcaseIcon({ icon: Icon }) {
  return <span className="aw-employee-emblem"><Icon size={19} aria-hidden="true" /></span>
}

function WorkforceFacts({ fields }) {
  const entries = fields.filter(([, value]) => present(value))
  if (!entries.length) return null
  return <dl className="aw-employee-facts">
    {entries.map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}
  </dl>
}

function WorkforceDetails({ fields }) {
  const entries = fields.filter(([, value]) => present(value))
  if (!entries.length) return null
  return <details className="aw-employee-details">
    <summary><ChevronDown size={15} aria-hidden="true" />More details</summary>
    <WorkforceFacts fields={entries} />
  </details>
}

function MetricTile({ icon: Icon, label: title, value, unit }) {
  if (!present(value)) return null
  return <div>
    <dt><Icon size={13} aria-hidden="true" />{title}</dt>
    <dd>{value}{unit && <span className="aw-employee-unit"> {unit}</span>}</dd>
  </div>
}

function ProfileCard({ record, skillsByEmployee }) {
  const fullName = [record.first_name, record.last_name].filter(present).join(" ")
  const identity = fullName || (present(record.employee_name) ? record.employee_name : null)
  const jobTitle = present(record.job_title) ? record.job_title : null
  const employeeId = record.employee_id ?? record.id
  const knownSkills = skillsByEmployee?.get(employeeId)
  const title = identity || jobTitle || (present(employeeId) ? `Employee #${employeeId}` : "Employee profile")
  const metadata = joined(identity ? jobTitle : null, record.department_name, record.employee_code)
  const availability = label(record.availability_status)
  const metrics = [record.experience_years, record.performance_score, record.current_workload].some(present)
  return <article className="aw-employee-card">
    <div className="aw-employee-heading">
      <ShowcaseIcon icon={UserRound} />
      <div className="aw-employee-identity">
        <h5>{title}</h5>
        {metadata && <p>{metadata}</p>}
      </div>
      {availability && <span className="aw-employee-availability" data-availability={record.availability_status}>{availability}</span>}
    </div>
    {metrics && <dl className="aw-employee-metrics">
      <MetricTile icon={Clock3} label="Experience" value={record.experience_years} unit="yrs" />
      <MetricTile icon={BadgeCheck} label="Performance score" value={record.performance_score} />
      <MetricTile icon={Activity} label="Current workload" value={record.current_workload} />
    </dl>}
    {knownSkills?.size > 0 && <ul className="aw-employee-skill-tags" aria-label="Verified skills">
      {[...knownSkills].map(skill => <li key={skill}>{skill}</li>)}
    </ul>}
    <WorkforceDetails fields={[
      ["Employee ID", employeeId], ["Employment status", label(record.employment_status)],
      ["Education", record.education], ["Completed projects", record.completed_projects],
      ["Previous project score", record.previous_project_score],
    ]} />
  </article>
}

function DepartmentCard({ record }) {
  const hasCount = present(record.employee_count)
  return <article className="aw-employee-card">
    <div className="aw-employee-heading">
      <ShowcaseIcon icon={Building2} />
      <div className="aw-employee-identity">
        <h5>{record.name || (present(record.id) ? `Department #${record.id}` : "Department")}</h5>
        {record.description && <p>{record.description}</p>}
      </div>
      {hasCount && <dl className="aw-employee-headcount"><div>
        <dt>Employees</dt><dd>{record.employee_count}</dd>
      </div></dl>}
    </div>
    <WorkforceDetails fields={[["Department ID", record.id]]} />
  </article>
}

function SkillAssignmentCard({ record }) {
  return <article className="aw-employee-card">
    <div className="aw-employee-heading">
      <ShowcaseIcon icon={GalleryVerticalEnd} />
      <div className="aw-employee-identity">
        <h5>{record.skill_name || "Skill assignment"}</h5>
        {record.employee_name && <p>{record.employee_name}</p>}
      </div>
    </div>
    <WorkforceFacts fields={[
      ["Proficiency", record.proficiency], ["Years of experience", record.years_experience],
    ]} />
  </article>
}

const cards = { employee: ProfileCard, profile: ProfileCard, department: DepartmentCard, skillAssignment: SkillAssignmentCard }

/** Return a card set from redacted result fields, or keep the existing table for larger result pages. */
export function EmployeeShowcase({ view, ResultTable, skillsByEmployee }) {
  const Card = cards[view.kind]
  if (!Card) return null
  if (!view.rows) return <Card record={view.record ?? Object.fromEntries(view.fields ?? [])} skillsByEmployee={skillsByEmployee} />
  if (!view.rows.length || view.rows.length > 5 || view.total > 5) return <ResultTable view={view} />

  const start = (view.offset ?? 0) + 1
  return <>
    {Number.isInteger(view.total) && <p className="aw-employee-range">{start}–{start + view.rows.length - 1} of {view.total} records</p>}
    <ul className="aw-employee-grid" aria-label={view.title}>
      {view.rows.map((row, index) => <li key={row.id ?? row.employee_id ?? index}><Card record={row} skillsByEmployee={skillsByEmployee} /></li>)}
    </ul>
  </>
}
