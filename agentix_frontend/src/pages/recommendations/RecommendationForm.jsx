import { useState } from "react"
import { Dialog } from "@/components/ui/Dialog"
import { getApiErrorMessage } from "@/lib/apiError"

const field = "min-h-11 w-full rounded-xl border border-border bg-background px-3 text-sm outline-none transition focus-visible:border-blue-500 focus-visible:ring-2 focus-visible:ring-blue-500/20 disabled:opacity-60"

export function RecommendationForm({ record, projectId, employees, agents, mutation, onClose }) {
  const [target, setTarget] = useState(record?.employee != null
    ? `employee:${record.employee}`
    : record?.ai_agent != null ? `ai_agent:${record.ai_agent}` : "")
  const [error, setError] = useState("")
  const pending = mutation.isPending

  async function submit(event) {
    event.preventDefault()
    setError("")
    const values = new FormData(event.currentTarget)
    const [kind, id] = target.split(":")
    const score = values.get("score").trim()
    if (!/^-?\d{1,3}(?:\.\d{1,5})?$/.test(score)) {
      setError("Enter a score with up to three whole-number digits and five decimal places.")
      return
    }
    const payload = {
      employee: kind === "employee" ? Number(id) : null,
      ai_agent: kind === "ai_agent" ? Number(id) : null,
      score,
      rank: Number(values.get("rank")),
      recommended_role: values.get("recommended_role").trim() || null,
      reason: values.get("reason").trim() || null,
      status: values.get("status").trim() || "pending",
    }
    try {
      await mutation.mutateAsync(record ? { id: record.id, ...payload } : { project: projectId, ...payload })
      onClose(true)
    } catch (failure) {
      setError(getApiErrorMessage(failure, "Could not save the recommendation."))
    }
  }

  return (
    <Dialog open onClose={pending ? undefined : () => onClose(false)}
      className="max-h-[90dvh] max-w-xl overflow-auto rounded-3xl">
      <h2 className="text-xl font-semibold tracking-tight">{record ? "Edit recommendation" : "Add recommendation"}</h2>
      <p className="mt-1 text-sm text-muted-foreground">Save a candidate and score for this project.</p>
      <form className="mt-5 space-y-4" onSubmit={submit} aria-busy={pending}>
        <label className="block space-y-1.5 text-sm font-medium">
          <span>Candidate</span>
          <select value={target} onChange={(event) => setTarget(event.target.value)} className={field} required disabled={pending}>
            <option value="">Select a candidate</option>
            <optgroup label="Employees">
              {employees.map((employee) => (
                <option key={employee.id} value={`employee:${employee.id}`}>
                  {employee.first_name} {employee.last_name} · {employee.employee_code}
                </option>
              ))}
            </optgroup>
            <optgroup label="AI agents">
              {agents.map((agent) => <option key={agent.id} value={`ai_agent:${agent.id}`}>{agent.name}</option>)}
            </optgroup>
          </select>
        </label>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="space-y-1.5 text-sm font-medium">
            <span>Rank</span>
            <input name="rank" type="number" step="1" min="-2147483648" max="2147483647" required
              defaultValue={record?.rank ?? ""} disabled={pending} className={field} />
          </label>
          <label className="space-y-1.5 text-sm font-medium">
            <span>Score</span>
            <input name="score" type="text" inputMode="decimal" maxLength={10}
              required defaultValue={record?.score ?? ""} disabled={pending} className={field} />
          </label>
          <label className="space-y-1.5 text-sm font-medium">
            <span>Recommended role</span>
            <input name="recommended_role" maxLength={150} defaultValue={record?.recommended_role ?? ""}
              disabled={pending} className={field} />
          </label>
          <label className="space-y-1.5 text-sm font-medium">
            <span>Status</span>
            <input name="status" maxLength={50} defaultValue={record?.status ?? "pending"}
              disabled={pending} className={field} />
          </label>
        </div>
        <label className="block space-y-1.5 text-sm font-medium">
          <span>Reason</span>
          <textarea name="reason" rows={3} defaultValue={record?.reason ?? ""} disabled={pending}
            className={`${field} resize-y py-2`} />
        </label>
        {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
        <div className="flex flex-wrap justify-end gap-2">
          <button type="button" disabled={pending} onClick={() => onClose(false)} className="rounded-full border px-4 py-2 text-sm font-medium">Cancel</button>
          <button type="submit" disabled={pending} className="rounded-full bg-blue-600 px-5 py-2 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:opacity-50">
            {pending ? "Saving…" : "Save recommendation"}
          </button>
        </div>
      </form>
    </Dialog>
  )
}
