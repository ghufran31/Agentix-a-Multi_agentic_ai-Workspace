import { BookOpen, FolderKanban, Mail, Medal, Users } from "lucide-react"
import { conciseMutationTasks, entityChoiceCommand, responseView, readable, verifiedEmployeeSkills } from "./richResults.js"
import { ProjectShowcase } from "./ProjectShowcase"
import { EmployeeShowcase } from "./EmployeeShowcase"
import { MatchingShowcase } from "./MatchingShowcase"
import { EvidenceShowcase } from "./EvidenceShowcase"
import "./resultShowcase.css"

const projectKinds = new Set(["project", "requirement", "team"])
const employeeKinds = new Set(["employee", "profile", "department", "skillAssignment"])
const showcaseIcons = {
  project: FolderKanban, requirement: FolderKanban, team: FolderKanban, specification: FolderKanban,
  employee: Users, profile: Users, department: Users, skillAssignment: Users,
  ranking: Medal, evidence: BookOpen, mail: Mail,
}

function valueText(value) {
  return typeof value === "boolean" ? (value ? "Yes" : "No") : value
}

function Facts({ fields = [] }) {
  if (!fields.length) return null
  return <dl className="aw-result-facts">{fields.map(([key, value]) => (
    <div key={key}><dt>{readable(key)}</dt><dd>{valueText(value)}</dd></div>
  ))}</dl>
}

function ResultTable({ view }) {
  if (!view.rows.length) return <p>No records returned.</p>
  const columns = view.preserveColumns
    ? view.keys
    : view.keys.filter(key => view.rows.some(row => row[key] != null))
  const countKey = view.kind === "department" ? "employee_count" : view.kind === "skill" ? "assignment_count" : null
  const max = countKey ? Math.max(1, ...view.rows.map(row => Number(row[countKey]) || 0)) : 1
  return <>
    {Number.isInteger(view.total) && <p>{(view.offset ?? 0) + 1}–{(view.offset ?? 0) + view.rows.length} of {view.total}</p>}
    <div className="aw-result-table-scroll" tabIndex={0} aria-label={view.title}>
      <table className="aw-result-table">
        <thead><tr>{columns.map(key => <th key={key} scope="col">{readable(key)}</th>)}</tr></thead>
        <tbody>{view.rows.map((row, index) => <tr key={row.id ?? row.project_member_id ?? index}>
          {columns.map(key => <td key={key}>{key === countKey && Number.isFinite(row[key]) &&
            <meter min={0} max={max} value={row[key]} aria-label={readable(key)} />}{valueText(row[key]) ?? "—"}</td>)}
        </tr>)}</tbody>
      </table>
    </div>
  </>
}

function ResultBody({ view, onSelectEntity, skillsByEmployee }) {
  if (view.status !== "completed") return <p>{view.text || readable(view.status ?? "unavailable")}</p>
  if (view.kind === "mutationConfirmation") return <p>{view.text}</p>
  if (view.kind === "entityChoices") return <ul className="aw-result-list">{view.rows.map(row =>
    <li key={row.id}>
      <strong>{row.label} · #{row.id}</strong>
      {row.detail && <p>{row.detail}</p>}
      {onSelectEntity && <button type="button" className="aw-history-entry"
        aria-label={`Select ${row.label} #${row.id}`}
        onClick={() => onSelectEntity(entityChoiceCommand(row.id, view.token))}>Select record</button>}
    </li>
  )}</ul>
  if (view.kind === "count") return <Facts fields={[[ "total", view.total ]]} />
  if (view.kind === "evidence" || view.kind === "mail") return <EvidenceShowcase view={view} />
  if (view.kind === "ranking") return <MatchingShowcase view={view} ResultTable={ResultTable} />
  const isRead = /\.(?:get|list)_/.test(view.capability)
  if ((isRead && projectKinds.has(view.kind) && (view.record || view.rows)) || (view.kind === "specification" && view.specification)) {
    return <ProjectShowcase view={view} ResultTable={ResultTable} />
  }
  if (isRead && employeeKinds.has(view.kind) && (view.record || view.rows)) {
    return <EmployeeShowcase view={view} ResultTable={ResultTable} skillsByEmployee={skillsByEmployee} />
  }
  if (view.rows) return <ResultTable view={view} />
  return <>{view.text && <p>{view.text}</p>}<Facts fields={view.fields} />
    {!view.text && !view.fields?.length && <p>Open Agent Activity for details.</p>}</>
}

export function RichExecutionResults({ tasks = [], onSelectEntity }) {
  const results = conciseMutationTasks(tasks)
  if (!results.length) return null
  const skillsByEmployee = verifiedEmployeeSkills(results)
  return <div className="aw-rich-results" aria-label="Execution results">{results.map(task => {
    const view = responseView(task)
    const Icon = showcaseIcons[view.kind]
    return <section key={task.id} className="aw-rich-result">
      <header className="aw-showcase-header"><h4>{Icon && <Icon size={16} aria-hidden="true" />}{view.title}</h4><span data-status={view.status}>
        {view.kind === "entityChoices" ? "Selection needed" : readable(view.status)}
      </span></header>
      <ResultBody view={view} onSelectEntity={onSelectEntity} skillsByEmployee={skillsByEmployee} />
    </section>
  })}</div>
}
