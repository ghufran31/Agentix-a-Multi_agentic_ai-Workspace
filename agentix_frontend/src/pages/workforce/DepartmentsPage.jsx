import { useState } from "react"
import { useCreateEntry } from "@/lib/useCreateEntry"
import { Link } from "react-router-dom"
import { Building2, Pencil, Plus, Search, Trash2 } from "lucide-react"
import { toast } from "sonner"

import { useActiveCompany } from "@/api/companies"
import {
  useCreateDepartment, useDeleteDepartment, useDepartments, useUpdateDepartment,
} from "@/api/workforce"
import { Button } from "@/components/ui/Button"
import { Dialog, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/Dialog"
import { Input } from "@/components/ui/Input"
import { Label } from "@/components/ui/Label"
import { Textarea } from "@/components/ui/Textarea"
import { getApiErrorMessage } from "@/lib/apiError"
import { ROLE_LABELS, WRITER_ROLES } from "@/lib/constants"
import { formatDate } from "@/lib/utils"

const card = "rounded-3xl border border-black/5 bg-white p-6 shadow-sm dark:border-white/10 dark:bg-neutral-900 sm:p-8"
const button = "rounded-xl"
const select = "h-10 max-w-full rounded-xl border border-input bg-background px-3 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"

function DepartmentMessage({ title, description, children }) {
  return (
    <div className={card}>
      <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
      <p className="mt-1 text-sm text-muted-foreground">{description}</p>
      {children && <div className="mt-4">{children}</div>}
    </div>
  )
}

function DepartmentForm({ department, companyId, onClose }) {
  const create = useCreateDepartment()
  const update = useUpdateDepartment()
  const [name, setName] = useState(department?.name ?? "")
  const [description, setDescription] = useState(department?.description ?? "")
  const mutation = department ? update : create

  function submit(event) {
    event.preventDefault()
    if (!name.trim() || mutation.isPending) return
    const fields = { name: name.trim(), description: description.trim() }
    const payload = department ? { id: department.id, ...fields } : { company: companyId, ...fields }
    mutation.mutate(payload, {
      onSuccess: () => {
        toast.success(department ? "Department updated." : "Department created.")
        onClose()
      },
    })
  }

  return (
    <section className={card} aria-labelledby="department-form-title">
      <h2 id="department-form-title" className="text-xl font-semibold tracking-tight">
        {department ? "Edit department" : "New department"}
      </h2>
      <form onSubmit={submit} className="mt-5 max-w-xl space-y-4">
        <div className="space-y-2">
          <Label htmlFor="department-name">Department name</Label>
          <Input id="department-name" value={name} onChange={(event) => setName(event.target.value)}
            maxLength={150} required placeholder="Engineering" className="rounded-xl" disabled={mutation.isPending} />
        </div>
        <div className="space-y-2">
          <Label htmlFor="department-description">Description (optional)</Label>
          <Textarea id="department-description" value={description} onChange={(event) => setDescription(event.target.value)}
            rows={3} className="rounded-xl" disabled={mutation.isPending} />
        </div>
        {mutation.isError && (
          <p role="alert" className="text-sm text-destructive">
            {getApiErrorMessage(mutation.error, "The department could not be saved.")}
          </p>
        )}
        <div className="flex flex-wrap gap-3">
          <Button className={button} type="submit" disabled={!name.trim() || mutation.isPending}>
            {mutation.isPending ? "Saving…" : department ? "Save changes" : "Create department"}
          </Button>
          <Button className={button} type="button" variant="outline" onClick={onClose} disabled={mutation.isPending}>
            Cancel
          </Button>
        </div>
      </form>
    </section>
  )
}

function DepartmentDeletion({ department, onClose }) {
  const removal = useDeleteDepartment()
  const close = () => { if (!removal.isPending) onClose() }

  function confirm() {
    if (removal.isPending) return
    removal.mutate(department.id, {
      onSuccess: () => {
        toast.success("Department deleted.")
        onClose()
      },
    })
  }

  return (
    <Dialog open onClose={close} className="max-w-md rounded-3xl">
      <DialogHeader>
        <DialogTitle>Delete {department.name}?</DialogTitle>
        <DialogDescription>
          This permanently deletes the department and its employees. This action cannot be undone.
        </DialogDescription>
      </DialogHeader>
      {removal.isError && (
        <p role="alert" className="text-sm text-destructive">
          {getApiErrorMessage(removal.error, "The department could not be deleted.")}
        </p>
      )}
      <DialogFooter>
        <Button className={button} variant="outline" onClick={close} disabled={removal.isPending}>Cancel</Button>
        <Button className={button} variant="destructive" onClick={confirm} disabled={removal.isPending}>
          {removal.isPending ? "Deleting…" : "Delete department"}
        </Button>
      </DialogFooter>
    </Dialog>
  )
}

function CompanyDepartments({ company, membership, membershipQuery }) {
  const departments = useDepartments()
  const [search, setSearch] = useState("")
  const [manualForm, setForm] = useState(null)
  const entry = useCreateEntry(company.id)
  const form = manualForm ?? (entry.requested ? {} : null)
  const [deleting, setDeleting] = useState(null)
  const canWrite = WRITER_ROLES.includes(membership?.role)
  const companyRows = departments.data?.filter((row) => row.company === company.id) ?? []
  const term = search.trim().toLocaleLowerCase()
  const rows = companyRows.filter((row) =>
    [row.name, row.description ?? ""].some((value) => value.toLocaleLowerCase().includes(term))
  ).sort((first, second) => first.name.localeCompare(second.name) || first.id - second.id)

  return (
    <>
      {membershipQuery.isError && (
        <DepartmentMessage title="Company permissions unavailable" description="Department changes are unavailable until your role can be verified.">
          <Button className={button} variant="outline" onClick={() => membershipQuery.refetch()}>Retry permissions</Button>
        </DepartmentMessage>
      )}
      {canWrite && form && (
        <DepartmentForm key={form.department?.id ?? "new"} department={form.department}
          companyId={company.id} onClose={() => { setForm(null); entry.dismiss() }} />
      )}
      {departments.isLoading ? (
        <p role="status" className={card}>Loading departments…</p>
      ) : departments.isError ? (
        <DepartmentMessage title="Couldn't load departments" description="Try again to retrieve this company's departments.">
          <Button className={button} variant="outline" onClick={() => departments.refetch()}>Retry departments</Button>
        </DepartmentMessage>
      ) : (
        <section className={card} aria-labelledby="department-list-title">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h2 id="department-list-title" className="text-xl font-semibold tracking-tight">Department directory</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                {companyRows.length} {companyRows.length === 1 ? "department" : "departments"}
                {membership && ` · ${ROLE_LABELS[membership.role]} access`}
              </p>
            </div>
            {canWrite && (
              <Button className={button} onClick={() => setForm({})} disabled={!!form} type="button">
                <Plus aria-hidden="true" className="mr-1.5 size-4" /> New department
              </Button>
            )}
          </div>
          {companyRows.length > 0 && (
            <div className="relative mt-5 max-w-sm">
              <Search aria-hidden="true" className="pointer-events-none absolute left-3 top-3 size-4 text-muted-foreground" />
              <Input aria-label="Search departments" type="search" placeholder="Search by name or description"
                value={search} onChange={(event) => setSearch(event.target.value)} className="rounded-xl pl-9" />
            </div>
          )}
          {rows.length ? (
            <ul className="mt-4 divide-y divide-border">
              {rows.map((department) => (
                <li key={department.id} className="flex flex-wrap items-center gap-3 py-4">
                  <div className="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-200">
                    <Building2 aria-hidden="true" className="size-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <h3 className="break-words font-semibold">{department.name}</h3>
                    {department.description && <p className="break-words text-sm text-muted-foreground">{department.description}</p>}
                    <p className="mt-1 text-xs text-muted-foreground">Created {formatDate(department.created_at)}</p>
                  </div>
                  {canWrite && (
                    <div className="ml-auto flex gap-1">
                      <Button type="button" variant="ghost" size="icon" aria-label={`Edit ${department.name}`}
                        onClick={() => setForm({ department })} disabled={!!form}>
                        <Pencil aria-hidden="true" className="size-4" />
                      </Button>
                      <Button type="button" variant="ghost" size="icon" aria-label={`Delete ${department.name}`}
                        onClick={() => setDeleting(department)} disabled={!!form} className="text-destructive">
                        <Trash2 aria-hidden="true" className="size-4" />
                      </Button>
                    </div>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p role="status" className="mt-6 rounded-2xl bg-muted/60 p-5 text-sm text-muted-foreground">
              {term ? "No departments match your search." : "This company has no departments yet."}
            </p>
          )}
        </section>
      )}
      {canWrite && deleting && <DepartmentDeletion department={deleting} onClose={() => setDeleting(null)} />}
    </>
  )
}

function DepartmentsPage() {
  const active = useActiveCompany()
  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <header className={`${card} flex flex-wrap items-end justify-between gap-4`}>
        <div>
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Departments</h1>
          <p className="mt-2 text-sm text-muted-foreground">Manage the departments in your selected company.</p>
        </div>
        {active.company && (
          <div className="space-y-1.5">
            <Label htmlFor="department-company">Active company</Label>
            <div>
              <select id="department-company" value={active.company.id} className={select}
                onChange={(event) => active.setActiveCompany(active.companies.find((company) => company.id === Number(event.target.value)))}>
                {active.companies.map((company) => <option key={company.id} value={company.id}>{company.name}</option>)}
              </select>
            </div>
          </div>
        )}
      </header>

      {active.isLoading ? <p role="status" className={card}>Loading companies…</p> : active.isError ? (
        <DepartmentMessage title="Couldn't load companies" description="Try again to find your available companies.">
          <Button className={button} variant="outline" onClick={() => active.refetch()}>Retry companies</Button>
        </DepartmentMessage>
      ) : active.company ? (
        <CompanyDepartments key={active.company.id} company={active.company}
          membership={active.membership} membershipQuery={active.membershipQuery} />
      ) : (
        <DepartmentMessage title="No company available" description="Create a company or join one to see its departments.">
          <Link className="text-sm font-semibold text-primary underline-offset-4 hover:underline" to="/company">Open Company Management</Link>
        </DepartmentMessage>
      )}
    </div>
  )
}

export { DepartmentsPage }
