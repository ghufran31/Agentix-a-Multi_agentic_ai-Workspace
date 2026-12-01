import { useState } from "react"
import { Building2, Mail, MapPin, Phone, Plus, Users } from "lucide-react"
import { toast } from "sonner"
import {
  useActiveCompany, useCompany, useCreateCompany, useUpdateCompany,
} from "@/api/companies"
import { useDepartments, useEmployees } from "@/api/workforce"
import { useProjects } from "@/api/projects"
import { Button } from "@/components/ui/Button"
import { Input } from "@/components/ui/Input"
import { Label } from "@/components/ui/Label"
import { Textarea } from "@/components/ui/Textarea"
import { getApiErrorMessage } from "@/lib/apiError"
import { useAuthStore } from "@/stores/authStore"

const panel = "rounded-3xl border border-border/70 bg-card p-5 shadow-sm sm:p-7"
const fields = [
  { name: "name", label: "Company name", autoComplete: "organization", maxLength: 255, required: true },
  { name: "industry", label: "Industry", maxLength: 150 },
  { name: "email", label: "Company email", type: "email", autoComplete: "email", maxLength: 255 },
  { name: "phone", label: "Company phone", type: "tel", autoComplete: "tel", maxLength: 50 },
  { name: "description", label: "Description", multiline: true },
  { name: "address", label: "Address", autoComplete: "street-address", multiline: true },
]

function StatusPanel({ title, message, action }) {
  return (
    <section className={panel} aria-label={title}>
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="mt-1 text-sm text-muted-foreground" role="status">{message}</p>
      {action && <div className="mt-4">{action}</div>}
    </section>
  )
}

function CompanyForm({ company, onCancel, onSaved }) {
  const create = useCreateCompany()
  const update = useUpdateCompany()
  const mutation = company ? update : create
  const [form, setForm] = useState(() =>
    Object.fromEntries(fields.map(({ name }) => [name, company?.[name] ?? ""])))

  function submit(event) {
    event.preventDefault()
    if (mutation.isPending) return
    const payload = Object.fromEntries(
      fields.map(({ name }) => [name, form[name].trim()]),
    )
    mutation.mutate(company ? { id: company.id, ...payload } : payload, {
      onSuccess: () => {
        toast.success(company ? "Company details updated" : "Company created")
        onSaved()
      },
    })
  }

  return (
    <section className={panel} aria-labelledby="company-form-heading">
      <h2 id="company-form-heading" className="text-xl font-semibold tracking-tight">
        {company ? "Edit company details" : "Create a company"}
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">
        {company ? "Update the details your members see." : "You’ll become the owner of the new company."}
      </p>
      <form onSubmit={submit} className="mt-6 space-y-5">
        <fieldset disabled={mutation.isPending} className="grid min-w-0 gap-4 sm:grid-cols-2">
          {fields.map(({ name, label, multiline, ...attributes }) => {
            const Field = multiline ? Textarea : Input
            return (
              <div key={name} className={multiline ? "space-y-2 sm:col-span-2" : "space-y-2"}>
                <Label htmlFor={`company-${name}`}>
                  {label}{attributes.required && <span aria-hidden="true"> *</span>}
                </Label>
                <Field
                  {...attributes}
                  id={`company-${name}`}
                  name={name}
                  value={form[name]}
                  onChange={(event) => setForm({ ...form, [name]: event.target.value })}
                  className="rounded-xl"
                />
              </div>
            )
          })}
        </fieldset>
        {mutation.isError && (
          <p className="rounded-xl bg-destructive/10 px-4 py-3 text-sm text-destructive" role="alert">
            {getApiErrorMessage(mutation.error, "Company details could not be saved.")}
          </p>
        )}
        <div className="flex flex-wrap justify-end gap-2">
          {onCancel && (
            <Button type="button" variant="outline" disabled={mutation.isPending} onClick={onCancel}>
              Cancel
            </Button>
          )}
          <Button type="submit" disabled={mutation.isPending || !form.name.trim()}>
            {mutation.isPending ? "Saving…" : company ? "Save changes" : "Create company"}
          </Button>
        </div>
      </form>
    </section>
  )
}

function CompanyStats({ companyId }) {
  const departments = useDepartments()
  const employees = useEmployees()
  const projects = useProjects()
  const departmentIds = new Set(
    (departments.data ?? []).filter((department) => department.company === companyId)
      .map((department) => department.id),
  )
  const metrics = [
    {
      label: "Employees",
      value: (employees.data ?? []).filter((employee) => departmentIds.has(employee.department)).length,
      pending: departments.isPending || employees.isPending,
      unavailable: departments.isError || employees.isError,
    },
    {
      label: "Projects",
      value: (projects.data ?? []).filter((project) => project.company === companyId).length,
      pending: projects.isPending,
      unavailable: projects.isError,
    },
  ]
  return (
    <dl className="grid grid-cols-2 gap-3">
      {metrics.map(({ label, value, pending, unavailable }) => (
        <div key={label} className="rounded-2xl bg-muted/45 p-4">
          <dt className="text-sm text-muted-foreground">{label}</dt>
          <dd className="mt-1 font-semibold tabular-nums">
            {pending ? "Loading…" : unavailable ? "Unavailable" : value}
          </dd>
        </div>
      ))}
    </dl>
  )
}

