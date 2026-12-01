import { useId, useState } from "react"
import { getApiErrorMessage } from "@/lib/apiError"
import { PROJECT_STATUSES, PRIORITIES } from "@/lib/constants"

function requestError(error, fallback) {
  const response = error?.response
  if (!response) return error?.message || fallback
  if (response.status >= 500 || typeof response.data !== "object") return fallback
  return getApiErrorMessage(error, fallback)
}

export const surface = "rounded-3xl border border-black/5 bg-white p-5 shadow-sm dark:border-white/10 dark:bg-neutral-900 sm:p-7"
export const primary = "inline-flex min-h-10 items-center justify-center rounded-full bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 disabled:opacity-50"
export const secondary = "inline-flex min-h-10 items-center justify-center rounded-full border border-black/10 px-4 py-2 text-sm font-medium transition hover:bg-black/5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 disabled:opacity-50 dark:border-white/20 dark:hover:bg-white/10"
export const field = "mt-1 w-full min-w-0 rounded-xl border border-black/10 bg-neutral-50 px-3 py-2.5 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600 dark:border-white/15 dark:bg-neutral-950"
export const muted = "text-sm text-neutral-600 dark:text-neutral-400"
export const title = "text-3xl font-semibold tracking-tight text-neutral-950 dark:text-white sm:text-4xl"

export function TextField({ label, multiline = false, options, ...props }) {
  const id = useId()
  return (
    <label className="block min-w-0 text-sm font-medium">
      {label}
      {multiline ? <textarea {...props} rows={3} className={field} /> :
        <input {...props} list={options ? id : undefined} className={field} />}
      {options && <datalist id={id}>{options.map((option) => <option key={option} value={option} />)}</datalist>}
    </label>
  )
}

export function QueryState({ query, label }) {
  if (query.isError) return (
    <div role="alert" className="space-y-3">
      <p>{requestError(query.error, `Unable to load ${label}.`)}</p>
      <button className={secondary} onClick={() => query.refetch()}>Try again</button>
    </div>
  )
  return <p role="status" className={muted}>Loading {label}…</p>
}

export function ActionForm({ heading, onSave, onCancel, children, submitLabel }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  async function submit(event) {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setError("")
    try {
      await onSave()
    } catch (failure) {
      setError(requestError(failure, "Could not save changes."))
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className={surface} aria-label={heading}>
      <h2 className="mb-5 text-lg font-semibold">{heading}</h2>
      <form onSubmit={submit} className="space-y-4">
        <fieldset disabled={busy} className="space-y-4">{children}</fieldset>
        {error && <p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}
        <div className="flex flex-wrap gap-2">
          <button type="submit" className={primary} disabled={busy}>{busy ? "Saving…" : submitLabel}</button>
          <button type="button" className={secondary} onClick={onCancel} disabled={busy}>Cancel</button>
        </div>
      </form>
    </section>
  )
}

export function ProjectForm({ project, companyId, onSave, onCancel }) {
  const [values, setValues] = useState({
    name: project?.name ?? "",
    description: project?.description ?? "",
    status: project?.status ?? "draft",
    priority: project?.priority ?? "medium",
    start_date: project?.start_date ?? "",
    deadline: project?.deadline ?? "",
  })
  const input = (key) => ({
    value: values[key],
    onChange: (event) => setValues((current) => ({ ...current, [key]: event.target.value })),
  })

  async function save() {
    const name = values.name.trim()
    if (!name) throw new Error("Enter a project name.")
    const payload = {
      name,
      description: values.description.trim() || null,
      status: values.status.trim(),
      priority: values.priority.trim(),
      start_date: values.start_date || null,
      deadline: values.deadline || null,
    }
    if (!payload.status || !payload.priority) throw new Error("Enter a status and priority.")
    await onSave(project ? { id: project.id, ...payload } : { company: companyId, ...payload })
  }

  return (
    <ActionForm heading={project ? "Edit project" : "New project"} submitLabel={project ? "Save changes" : "Create project"}
      onSave={save} onCancel={onCancel}>
      <TextField label="Project name" required maxLength={255} {...input("name")} />
      <TextField label="Description" multiline {...input("description")} />
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Status" required maxLength={50} options={PROJECT_STATUSES} {...input("status")} />
        <TextField label="Priority" required maxLength={50} options={PRIORITIES} {...input("priority")} />
        <TextField label="Start date" type="date" {...input("start_date")} />
        <TextField label="Deadline" type="date" {...input("deadline")} />
      </div>
    </ActionForm>
  )
}

export function DeletePanel({ heading, description, action, onCancel, onDelete }) {
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  async function confirm() {
    if (busy) return
    setError("")
    setBusy(true)
    try {
      await onDelete()
    } catch (failure) {
      setError(requestError(failure, "Could not delete the record."))
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className={surface} aria-label={heading}>
      <h2 className="text-lg font-semibold">{heading}</h2>
      <p className={`mt-1 ${muted}`}>{description}</p>
      {error && <p role="alert" className="mt-2 text-sm text-red-700 dark:text-red-300">{error}</p>}
      <div className="mt-4 flex flex-wrap gap-2">
        <button type="button" disabled={busy} className={`${primary} bg-red-700 hover:bg-red-800`} onClick={confirm}>
          {busy ? "Deleting…" : action}
        </button>
        <button type="button" className={secondary} onClick={onCancel} disabled={busy}>Cancel</button>
      </div>
    </section>
  )
}
