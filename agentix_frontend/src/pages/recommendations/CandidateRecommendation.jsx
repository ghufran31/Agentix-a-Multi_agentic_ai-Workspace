import { useEmployeeProfile } from "@/api/workforce"

const secondary = "rounded-full border border-border px-3 py-1.5 text-xs font-semibold transition hover:bg-muted focus-visible:ring-2 focus-visible:ring-blue-500 disabled:opacity-50"

function EmployeeAvailability({ employeeId }) {
  const profile = useEmployeeProfile(employeeId)
  if (profile.isPending) return "Checking availability…"
  if (profile.error?.response?.status === 404 || !profile.data?.availability_status) {
    return profile.isError && profile.error?.response?.status !== 404
      ? "Unable to load availability"
      : "Availability not recorded"
  }
  return profile.data.availability_status.replaceAll("_", " ")
}

export function CandidateRecommendation({ record, employee, agent, matchedSkills, canWrite,
  assigned, canAssign, busy, onEdit, onDelete, onAssign }) {
  const candidate = employee
    ? `${employee.first_name} ${employee.last_name}`.trim()
    : agent?.name ?? "Candidate details unavailable"

  return (
    <li className="rounded-3xl border border-border bg-card p-5 shadow-sm sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 gap-3">
          <span className="grid h-10 min-w-10 shrink-0 place-items-center rounded-2xl bg-blue-500/10 px-2 text-sm font-semibold text-blue-700 dark:text-blue-300">
            #{record.rank}
          </span>
          <div className="min-w-0">
            <h3 className="break-words text-lg font-semibold tracking-tight">{candidate}</h3>
            <p className="text-sm text-muted-foreground">
              {record.recommended_role || (record.employee != null ? "Employee candidate" : "AI agent candidate")}
            </p>
          </div>
        </div>
        <div className="min-w-24 text-right">
          <div className="text-base font-semibold tabular-nums">{record.score}</div>
          <p className="text-xs text-muted-foreground">Stored score</p>
        </div>
      </div>

      {record.reason && <p className="mt-4 whitespace-pre-wrap break-words text-sm leading-relaxed">{record.reason}</p>}
      <dl className="mt-4 flex flex-wrap gap-5 border-t border-border pt-4 text-sm">
        <div>
          <dt className="text-xs text-muted-foreground">Recommendation status</dt>
          <dd className="mt-0.5 font-medium">{record.status || "Not recorded"}</dd>
        </div>
        {employee && (
          <div>
            <dt className="text-xs text-muted-foreground">Current availability</dt>
            <dd className="mt-0.5 font-medium capitalize"><EmployeeAvailability employeeId={employee.id} /></dd>
          </div>
        )}
        {employee && matchedSkills != null && (
          <div>
            <dt className="text-xs text-muted-foreground">Current requirement overlap</dt>
            <dd className="mt-1 flex flex-wrap gap-1.5">
              {matchedSkills.length
                ? matchedSkills.map((skill) => <span key={skill} className="rounded-full bg-muted px-2.5 py-1 text-xs font-medium">{skill}</span>)
                : <span className="text-sm text-muted-foreground">No matching skills recorded</span>}
            </dd>
          </div>
        )}
      </dl>

      {canWrite && (
        <div className="mt-5 flex flex-wrap items-center gap-2">
          <button type="button" className={secondary} disabled={busy} onClick={onEdit}
            aria-label={`Edit recommendation for ${candidate}`}>Edit</button>
          <button type="button" className={secondary} disabled={busy} onClick={onDelete}
            aria-label={`Delete recommendation for ${candidate}`}>Delete</button>
          <button type="button" className={`${secondary} border-blue-500/30 text-blue-700 dark:text-blue-300`}
            disabled={busy || assigned || !canAssign || !(employee || agent)} onClick={onAssign}>
            {assigned ? "Already assigned" : "Assign to project"}
          </button>
        </div>
      )}
    </li>
  )
}
