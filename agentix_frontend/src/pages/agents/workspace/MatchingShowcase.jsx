import { Activity, ChevronDown, ListChecks, Target } from "lucide-react"
import { matchingScoreText, readable, scalarFields } from "./richResults.js"
import "./matchingShowcase.css"

const comparisonKeys = [
  "rank", "candidate", "matching_score", "availability", "current_workload",
  "experience_years", "matched_skills", "missing_skills",
]

const detailKeys = ["employee_code", "department_name", "job_title", "recommended_role", "status"]
const skills = (value) => Array.isArray(value) ? value.filter(skill => typeof skill === "string" && skill.trim()) : []
const present = (value) => value != null && value !== ""

function candidateName(row) {
  if (row.employee_name) return row.employee_name
  if (row.employee_id != null) return `Employee #${row.employee_id}`
  if (row.ai_agent_id != null) return `AI agent #${row.ai_agent_id}`
  return "Candidate"
}

function SkillCoverage({ label, values, gap = false }) {
  if (!values.length) return null
  return <div className="aw-match-skill-group" data-gap={gap || undefined}>
    <h6>{label}</h6>
    <ul aria-label={label}>{values.map((skill, index) => <li key={`${skill}-${index}`}>{skill}</li>)}</ul>
  </div>
}

function CandidateCard({ row }) {
  const score = row.model_score ?? row.score
  const scoreText = matchingScoreText(score)
  const numeric = present(score) ? Number(score) : null
  const boundedScore = Number.isFinite(numeric) && numeric >= 0 && numeric <= 1
  const facts = scalarFields(row, detailKeys)
  const explanation = row.explanation || row.reason
  const matched = skills(row.matched_skills)
  const missing = skills(row.missing_skills)
  const availability = present(row.availability_status) ? readable(row.availability_status) : null
  const hasWorkload = present(row.current_workload)
  const hasExperience = present(row.experience_years)

  return <li className="aw-match-candidate">
    <div className="aw-match-candidate-head">
      {row.rank != null && <span className="aw-match-rank" aria-label={`Rank ${row.rank}`}>#{row.rank}</span>}
      <h5>{candidateName(row)}</h5>
      {availability && <span className="aw-match-availability">{availability}</span>}
    </div>
    {(scoreText || hasWorkload || hasExperience) && <dl className="aw-match-measures">
      {scoreText && <div className="aw-match-score">
        <dt><Target size={13} aria-hidden="true" /> Matching score</dt>
        <dd>{scoreText}{boundedScore && <meter min={0} max={1} value={numeric} aria-label="Matching score" />}</dd>
      </div>}
      {hasWorkload && <div>
        <dt><Activity size={13} aria-hidden="true" /> Recorded workload</dt>
        <dd>{row.current_workload}</dd>
      </div>}
      {hasExperience && <div><dt>Experience</dt><dd>{row.experience_years} years</dd></div>}
    </dl>}
    {(matched.length > 0 || missing.length > 0) && <div className="aw-match-coverage">
      <SkillCoverage label="Matched skills" values={matched} />
      <SkillCoverage label="Missing skills" values={missing} gap />
    </div>}
    {(explanation || facts.length > 0) && <details className="aw-match-details">
      <summary>Candidate details <ChevronDown size={14} aria-hidden="true" /></summary>
      {explanation && <p>{explanation}</p>}
      {facts.length > 0 && <dl className="aw-result-facts">{facts.map(([key, value]) =>
        <div key={key}><dt>{readable(key)}</dt><dd>{value}</dd></div>)}</dl>}
    </details>}
  </li>
}

export function MatchingShowcase({ view, ResultTable }) {
  const rows = Array.isArray(view.rows) ? view.rows : []
  if (!rows.length) return <p>No recommendations returned.</p>

  const tableRows = rows.map(row => ({
    rank: row.rank, candidate: candidateName(row),
    matching_score: matchingScoreText(row.model_score ?? row.score) || undefined,
    availability: present(row.availability_status) ? readable(row.availability_status) : undefined,
    current_workload: row.current_workload, experience_years: row.experience_years,
    matched_skills: skills(row.matched_skills).join(", ") || undefined,
    missing_skills: skills(row.missing_skills).join(", ") || undefined,
  }))
  const table = ResultTable && <ResultTable view={{
    title: "Candidate comparison", kind: "ranking", rows: tableRows, keys: comparisonKeys,
    total: view.total, offset: view.offset,
  }} />
  const cards = <ol className="aw-match-grid" aria-label="Ranked recommendations">
    {rows.map((row, index) => <CandidateCard key={row.id ?? row.employee_id ??
      (row.ai_agent_id == null ? index : `agent-${row.ai_agent_id}`)} row={row} />)}
  </ol>
  const tableFirst = rows.length > 8 && Boolean(table)
  const offset = Number.isInteger(view.offset) ? view.offset : 0

  return <div className="aw-match-showcase">
    {Number.isInteger(view.total) && !tableFirst && <p className="aw-match-count">
      <ListChecks size={14} aria-hidden="true" /> {offset > 0
        ? `${offset + 1}–${offset + rows.length} of ${view.total} recommendations`
        : `${rows.length} of ${view.total} recommendations`}
    </p>}
    {tableFirst ? table : cards}
    {table && rows.length > 1 && <details className="aw-match-details aw-match-compare">
      <summary>{tableFirst ? "View candidate cards" : "Compare candidates"} <ChevronDown size={14} aria-hidden="true" /></summary>
      {tableFirst ? cards : table}
    </details>}
  </div>
}
