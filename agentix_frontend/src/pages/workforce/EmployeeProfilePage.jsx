import { useState } from "react"
import { Link, useParams } from "react-router-dom"

import { useActiveCompany } from "@/api/companies"
import {
  useCreateEmployeeProfile, useCreateEmployeeSkill, useDeleteEmployeeProfile, useDeleteEmployeeSkill,
  useDepartments, useEmployee, useEmployeeProfile, useEmployeeSkills, useSkills,
  useUpdateEmployeeProfile, useUpdateEmployeeSkill,
} from "@/api/workforce"
import { Button } from "@/components/ui/Button"
import {
  AVAILABILITY_LABELS, AVAILABILITY_STATUSES, EMPLOYMENT_LABELS, EMPLOYMENT_STATUSES, WRITER_ROLES,
} from "@/lib/constants"
import { WorkforceDeletion, WorkforceMessage, WorkforceRecordForm, workforceCard } from "./WorkforceRecordForm"

const options = (values, labels) => values.map((value) => ({ value, label: labels[value] }))
const decimal = (name, label, nullable = false) => ({
  name, label, type: "number", step: "0.01", min: -999.99, max: 999.99, nullable, required: !nullable,
})

const profileFields = [
  { name: "job_title", label: "Job title (optional)", maxLength: 150, nullable: true },
  { name: "education", label: "Education (optional)", maxLength: 255, nullable: true },
  decimal("experience_years", "Years of experience"),
  decimal("performance_score", "Performance score (optional)", true),
  decimal("current_workload", "Current workload"),
  decimal("previous_project_score", "Previous project score (optional)", true),
  { name: "completed_projects", label: "Completed projects", type: "number", step: "1", required: true },
  { name: "availability_status", label: "Availability", options: options(AVAILABILITY_STATUSES, AVAILABILITY_LABELS), required: true },
  { name: "employment_status", label: "Employment status", options: options(EMPLOYMENT_STATUSES, EMPLOYMENT_LABELS), required: true },
]

