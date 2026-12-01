import { useMemo, useState } from "react"
import { useNavigate } from "react-router-dom"
import { Bot, Plus, Search, Sparkles, Users } from "lucide-react"
import { toast } from "sonner"

import { useAgents, useCreateAgent, useDeleteAgent, useUpdateAgent } from "@/api/agents"
import { useActiveCompany } from "@/api/companies"
import { Button } from "@/components/ui/Button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card"
import { Dialog, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/Dialog"
import { Input } from "@/components/ui/Input"
import { AGENT_STATUSES, AGENT_STATUS_LABELS, WRITER_ROLES } from "@/lib/constants"
import { formatDate } from "@/lib/utils"
import { getApiErrorMessage } from "@/lib/apiError"
import { buildAgentPayload, filterAgents } from "./agentManagement"

const fieldClass = "mt-1.5 w-full rounded-xl border border-input bg-background px-3 py-2.5 text-sm text-foreground shadow-sm outline-none transition focus-visible:ring-2 focus-visible:ring-ring"
const badgeTones = {
  active: "border-emerald-500/20 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  paused: "border-amber-500/20 bg-amber-500/10 text-amber-700 dark:text-amber-300",
  inactive: "border-slate-500/20 bg-slate-500/10 text-slate-600 dark:text-slate-300",
}

function statusLabel(status) {
  return AGENT_STATUS_LABELS[status] ?? status.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function StatusBadge({ status }) {
  const value = status || "unknown"
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-semibold ${badgeTones[value] ?? badgeTones.inactive}`}>
      {statusLabel(value)}
    </span>
  )
}

function AgentForm({ agent, company, onClose, onSave }) {
  const [values, setValues] = useState({
    name: agent?.name ?? "",
    agent_type: agent?.agent_type ?? "",
    description: agent?.description ?? "",
    capabilities: agent?.capabilities ?? "",
    status: agent?.status ?? "active",
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  function change(event) {
    setValues((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  async function submit(event) {
    event.preventDefault()
    if (busy) return
    setError("")

    let payload
    try {
      payload = buildAgentPayload(values, company.id)
    } catch (validationError) {
      setError(validationError.message)
      return
    }

    setBusy(true)
    try {
      await onSave(payload)
    } catch (saveError) {
      setError(getApiErrorMessage(saveError, "The agent could not be saved."))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open onClose={() => !busy && onClose()} className="max-w-2xl rounded-3xl p-6 sm:p-8">
      <DialogHeader>
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-blue-600 dark:text-blue-300">
          Company agent directory
        </p>
        <DialogTitle className="text-2xl">{agent ? "Edit agent" : "Create an agent record"}</DialogTitle>
        <DialogDescription>
          Manage metadata only. This record does not run tasks or connect to external services.
        </DialogDescription>
      </DialogHeader>

      <form onSubmit={submit} className="space-y-5">
        <div className="rounded-2xl border border-border/70 bg-muted/40 px-4 py-3">
          <p className="text-xs font-medium text-muted-foreground">Company</p>
          <p className="mt-1 font-semibold">{company.name}</p>
        </div>

        <fieldset disabled={busy} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm font-medium">
              Agent name <span className="text-destructive">*</span>
              <Input name="name" value={values.name} onChange={change} maxLength={150} required
                autoFocus placeholder="e.g. Research Assistant" className="mt-1.5 rounded-xl" />
            </label>
            <label className="block text-sm font-medium">
              Agent type
              <Input name="agent_type" value={values.agent_type} onChange={change} maxLength={100}
                placeholder="e.g. analyst" className="mt-1.5 rounded-xl" />
            </label>
          </div>

          <label className="block text-sm font-medium">
            Status <span className="text-destructive">*</span>
            <Input name="status" value={values.status} onChange={change} maxLength={50} required
              list="agent-status-options" placeholder="active" className="mt-1.5 rounded-xl" />
            <datalist id="agent-status-options">
              {AGENT_STATUSES.map((status) => <option key={status} value={status} />)}
            </datalist>
            <span className="mt-1 block text-xs font-normal text-muted-foreground">
              Choose a suggested status or enter another value up to 50 characters.
            </span>
          </label>

          <label className="block text-sm font-medium">
            Description
            <textarea name="description" value={values.description} onChange={change} rows={3}
              className={fieldClass} placeholder="What this agent record represents" />
          </label>

          <label className="block text-sm font-medium">
            Capabilities
            <textarea name="capabilities" value={values.capabilities} onChange={change} rows={3}
              className={fieldClass} placeholder="Describe metadata about its capabilities" />
            <span className="mt-1 block text-xs font-normal text-muted-foreground">
              Informational only; this does not enable tools or autonomous execution.
            </span>
          </label>
        </fieldset>

        {error && <p role="alert" className="rounded-xl border border-destructive/20 bg-destructive/5 px-4 py-3 text-sm text-destructive">{error}</p>}

        <DialogFooter>
          <Button type="button" variant="outline" onClick={onClose} disabled={busy}>Cancel</Button>
          <Button type="submit" disabled={busy}>
            {busy ? "Saving…" : agent ? "Save changes" : "Create agent"}
          </Button>
        </DialogFooter>
      </form>
    </Dialog>
  )
}

function DeleteAgentDialog({ agent, mutation, onClose }) {
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  async function remove() {
    if (busy) return
    setBusy(true)
    setError("")
    try {
      await mutation.mutateAsync(agent.id)
      toast.success("Agent record deleted")
      onClose()
    } catch (deleteError) {
      setError(getApiErrorMessage(deleteError, "The agent could not be deleted."))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open onClose={() => !busy && onClose()} className="max-w-lg rounded-3xl p-6">
      <DialogHeader>
        <DialogTitle>Delete {agent.name}?</DialogTitle>
        <DialogDescription>
          This permanently removes the agent record. Any project team assignments and saved recommendations linked to it will also be removed.
        </DialogDescription>
      </DialogHeader>
      {error && <p role="alert" className="mb-4 rounded-xl border border-destructive/20 bg-destructive/5 px-4 py-3 text-sm text-destructive">{error}</p>}
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose} disabled={busy}>Cancel</Button>
        <Button type="button" variant="destructive" onClick={remove} disabled={busy}>
          {busy ? "Deleting…" : "Delete agent"}
        </Button>
      </DialogFooter>
    </Dialog>
  )
}

function AgentCard({ agent, canWrite, onEdit, onDelete }) {
  return (
    <Card className="group flex h-full flex-col overflow-hidden rounded-3xl border-border/70 bg-card shadow-sm transition duration-200 hover:-translate-y-0.5 hover:border-blue-500/30 hover:shadow-lg hover:shadow-blue-950/5">
      <CardHeader className="pb-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-blue-500/10 text-blue-700 dark:text-blue-300">
            <Bot className="h-5 w-5" aria-hidden="true" />
          </div>
          <StatusBadge status={agent.status} />
        </div>
        <CardTitle className="break-words pt-3">{agent.name}</CardTitle>
        <CardDescription>{agent.agent_type || "Agent type not specified"}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-1 flex-col">
        <p className="min-h-10 whitespace-pre-wrap break-words text-sm leading-6 text-muted-foreground">
          {agent.description || "No description provided."}
        </p>
        {agent.capabilities && (
          <div className="mt-4 rounded-2xl bg-muted/45 p-4">
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">Capabilities</p>
            <p className="mt-1 whitespace-pre-wrap break-words text-sm">{agent.capabilities}</p>
          </div>
        )}
        <div className="mt-auto flex flex-wrap items-center justify-between gap-3 border-t border-border/70 pt-4 text-xs text-muted-foreground">
          <span>Added {formatDate(agent.created_at)}</span>
          {canWrite && (
            <div className="flex gap-2">
              <Button type="button" variant="outline" size="sm" aria-label={`Edit ${agent.name}`} onClick={() => onEdit(agent)}>Edit</Button>
              <Button type="button" variant="ghost" size="sm" aria-label={`Delete ${agent.name}`}
                className="text-destructive hover:bg-destructive/10 hover:text-destructive" onClick={() => onDelete(agent)}>
                Delete
              </Button>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  )
}

function StatCard({ icon: Icon, label, value, tone }) {
  return (
    <Card className="rounded-2xl border-border/70 bg-card/80 shadow-sm">
      <CardContent className="flex items-center justify-between gap-4 p-4">
        <div>
          <p className="text-xs font-medium text-muted-foreground">{label}</p>
          <p className="mt-1 text-2xl font-semibold tracking-tight">{value}</p>
        </div>
        <div className={`flex h-10 w-10 items-center justify-center rounded-2xl ${tone}`}>
          <Icon className="h-5 w-5" aria-hidden="true" />
        </div>
      </CardContent>
    </Card>
  )
}

export function AgentManagementPage() {
  const navigate = useNavigate()
  const active = useActiveCompany()
  const agentsQuery = useAgents()
  const create = useCreateAgent()
  const update = useUpdateAgent()
  const remove = useDeleteAgent()
  const [search, setSearch] = useState("")
  const [statusFilter, setStatusFilter] = useState("all")
  const [editor, setEditor] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const companyId = active.company?.id
  const canWrite = active.membershipQuery.isSuccess
    && WRITER_ROLES.includes(active.membership?.role)

  const companyAgents = useMemo(() => (agentsQuery.data ?? [])
    .filter((agent) => String(agent.company) === String(companyId))
    .sort((left, right) => left.name.localeCompare(right.name)), [agentsQuery.data, companyId])
  const visibleAgents = useMemo(() => filterAgents(companyAgents, {
    companyId,
    search,
    status: statusFilter,
  }), [companyAgents, companyId, search, statusFilter])
  const statuses = useMemo(() => [...new Set([
    ...AGENT_STATUSES,
    ...companyAgents.map((agent) => agent.status).filter(Boolean),
  ])].sort((left, right) => {
    const leftIndex = AGENT_STATUSES.indexOf(left)
    const rightIndex = AGENT_STATUSES.indexOf(right)
    if (leftIndex >= 0 && rightIndex >= 0) return leftIndex - rightIndex
    if (leftIndex >= 0) return -1
    if (rightIndex >= 0) return 1
    return left.localeCompare(right)
  }), [companyAgents])
  const activeCount = companyAgents.filter((agent) => agent.status === "active").length
  const pausedCount = companyAgents.filter((agent) => agent.status === "paused").length

  async function saveAgent(payload) {
    if (editor.agent) {
      await update.mutateAsync({ id: editor.agent.id, ...payload })
      toast.success("Agent record updated")
    } else {
      await create.mutateAsync(payload)
      toast.success("Agent record created")
    }
    setEditor(null)
  }

  if (active.isPending) {
    return <div className="mx-auto max-w-7xl py-10 text-sm text-muted-foreground" role="status">Loading your companies…</div>
  }

  if (active.isError) {
    return (
      <div className="mx-auto max-w-3xl rounded-3xl border border-destructive/20 bg-card p-6" role="alert">
        <h1 className="text-xl font-semibold">AI agents could not be loaded</h1>
        <p className="mt-2 text-sm text-muted-foreground">{getApiErrorMessage(active.error, "Your company list is unavailable.")}</p>
        <Button className="mt-4" variant="outline" onClick={() => active.refetch()}>Try again</Button>
      </div>
    )
  }

  if (!active.company) {
    return (
      <div className="mx-auto max-w-3xl rounded-3xl border border-border/70 bg-card p-8 text-center shadow-sm">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-500/10 text-blue-700 dark:text-blue-300">
          <Bot className="h-6 w-6" aria-hidden="true" />
        </div>
        <h1 className="mt-4 text-2xl font-semibold tracking-tight">Choose a company first</h1>
        <p className="mt-2 text-sm text-muted-foreground">AI agent records belong to a company. Create or join one to manage its agent directory.</p>
        <Button className="mt-5" variant="outline" onClick={() => navigate("/company")}>Open Company Management</Button>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6 pb-10">
      <section className="relative overflow-hidden rounded-[2rem] border border-blue-900/10 bg-gradient-to-br from-white via-blue-50 to-indigo-100 p-6 shadow-sm dark:border-white/10 dark:from-neutral-900 dark:via-slate-900 dark:to-indigo-950 sm:p-8">
        <div className="pointer-events-none absolute -right-12 -top-20 h-64 w-64 rounded-full bg-blue-400/10 blur-3xl" />
        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-blue-700 dark:text-blue-300">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" /> Manual Workspace
            </p>
            <h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950 dark:text-white sm:text-4xl">AI agent directory</h1>
            <p className="mt-3 max-w-xl text-sm leading-6 text-slate-600 dark:text-slate-300">
              Manage company-scoped agent profiles and metadata. These records do not run workflows, use tools, or store provider credentials.
            </p>
          </div>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <label className="block min-w-52 text-sm font-medium text-foreground">
              Active company
              <select className={fieldClass} value={companyId} onChange={(event) => {
                const company = active.companies.find((item) => String(item.id) === event.target.value)
                active.setActiveCompany(company)
                setStatusFilter("all")
                setSearch("")
              }}>
                {active.companies.map((company) => <option key={company.id} value={company.id}>{company.name}</option>)}
              </select>
            </label>
            {canWrite && (
              <Button onClick={() => setEditor({ agent: null })} className="h-11 rounded-xl px-5 shadow-md shadow-blue-600/15">
                <Plus className="h-4 w-4" aria-hidden="true" /> New agent
              </Button>
            )}
          </div>
        </div>
      </section>

      {active.membershipQuery.isError && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-500/25 bg-amber-500/5 px-4 py-3 text-sm" role="alert">
          <span>Company permissions could not be verified. Editing is disabled until access is confirmed.</span>
          <Button variant="outline" size="sm" onClick={() => active.membershipQuery.refetch()}>Retry permissions</Button>
        </div>
      )}
      {active.membershipQuery.isPending && (
        <p className="text-sm text-muted-foreground" role="status">Verifying company permissions…</p>
      )}
      {active.membershipQuery.isSuccess && !canWrite && (
        <p className="rounded-2xl border border-border/70 bg-card px-4 py-3 text-sm text-muted-foreground">
          You have read-only access to this company’s agent directory.
        </p>
      )}

      <div className="grid gap-3 sm:grid-cols-3">
        <StatCard icon={Bot} label="Total agent records" value={companyAgents.length} tone="bg-blue-500/10 text-blue-700 dark:text-blue-300" />
        <StatCard icon={Sparkles} label="Active" value={activeCount} tone="bg-emerald-500/10 text-emerald-700 dark:text-emerald-300" />
        <StatCard icon={Users} label="Paused" value={pausedCount} tone="bg-amber-500/10 text-amber-700 dark:text-amber-300" />
      </div>

      <Card className="rounded-3xl border-border/70 bg-card/90 shadow-sm">
        <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5">
          <label className="relative block w-full sm:max-w-md">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
            <Input type="search" aria-label="Search AI agents" placeholder="Search name, type, description or capabilities"
              value={search} onChange={(event) => setSearch(event.target.value)} className="h-11 rounded-xl pl-9" />
          </label>
          <label className="block w-full text-sm font-medium sm:w-52">
            Status
            <select className={fieldClass} value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
              <option value="all">All statuses</option>
              {statuses.map((status) => <option key={status} value={status}>{statusLabel(status)}</option>)}
            </select>
          </label>
        </CardContent>
      </Card>

      {agentsQuery.isPending && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((item) => <div key={item} className="h-56 animate-pulse rounded-3xl border border-border/70 bg-card" />)}
        </div>
      )}
      {agentsQuery.isError && (
        <div className="rounded-3xl border border-destructive/20 bg-card p-6" role="alert">
          <h2 className="font-semibold">Agent records could not be loaded</h2>
          <p className="mt-1 text-sm text-muted-foreground">{getApiErrorMessage(agentsQuery.error, "The agent service is unavailable.")}</p>
          <Button variant="outline" className="mt-4" onClick={() => agentsQuery.refetch()}>Try again</Button>
        </div>
      )}
      {agentsQuery.isSuccess && !visibleAgents.length && (
        <div className="rounded-3xl border border-dashed border-border bg-card/60 px-6 py-14 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-muted text-muted-foreground">
            {search || statusFilter !== "all" ? <Search className="h-5 w-5" aria-hidden="true" /> : <Bot className="h-5 w-5" aria-hidden="true" />}
          </div>
          <h2 className="mt-4 text-lg font-semibold">
            {search || statusFilter !== "all" ? "No agents match these filters" : "No agents in this company yet"}
          </h2>
          <p className="mx-auto mt-1 max-w-md text-sm text-muted-foreground">
            {search || statusFilter !== "all"
              ? "Try a different search or status, or clear the current filters."
              : "Create a metadata record to add the first agent to this company’s directory."}
          </p>
          {(search || statusFilter !== "all") && (
            <Button className="mt-4" variant="outline" onClick={() => { setSearch(""); setStatusFilter("all") }}>Clear filters</Button>
          )}
          {!search && statusFilter === "all" && canWrite && (
            <Button className="mt-4" onClick={() => setEditor({ agent: null })}><Plus className="h-4 w-4" /> Create agent</Button>
          )}
        </div>
      )}
      {agentsQuery.isSuccess && Boolean(visibleAgents.length) && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {visibleAgents.map((agent) => (
            <AgentCard key={agent.id} agent={agent} canWrite={canWrite}
              onEdit={(item) => setEditor({ agent: item })}
              onDelete={(item) => { remove.reset(); setDeleting(item) }} />
          ))}
        </div>
      )}

      {editor && <AgentForm key={editor.agent?.id ?? "new-agent"} agent={editor.agent}
        company={active.company} onClose={() => setEditor(null)} onSave={saveAgent} />}
      {deleting && <DeleteAgentDialog key={deleting.id} agent={deleting} mutation={remove}
        onClose={() => setDeleting(null)} />}
    </div>
  )
}
