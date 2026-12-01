import { useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import { toast } from "sonner"
import { useCompany, useCompanyMembers } from "@/api/companies"
import {
  useCreateProjectMember, useCreateRequirement, useDeleteProject,
  useDeleteProjectMember, useDeleteRequirement, useProject, useProjectMembers,
  useProjectRequirements, useUpdateProject, useUpdateProjectMember, useUpdateRequirement,
} from "@/api/projects"
import { useAgents } from "@/api/agents"
import { useDepartments, useEmployees } from "@/api/workforce"
import { useAuthStore } from "@/stores/authStore"
import { PRIORITIES, PROJECT_MEMBER_STATUSES, WRITER_ROLES } from "@/lib/constants"
import { formatName } from "@/lib/utils"
import {
  ActionForm, DeletePanel, field, muted, primary, ProjectForm,
  QueryState, secondary, surface, TextField, title,
} from "./ProjectUi"
import { displayDate, readable } from "./projectPresentation"

function RequirementForm({ requirement, onCancel, onSave }) {
  const [values, setValues] = useState({
    requirement: requirement?.requirement ?? "",
    required_skills: requirement?.required_skills ?? "",
    required_roles: requirement?.required_roles ?? "",
    priority: requirement?.priority ?? "medium",
    deadline: requirement?.deadline ?? "",
  })
  const input = (key) => ({
    value: values[key],
    onChange: (event) => setValues((current) => ({ ...current, [key]: event.target.value })),
  })

  async function save() {
    if (!values.requirement.trim()) throw new Error("Enter the requirement.")
    if (!values.priority.trim()) throw new Error("Enter a priority.")
    await onSave({
      requirement: values.requirement.trim(),
      required_skills: values.required_skills.trim() || null,
      required_roles: values.required_roles.trim() || null,
      priority: values.priority.trim(),
      deadline: values.deadline || null,
    })
  }

  return (
    <ActionForm heading={requirement ? "Edit requirement" : "Add requirement"} submitLabel={requirement ? "Save requirement" : "Create requirement"}
      onCancel={onCancel} onSave={save}>
      <TextField label="Requirement" multiline required {...input("requirement")} />
      <TextField label="Required skills" multiline {...input("required_skills")} />
      <TextField label="Required roles" multiline {...input("required_roles")} />
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Priority" required maxLength={50} options={PRIORITIES} {...input("priority")} />
        <TextField label="Deadline" type="date" {...input("deadline")} />
      </div>
    </ActionForm>
  )
}

function RecordControls({ label, edit, remove }) {
  return (
    <div className="flex flex-wrap gap-2">
      <button type="button" className={secondary} aria-label={`Edit ${label}`} onClick={edit}>Edit</button>
      <button type="button" className={secondary} aria-label={`Delete ${label}`} onClick={remove}>Delete</button>
    </div>
  )
}

function Requirements({ project, canWrite }) {
  const query = useProjectRequirements(project.id)
  const create = useCreateRequirement(project.id)
  const update = useUpdateRequirement(project.id)
  const remove = useDeleteRequirement(project.id)
  const [editor, setEditor] = useState(null)
  const [deletion, setDeletion] = useState(null)

  async function save(payload) {
    if (editor.item) await update.mutateAsync({ id: editor.item.id, ...payload })
    else await create.mutateAsync(payload)
    toast.success(editor.item ? "Requirement updated" : "Requirement added")
    setEditor(null)
  }

  return (
    <div className="space-y-4">
      <section className={surface} aria-label="Project requirements">
        <div className="flex flex-wrap justify-between gap-3">
          <h2 className="text-xl font-semibold">Requirements</h2>
          {canWrite && !editor && !deletion && <button type="button" className={primary}
            onClick={() => setEditor({ item: null })}>Add requirement</button>}
        </div>
        <div className="mt-4">
          {query.isError || query.isPending ? <QueryState query={query} label="requirements" /> :
            query.data.length ? (
              <ul className="divide-y divide-black/5 dark:divide-white/10">
                {query.data.map((requirement) => (
                  <li key={requirement.id} className="flex flex-wrap items-start justify-between gap-3 py-4">
                    <div className="min-w-0 flex-1">
                      <h3 className="whitespace-pre-wrap break-words font-medium">{requirement.requirement}</h3>
                      <p className={`mt-1 capitalize ${muted}`}>{readable(requirement.priority)} priority · {displayDate(requirement.deadline)}</p>
                      {requirement.required_skills && <p className={`mt-1 whitespace-pre-wrap break-words ${muted}`}>Skills: {requirement.required_skills}</p>}
                      {requirement.required_roles && <p className={`mt-1 whitespace-pre-wrap break-words ${muted}`}>Roles: {requirement.required_roles}</p>}
                    </div>
                    {canWrite && !editor && !deletion && <RecordControls label={requirement.requirement}
                      edit={() => setEditor({ item: requirement })} remove={() => setDeletion(requirement)} />}
                  </li>
                ))}
              </ul>
            ) : <p className={muted}>This project has no requirements yet.</p>}
        </div>
      </section>
      {canWrite && editor && <RequirementForm key={editor.item?.id ?? "new"} requirement={editor.item}
        onSave={save} onCancel={() => setEditor(null)} />}
      {canWrite && deletion && <DeletePanel heading="Delete requirement?" description={deletion.requirement}
        action="Delete requirement" onCancel={() => setDeletion(null)} onDelete={async () => {
          await remove.mutateAsync(deletion.id)
          toast.success("Requirement deleted")
          setDeletion(null)
        }} />}
    </div>
  )
}

function MemberForm({ member, employees, agents, onCancel, onSave }) {
  const [type, setType] = useState(member?.ai_agent == null ? "employee" : "ai_agent")
  const [candidate, setCandidate] = useState(String(member?.employee ?? member?.ai_agent ?? ""))
  const [role, setRole] = useState(member?.role ?? "")
  const [status, setStatus] = useState(member?.status ?? "active")
  const options = type === "employee"
    ? employees.map((employee) => [employee.id, formatName(employee.first_name, employee.last_name) || employee.employee_code])
    : agents.map((agent) => [agent.id, agent.name])
  const candidateMissing = candidate && !options.some(([id]) => String(id) === candidate)

  async function save() {
    if (!candidate || candidateMissing) throw new Error("Select a candidate from this company.")
    if (!status.trim()) throw new Error("Enter an assignment status.")
    await onSave({
      member_type: type,
      employee: type === "employee" ? Number(candidate) : null,
      ai_agent: type === "ai_agent" ? Number(candidate) : null,
      role: role.trim() || null,
      status: status.trim(),
    })
  }

  return (
    <ActionForm heading={member ? "Edit assignment" : "Assign team member"} submitLabel={member ? "Save assignment" : "Assign member"}
      onCancel={onCancel} onSave={save}>
      <label className="block text-sm font-medium">Candidate type
        <select className={field} value={type} onChange={(event) => { setType(event.target.value); setCandidate("") }}>
          <option value="employee">Employee</option>
          <option value="ai_agent">AI agent</option>
        </select>
      </label>
      <label className="block text-sm font-medium">Candidate
        <select className={field} required value={candidate} onChange={(event) => setCandidate(event.target.value)}>
          <option value="">{options.length ? "Select a candidate" : "No candidates available"}</option>
          {candidateMissing && <option value={candidate} disabled>Current candidate is unavailable</option>}
          {options.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
        </select>
      </label>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Role" maxLength={150} value={role} onChange={(event) => setRole(event.target.value)} />
        <TextField label="Assignment status" required maxLength={50} options={PROJECT_MEMBER_STATUSES} value={status}
          onChange={(event) => setStatus(event.target.value)} />
      </div>
    </ActionForm>
  )
}

function Members({ project, canWrite }) {
  const query = useProjectMembers(project.id)
  const employeeQuery = useEmployees()
  const departments = useDepartments()
  const agentQuery = useAgents()
  const create = useCreateProjectMember(project.id)
  const update = useUpdateProjectMember(project.id)
  const remove = useDeleteProjectMember(project.id)
  const [editor, setEditor] = useState(null)
  const [deletion, setDeletion] = useState(null)
  const departmentIds = new Set((departments.data ?? []).filter((row) => row.company === project.company).map((row) => row.id))
  const employees = (employeeQuery.data ?? []).filter((row) => departmentIds.has(row.department))
  const agents = (agentQuery.data ?? []).filter((row) => row.company === project.company)
  const resources = [employeeQuery, departments, agentQuery]
  const failedResource = resources.find((resource) => resource.isError)
  const resourcesReady = resources.every((resource) => resource.isSuccess)

  function candidateName(member) {
    if (member.ai_agent != null) return agents.find(({ id }) => id === member.ai_agent)?.name || `AI agent #${member.ai_agent}`
    const employee = employees.find(({ id }) => id === member.employee)
    return employee ? formatName(employee.first_name, employee.last_name) || employee.employee_code : `Employee #${member.employee}`
  }

  async function save(payload) {
    if (editor.item) await update.mutateAsync({ id: editor.item.id, ...payload })
    else await create.mutateAsync(payload)
    toast.success(editor.item ? "Assignment updated" : "Team member assigned")
    setEditor(null)
  }

  return (
    <div className="space-y-4">
      <section className={surface} aria-label="Project team">
        <div className="flex flex-wrap justify-between gap-3">
          <h2 className="text-xl font-semibold">Team assignments</h2>
          {canWrite && !editor && !deletion && <button type="button" className={primary} disabled={!resourcesReady}
            onClick={() => setEditor({ item: null })}>Assign team member</button>}
        </div>
        <div className="mt-4">
          {failedResource && <QueryState query={failedResource} label="candidate details" />}
          {query.isError || query.isPending ? <QueryState query={query} label="team assignments" /> :
            query.data.length ? (
              <ul className="divide-y divide-black/5 dark:divide-white/10">
                {query.data.map((member) => (
                  <li key={member.id} className="flex flex-wrap justify-between gap-3 py-4">
                    <div>
                      <h3 className="font-medium">{candidateName(member)}</h3>
                      <p className={muted}>{member.role || "No role specified"} · {readable(member.status)}</p>
                    </div>
                    {canWrite && !editor && !deletion && <div className="flex flex-wrap gap-2">
                      <button type="button" className={secondary} disabled={!resourcesReady} onClick={() => setEditor({ item: member })}>Edit assignment</button>
                      <button type="button" className={secondary} onClick={() => setDeletion(member)}>Remove assignment</button>
                    </div>}
                  </li>
                ))}
              </ul>
            ) : <p className={muted}>This project has no team assignments yet.</p>}
        </div>
      </section>
      {canWrite && editor && <MemberForm key={editor.item?.id ?? "new"} member={editor.item}
        employees={employees} agents={agents} onSave={save} onCancel={() => setEditor(null)} />}
      {canWrite && deletion && <DeletePanel heading="Remove assignment?" description={candidateName(deletion)}
        action="Remove member" onCancel={() => setDeletion(null)} onDelete={async () => {
          await remove.mutateAsync(deletion.id)
          toast.success("Assignment removed")
          setDeletion(null)
        }} />}
    </div>
  )
}

function ProjectDetail({ project }) {
  const navigate = useNavigate()
  const company = useCompany(project.company)
  const membership = useCompanyMembers(project.company)
  const userId = useAuthStore((state) => state.user?.id)
  const role = membership.isSuccess ? membership.data.find((item) => item.user.id === userId)?.role : null
  const canWrite = WRITER_ROLES.includes(role)
  const update = useUpdateProject()
  const remove = useDeleteProject()
  const [tab, setTab] = useState("requirements")
  const [operation, setOperation] = useState(null)

  return (
    <div className="mx-auto max-w-6xl space-y-5 pb-8">
      <Link to="/projects" className={secondary}>Back to projects</Link>
      <header className={surface}>
        <p className={muted}>{company.data?.name ?? "Project overview"}</p>
        <h1 className={`mt-2 break-words ${title}`}>{project.name}</h1>
        {project.description && <p className={`mt-3 whitespace-pre-wrap break-words ${muted}`}>{project.description}</p>}
        <dl className="mt-6 grid grid-cols-2 gap-4 border-t border-black/5 pt-4 text-sm dark:border-white/10 sm:grid-cols-4">
          {[["Status", readable(project.status)], ["Priority", readable(project.priority)],
            ["Start date", displayDate(project.start_date)], ["Deadline", displayDate(project.deadline)]].map(([label, value]) => (
            <div key={label}><dt className={muted}>{label}</dt><dd className="mt-1 font-medium capitalize">{value}</dd></div>
          ))}
        </dl>
        {membership.isError && <div className="mt-4"><QueryState query={membership} label="project permissions" /></div>}
        <div className="mt-5 flex flex-wrap gap-2">
          {canWrite && !operation && <>
            <button type="button" className={primary} onClick={() => setOperation("edit")}>Edit project</button>
            <button type="button" className={secondary} onClick={() => setOperation("delete")}>Delete project</button>
          </>}
          <Link className={secondary} to={`/recommendations?project=${project.id}`}>Employee recommendations</Link>
        </div>
      </header>
      {canWrite && operation === "edit" && <ProjectForm project={project} onCancel={() => setOperation(null)}
        onSave={async (payload) => {
          await update.mutateAsync(payload)
          toast.success("Project updated")
          setOperation(null)
        }} />}
      {canWrite && operation === "delete" && <DeletePanel heading="Delete this project?"
        description="This deletes the project and its related requirements, assignments and recommendation records."
        action="Delete project permanently" onCancel={() => setOperation(null)} onDelete={async () => {
          await remove.mutateAsync(project.id)
          toast.success("Project deleted")
          navigate("/projects", { replace: true })
        }} />}
      <nav aria-label="Project sections" className="flex flex-wrap gap-2">
        {[["requirements", "Requirements"], ["members", "Team assignments"]].map(([id, label]) => (
          <button type="button" key={id} aria-pressed={id === tab} className={id === tab ? primary : secondary}
            onClick={() => setTab(id)}>{label}</button>
        ))}
      </nav>
      {tab === "requirements" ? <Requirements project={project} canWrite={canWrite} /> : <Members project={project} canWrite={canWrite} />}
    </div>
  )
}

export function ProjectDetailPage() {
  const { id } = useParams()
  const query = useProject(id)
  if (query.isPending || query.isError) return (
    <div className="mx-auto max-w-6xl space-y-4">
      <Link to="/projects" className={secondary}>Back to projects</Link>
      <div className={surface}><QueryState query={query} label="this project" /></div>
    </div>
  )
  return <ProjectDetail key={query.data.id} project={query.data} />
}