function CompanyMembers({ query, userId }) {
  return (
    <section className={panel} aria-labelledby="company-members-heading">
      <h2 id="company-members-heading" className="flex items-center gap-2 text-lg font-semibold">
        <Users className="h-5 w-5 text-muted-foreground" aria-hidden="true" /> Members
      </h2>
      {query.isPending ? <p className="mt-3 text-sm text-muted-foreground" role="status">Loading members…</p>
        : query.isError ? (
          <div className="mt-3 space-y-3 text-sm" role="alert">
            <p>{getApiErrorMessage(query.error, "Company members could not be loaded.")}</p>
            <Button variant="outline" size="sm" onClick={() => query.refetch()}>Retry</Button>
          </div>
        ) : query.data.length === 0 ? <p className="mt-3 text-sm text-muted-foreground">No members to display.</p>
          : (
            <ul className="mt-3 divide-y divide-border">
              {query.data.map(({ id, role, user }) => (
                <li key={id} className="flex items-center gap-3 py-3">
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-muted text-sm font-medium" aria-hidden="true">
                    {user.username.slice(0, 1).toUpperCase()}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">
                      {[user.first_name, user.last_name].filter(Boolean).join(" ") || user.username}
                      {user.id === userId && <span className="ml-2 text-xs text-muted-foreground">(you)</span>}
                    </p>
                    <p className="truncate text-xs text-muted-foreground">{user.email || user.username}</p>
                  </div>
                  <span className="rounded-full bg-muted px-2.5 py-1 text-xs font-medium capitalize">{role}</span>
                </li>
              ))}
            </ul>
          )}
    </section>
  )
}

function CompanyOverview({ company, membership, membershipQuery, userId }) {
  const [editing, setEditing] = useState(false)
  const isOwner = membership?.role === "owner"
  return (
    <div className="grid gap-4 lg:grid-cols-[1.25fr_1fr]">
      {editing && isOwner ? (
        <CompanyForm company={company} onSaved={() => setEditing(false)} onCancel={() => setEditing(false)} />
      ) : (
        <section className={panel} aria-labelledby="company-overview-heading">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 id="company-overview-heading" className="text-lg font-semibold">Company details</h2>
              {membership && <p className="mt-1 text-sm capitalize text-muted-foreground">{membership.role} access</p>}
            </div>
            {isOwner && <Button variant="outline" onClick={() => setEditing(true)}>Edit company</Button>}
          </div>
          <p className="mt-5 whitespace-pre-line break-words text-sm leading-relaxed text-muted-foreground">
            {company.description || "This company has no description yet."}
          </p>
          <dl className="mt-5 space-y-3 text-sm">
            {[
              { label: "Email", icon: Mail, value: company.email },
              { label: "Phone", icon: Phone, value: company.phone },
              { label: "Address", icon: MapPin, value: company.address },
            ].map(({ label, icon: Icon, value }) => (
              <div key={label} className="grid grid-cols-[6rem_minmax(0,1fr)] gap-3">
                <dt className="flex items-start gap-2 text-muted-foreground">
                  <Icon aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" /> {label}
                </dt>
                <dd className="whitespace-pre-line break-words">{value || "Not provided"}</dd>
              </div>
            ))}
          </dl>
          <div className="mt-6"><CompanyStats companyId={company.id} /></div>
        </section>
      )}
      <CompanyMembers query={membershipQuery} userId={userId} />
    </div>
  )
}

export function CompanyPage() {
  const userId = useAuthStore((state) => state.user?.id)
  const selection = useActiveCompany()
  const { companies, company, membership, membershipQuery, setActiveCompany } = selection
  const details = useCompany(company?.id)
  const [creating, setCreating] = useState(false)
  const canCreate = userId != null && !companies.some((item) => item.created_by_user === userId)

  return (
    <div className="mx-auto max-w-6xl space-y-5 pb-8">
      <header className={`${panel} flex flex-wrap items-end justify-between gap-5`}>
        <div className="min-w-0 space-y-2">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-muted" aria-hidden="true">
            <Building2 className="h-5 w-5 text-primary" />
          </div>
          <h1 className="break-words text-3xl font-semibold tracking-tight sm:text-4xl">
            {company?.name || "Company management"}
          </h1>
          <p className="text-sm text-muted-foreground">
            {company?.industry || "Manage company details and view your membership."}
          </p>
        </div>
        {company && (
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-40 space-y-2">
              <Label htmlFor="active-company">Active company</Label>
              <select
                id="active-company"
                value={company.id}
                onChange={(event) => {
                  setCreating(false)
                  setActiveCompany(companies.find((item) => String(item.id) === event.target.value))
                }}
                className="h-10 max-w-full rounded-xl border border-input bg-background px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {companies.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select>
            </div>
            {canCreate && !creating && (
              <Button variant="outline" onClick={() => setCreating(true)}>
                <Plus className="h-4 w-4" aria-hidden="true" /> Create company
              </Button>
            )}
          </div>
        )}
      </header>

      {selection.isPending ? <StatusPanel title="Loading companies" message="Checking your company memberships…" />
        : selection.isError ? (
          <StatusPanel title="Companies unavailable"
            message={getApiErrorMessage(selection.error, "Your companies could not be loaded.")}
            action={<Button variant="outline" onClick={() => selection.refetch()}>Try again</Button>} />
        ) : !company || creating ? (
          <CompanyForm key="creation" onSaved={() => setCreating(false)}
            onCancel={company ? () => setCreating(false) : undefined} />
        ) : details.isError ? (
          <StatusPanel title="Company unavailable"
            message={getApiErrorMessage(details.error, "Company details could not be loaded.")}
            action={<Button variant="outline" onClick={() => details.refetch()}>Try again</Button>} />
        ) : details.isPending ? <StatusPanel title="Loading company" message="Fetching company details…" />
          : (
            <CompanyOverview key={company.id} company={details.data} membership={membership}
              membershipQuery={membershipQuery} userId={userId} />
          )}
    </div>
  )
}
