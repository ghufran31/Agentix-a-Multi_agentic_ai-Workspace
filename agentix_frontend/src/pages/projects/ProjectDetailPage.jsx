import { useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import { toast } from "sonner"
import { ArrowLeft, Bot, ClipboardList, Folder, Pencil, UserRound, Users } from "lucide-react"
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
  ActionForm, DeletePanel, field, muted, primary, ProjectBadge, ProjectDeadline, ProjectForm,
  QueryState, secondary, surface, TextField, title,
} from "./ProjectUi"
import { displayDate } from "./projectPresentation"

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
          <h2 className="pj-section-title">Requirements {query.isSuccess && <span>{query.data.length}</span>}</h2>
          {canWrite && !editor && !deletion && <button type="button" className={primary}
            onClick={() => setEditor({ item: null })}>Add requirement</button>}
        </div>
        <div className="mt-4">
          {query.isError || query.isPending ? <QueryState query={query} label="requirements" /> :
            query.data.length ? (
              <ul className="pj-records">
                {query.data.map((requirement) => (
                  <li key={requirement.id} className="pj-record">
                    <span className="pj-record-icon"><ClipboardList size={17} aria-hidden="true" /></span>
                    <div className="pj-record-copy">
                      <h3 className="whitespace-pre-wrap break-words font-medium">{requirement.requirement}</h3>
                      <div className="pj-record-meta"><ProjectBadge value={requirement.priority} kind="priority" />
                        <ProjectDeadline value={requirement.deadline} status={project.status} /></div>
                      {(requirement.required_skills || requirement.required_roles) && <dl className="pj-record-facts">
                        {requirement.required_skills && <div><dt>Skills</dt><dd>{requirement.required_skills}</dd></div>}
                        {requirement.required_roles && <div><dt>Roles</dt><dd>{requirement.required_roles}</dd></div>}
                      </dl>}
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
          <h2 className="pj-section-title">Team assignments {query.isSuccess && <span>{query.data.length}</span>}</h2>
          {canWrite && !editor && !deletion && <button type="button" className={primary} disabled={!resourcesReady}
            onClick={() => setEditor({ item: null })}>Assign team member</button>}
        </div>
        <div className="mt-4">
          {failedResource && <QueryState query={failedResource} label="candidate details" />}
          {query.isError || query.isPending ? <QueryState query={query} label="team assignments" /> :
            query.data.length ? (
              <ul className="pj-records">
                {query.data.map((member) => (
                  <li key={member.id} className="pj-record">
                    <span className="pj-record-icon">{member.ai_agent != null ? <Bot size={17} /> : <UserRound size={17} />}</span>
                    <div className="pj-record-copy">
                      <h3 className="font-medium">{candidateName(member)}</h3>
                      <p className={muted}>{member.role || "No role specified"} · {member.ai_agent != null ? "AI agent" : "Employee"}</p>
                      <div className="pj-record-meta"><ProjectBadge value={member.status} /></div>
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
    <div className="pj-workspace">
      <Link to="/projects" className="pj-back"><ArrowLeft size={16} aria-hidden="true" /> Projects</Link>
      <header className={`${surface} pj-detail-hero`}>
        <span className="pj-card-icon"><Folder size={20} aria-hidden="true" /></span>
        <p className={muted}>{company.data?.name ?? "Project overview"}</p>
        <h1 className={`mt-2 break-words ${title}`}>{project.name}</h1>
        {project.description && <p className={`mt-3 whitespace-pre-wrap break-words ${muted}`}>{project.description}</p>}
        <dl className="pj-detail-facts">
          <div><dt>Status</dt><dd><ProjectBadge value={project.status} /></dd></div>
          <div><dt>Priority</dt><dd><ProjectBadge value={project.priority} kind="priority" /></dd></div>
          <div><dt>Start date</dt><dd>{displayDate(project.start_date)}</dd></div>
          <div><dt>Deadline</dt><dd><ProjectDeadline value={project.deadline} status={project.status} /></dd></div>
        </dl>
        {membership.isError && <div className="mt-4"><QueryState query={membership} label="project permissions" /></div>}
        <div className="mt-5 flex flex-wrap gap-2">
          {canWrite && !operation && <>
            <button type="button" className={primary} onClick={() => setOperation("edit")}><Pencil size={14} /> Edit project</button>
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
      <nav aria-label="Project sections" className="pj-segment pj-section-nav">
        {[["requirements", "Requirements", ClipboardList], ["members", "Team assignments", Users]].map(([id, label, Icon]) => (
          <button type="button" key={id} aria-pressed={id === tab} onClick={() => setTab(id)}>
            <Icon size={16} aria-hidden="true" /> {label}
          </button>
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
    <div className="pj-workspace">
      <Link to="/projects" className={secondary}>Back to projects</Link>
      <div className={surface}><QueryState query={query} label="this project" /></div>
    </div>
  )
  return <ProjectDetail key={query.data.id} project={query.data} />
}