function ProfilePanel({ employeeId, canWrite }) {
  const query = useEmployeeProfile(employeeId)
  const create = useCreateEmployeeProfile(employeeId)
  const update = useUpdateEmployeeProfile(employeeId)
  const remove = useDeleteEmployeeProfile(employeeId)
  const [editing, setEditing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const profile = query.data
  const missing = query.error?.response?.status === 404

  if (query.isPending) return <WorkforceMessage title="Loading AI profile…" />
  if (query.isError && !missing) {
    return <WorkforceMessage title="AI profile could not be loaded" error>
      <Button variant="outline" onClick={() => query.refetch()}>Try again</Button>
    </WorkforceMessage>
  }

  if (editing && canWrite) {
    const defaults = { experience_years: 0, current_workload: 0, completed_projects: 0,
      availability_status: "available", employment_status: "active" }
    const initial = Object.fromEntries(profileFields.map(({ name }) => [name, profile?.[name] ?? defaults[name] ?? ""]))
    return <WorkforceRecordForm title={profile ? "Edit AI profile" : "Create AI profile"} fields={profileFields}
      initial={initial} mutation={profile ? update : create} onSave={(payload) => payload}
      onClose={() => setEditing(false)} savedMessage={profile ? "AI profile updated." : "AI profile created."} />
  }

  const summary = profile ? [
    ["Job title", profile.job_title], ["Education", profile.education],
    ["Experience", `${profile.experience_years} years`],
    ["Performance score", profile.performance_score], ["Workload", profile.current_workload],
    ["Previous project score", profile.previous_project_score], ["Completed projects", profile.completed_projects],
    ["Availability", AVAILABILITY_LABELS[profile.availability_status]],
    ["Employment status", EMPLOYMENT_LABELS[profile.employment_status]],
  ] : []

  return (
    <section className={workforceCard}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold tracking-tight">AI profile</h2>
        {canWrite && <div className="flex gap-2">
          <Button variant="outline" onClick={() => setEditing(true)}>{profile ? "Edit profile" : "Create profile"}</Button>
          {profile && <Button variant="ghost" onClick={() => { remove.reset(); setDeleting(true) }}>Delete profile</Button>}
        </div>}
      </div>
      {profile ? (
        <dl className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {summary.map(([label, value]) => <div key={label} className="min-w-0 rounded-2xl bg-muted/50 p-4">
            <dt className="text-sm text-muted-foreground">{label}</dt>
            <dd className="mt-1 break-words font-medium">{value ?? "Not recorded"}</dd>
          </div>)}
        </dl>
      ) : <p className="mt-4 text-sm text-muted-foreground">This employee has no AI profile yet.</p>}
      {canWrite && deleting && profile && <WorkforceDeletion title="Delete AI profile?"
        description="This removes the AI profile while preserving the employee record and assigned skills."
        mutation={remove} onClose={() => setDeleting(false)} deletedMessage="AI profile deleted." />}
    </section>
  )
}

function AssignmentEditor({ employeeId, assignment, selectable, onClose }) {
  const create = useCreateEmployeeSkill()
  const update = useUpdateEmployeeSkill()
  const detailFields = [
    decimal("proficiency", "Proficiency (optional)", true),
    decimal("years_experience", "Years of experience"),
  ]
  const fields = assignment ? detailFields : [
    { name: "skill", label: "Skill", options: selectable.map(({ id, name }) => ({ value: id, label: name })), required: true },
    ...detailFields,
  ]
  return <WorkforceRecordForm title={assignment ? "Edit assignment" : "Assign a skill"} fields={fields}
    initial={{ skill: "", proficiency: assignment?.proficiency ?? "", years_experience: assignment?.years_experience ?? 0 }}
    mutation={assignment ? update : create} onClose={onClose}
    savedMessage={assignment ? "Skill assignment updated." : "Skill assigned."}
    onSave={(payload) => assignment ? { ...payload, id: assignment.id } : {
      ...payload, skill: Number(payload.skill), employee: employeeId,
    }} />
}

function EmployeeAssignments({ employeeId, companyId, canWrite }) {
  const assignments = useEmployeeSkills()
  const skills = useSkills()
  const remove = useDeleteEmployeeSkill()
  const [editor, setEditor] = useState(null)
  const [removing, setRemoving] = useState(null)
  const catalog = (skills.data ?? []).filter((skill) => skill.company === companyId)
  const names = new Map(catalog.map((skill) => [skill.id, skill.name]))
  const items = (assignments.data ?? []).filter((item) => item.employee === employeeId && names.has(item.skill))
  const available = catalog.filter((skill) => !items.some((item) => item.skill === skill.id))
  const ready = skills.isSuccess && assignments.isSuccess

  return (
    <>
      <section className={workforceCard}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-semibold tracking-tight">Assigned skills</h2>
          {canWrite && ready && <div className="flex flex-wrap gap-2">
            <Link to="/workforce/skills" className="px-2 py-2 text-sm font-medium text-blue-600 dark:text-blue-300">Skill directory</Link>
            <Button variant="outline" disabled={!available.length || Boolean(editor)} onClick={() => setEditor({})}>Assign skill</Button>
          </div>}
        </div>
        {(skills.isPending || assignments.isPending) && <p role="status" className="mt-4 text-sm text-muted-foreground">Loading assignments…</p>}
        {(skills.isError || assignments.isError) && <div role="alert" className="mt-4 text-sm text-destructive">
          <p>Skill assignments could not be loaded.</p>
          <Button variant="outline" className="mt-2" onClick={() => { assignments.refetch(); skills.refetch() }}>Try again</Button>
        </div>}
        {ready && !items.length && <p className="mt-4 text-sm text-muted-foreground">This employee has no assigned skills.</p>}
        {ready && Boolean(items.length) && <ul className="mt-3 divide-y divide-border">
          {items.map((item) => <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
            <div>
              <h3 className="font-semibold">{names.get(item.skill)}</h3>
              <p className="text-sm text-muted-foreground">
                Proficiency {item.proficiency ?? "not recorded"} · {item.years_experience} years of experience
              </p>
            </div>
            {canWrite && <div className="flex gap-2">
              <Button variant="outline" aria-label={`Edit ${names.get(item.skill)} assignment`} onClick={() => setEditor(item)}>Edit</Button>
              <Button variant="ghost" aria-label={`Remove ${names.get(item.skill)} assignment`}
                onClick={() => { remove.reset(); setRemoving(item) }}>Remove</Button>
            </div>}
          </li>)}
        </ul>}
      </section>
      {canWrite && ready && editor && <AssignmentEditor key={editor.id ?? "new"} employeeId={employeeId}
        assignment={editor.id ? editor : null} selectable={available} onClose={() => setEditor(null)} />}
      {canWrite && removing && <WorkforceDeletion title={`Remove ${names.get(removing.skill)} assignment?`}
        description="This removes the assignment from this employee. The company skill stays in the directory."
        mutation={remove} value={removing.id} onClose={() => setRemoving(null)} deletedMessage="Skill assignment removed." />}
    </>
  )
}

function EmployeeProfileContent({ id, active }) {
  const employeeQuery = useEmployee(id)
  const departments = useDepartments()
  if (employeeQuery.isPending || departments.isPending || active.isPending) {
    return <WorkforceMessage title="Loading employee…" />
  }
  if (employeeQuery.isError || departments.isError || active.isError) {
    return <WorkforceMessage title="Employee details could not be loaded" error>
      <Button variant="outline" onClick={() => { employeeQuery.refetch(); departments.refetch(); active.refetch() }}>Try again</Button>
    </WorkforceMessage>
  }
  const employee = employeeQuery.data
  const companyId = departments.data.find((item) => item.id === employee.department)?.company
  const company = active.companies.find((item) => item.id === companyId)
  if (!company) return <WorkforceMessage title="Employee unavailable in your company scope" />
  if (company.id !== active.company?.id) {
    return <WorkforceMessage title="Select this employee’s company">
      <Button variant="outline" onClick={() => active.setActiveCompany(company)}>Switch to {company.name}</Button>
    </WorkforceMessage>
  }
  const canWrite = WRITER_ROLES.includes(active.membership?.role)
  return (
    <>
      <header>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">{employee.first_name} {employee.last_name}</h1>
        <p className="mt-2 text-sm text-muted-foreground">{employee.employee_code} · {company.name}</p>
      </header>
      {active.membershipQuery.isError && (
        <WorkforceMessage title="Company permissions could not be verified" error>
          <Button variant="outline" onClick={() => active.membershipQuery.refetch()}>Retry permissions</Button>
        </WorkforceMessage>
      )}
      <ProfilePanel employeeId={employee.id} canWrite={canWrite} />
      <EmployeeAssignments employeeId={employee.id} companyId={company.id} canWrite={canWrite} />
    </>
  )
}

export function EmployeeProfilePage() {
  const { id } = useParams()
  const active = useActiveCompany()
  return (
    <div className="mx-auto max-w-6xl space-y-6 pb-8">
      <Link to="/workforce/employees" className="text-sm font-medium text-blue-600 dark:text-blue-300">← Employees</Link>
      {/^[1-9][0-9]*$/.test(id) ? <EmployeeProfileContent key={id} id={id} active={active} /> :
        <WorkforceMessage title="Invalid employee ID" error />}
    </div>
  )
}
