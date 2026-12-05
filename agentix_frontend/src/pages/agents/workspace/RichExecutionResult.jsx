import { conciseMutationTasks, entityChoiceCommand, matchingScoreText, responseView, readable, safeSourceUrl, scalarFields } from "./richResults.js"
import { WorkspaceMarkdown } from "./WorkspaceMarkdown"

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

function Rankings({ rows, total }) {
  if (!rows.length) return <p>No recommendations returned.</p>
  return <>{Number.isInteger(total) && <p>{rows.length} of {total} recommendations</p>}
    <ol className="aw-result-list">{rows.map((row, index) => {
      const score = row.model_score ?? row.score
      const numeric = score == null || score === "" ? null : Number(score)
      const bounded = Number.isFinite(numeric) && numeric >= 0 && numeric <= 1
      return <li key={row.id ?? row.employee_id ?? row.ai_agent_id ?? index}>
        <strong>{row.rank != null && `#${row.rank} · `}{row.employee_name ??
          (row.employee_id != null ? `Employee #${row.employee_id}` : `AI agent #${row.ai_agent_id ?? "—"}`)}</strong>
        {score != null && <p>{bounded && <meter min={0} max={1} value={numeric} aria-label="Matching score" />}
          Matching score {matchingScoreText(score)}</p>}
        <Facts fields={scalarFields(row, ["employee_code", "department_name", "job_title", "experience_years",
          "availability_status", "current_workload", "recommended_role", "status"])} />
        {row.matched_skills?.length > 0 && <p>Matched skills · {row.matched_skills.join(", ")}</p>}
        {row.missing_skills?.length > 0 && <p>Missing skills · {row.missing_skills.join(", ")}</p>}
        {(row.explanation || row.reason) && <p>{row.explanation || row.reason}</p>}
      </li>
    })}</ol>
  </>
}

function Evidence({ view }) {
  if (view.researchMarkdown) return <WorkspaceMarkdown content={view.researchMarkdown} />
  return <>
    {view.text && <p>{view.text}</p>}
    {view.findings?.length > 0 && <ul className="aw-result-bullets">{view.findings.map((item, i) => <li key={i}>{item}</li>)}</ul>}
    {view.sources?.length > 0 && <ul className="aw-result-bullets" aria-label="Web sources">{view.sources.map((source, i) => {
      const url = safeSourceUrl(source.url)
      return <li key={i}>{url ? <a href={url} target="_blank" rel="noreferrer">{source.title || url}</a> : source.title}</li>
    })}</ul>}
    {view.citations?.length > 0 && <ul className="aw-result-list" aria-label="Document citations">{view.citations.map((reference, i) =>
      <li key={i}><strong>{reference.title}{reference.page != null && ` · Page ${reference.page}`}</strong>
        {reference.quote && <blockquote>{reference.quote}</blockquote>}</li>)}</ul>}
    {!view.text && !view.findings?.length && !view.sources?.length && !view.citations?.length && <p>Open Agent Activity for details.</p>}
  </>
}

function ResultBody({ view, onSelectEntity }) {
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
  if (view.kind === "evidence") return <Evidence view={view} />
  if (view.kind === "employeeRanking") return <ResultTable view={view} />
  if (view.kind === "ranking") return <Rankings rows={view.rows} total={view.total} />
  if (view.kind === "specification" && view.specification) {
    const spec = view.specification
    return <>
      {view.text && <p>{view.text}</p>}
      <Facts fields={scalarFields(spec, ["name", "description", "project_type", "deadline"])} />
      {spec.functional_requirements?.length > 0 && <ResultTable view={{ title: "Functional requirements",
        rows: spec.functional_requirements, keys: ["identifier", "description", "priority"] }} />}
      {spec.milestones?.length > 0 && <ResultTable view={{ title: "Milestones", rows: spec.milestones,
        keys: ["name", "description", "duration_days"] }} />}
    </>
  }
  if (view.kind === "mail" && view.rows.length) return <ol className="aw-result-list">
    {view.rows.map((mail, i) => <li key={i}><strong>{mail.subject || "No subject"}</strong><p>{mail.sender}</p></li>)}
  </ol>
  if (view.rows) return <ResultTable view={view} />
  return <>{view.text && <p>{view.text}</p>}<Facts fields={view.fields} />
    {!view.text && !view.fields?.length && <p>Open Agent Activity for details.</p>}</>
}

export function RichExecutionResults({ tasks = [], onSelectEntity }) {
  const results = conciseMutationTasks(tasks)
  if (!results.length) return null
  return <div className="aw-rich-results" aria-label="Execution results">{results.map(task => {
    const view = responseView(task)
    return <section key={task.id} className="aw-rich-result">
      <header><h4>{view.title}</h4><span data-status={view.status}>
        {view.kind === "entityChoices" ? "Selection needed" : readable(view.status)}
      </span></header>
      <ResultBody view={view} onSelectEntity={onSelectEntity} />
    </section>
  })}</div>
}
