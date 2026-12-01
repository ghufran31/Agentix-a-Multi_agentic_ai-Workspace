import { useState } from "react"
import { Link, useSearchParams } from "react-router-dom"
import { toast } from "sonner"
import { useAgents } from "@/api/agents"
import { useActiveCompany } from "@/api/companies"
import { useCreateProjectMember, useProjectMembers, useProjectRequirements, useProjects } from "@/api/projects"
import { useCreateRecommendation, useDeleteRecommendation, useProjectRecommendations, useUpdateRecommendation } from "@/api/recommendations"
import { useDepartments, useEmployees, useEmployeeSkills, useSkills } from "@/api/workforce"
import { ConfirmDialog } from "@/components/ui/ConfirmDialog"
import { getApiErrorMessage } from "@/lib/apiError"
import { WRITER_ROLES } from "@/lib/constants"
import { CandidateRecommendation } from "./CandidateRecommendation"
import { RecommendationForm } from "./RecommendationForm"

const panel = "rounded-3xl border border-border bg-card p-5 shadow-sm sm:p-7"
const field = "h-11 w-full rounded-xl border border-border bg-background px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
const action = "rounded-full bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:opacity-50"

function Status({ children, error = false, retry }) {
  return (
    <div className={panel} role={error ? "alert" : "status"}>
      <p className="text-sm text-muted-foreground">{children}</p>
      {retry && <button type="button" className="mt-3 text-sm font-semibold text-blue-700 dark:text-blue-300" onClick={retry}>Try again</button>}
    </div>
  )
}

function requiredTerms(requirements) {
  const result = new Set()
  for (const requirement of requirements) {
    const text = requirement.required_skills?.trim()
    if (!text) continue
    let terms = text.split(/[,\n]/)
    if (text.startsWith("[")) {
      try {
        terms = JSON.parse(text)
      } catch {
        return null
      }
      if (!Array.isArray(terms) || terms.some((term) => typeof term !== "string")) return null
    }
    for (const term of terms) if (term.trim()) result.add(term.trim().toLowerCase())
  }
  return result
}

function ProjectRecommendations({ companyId, project, canWrite }) {
  const records = useProjectRecommendations(project.id)
  const members = useProjectMembers(project.id)
  const requirements = useProjectRequirements(project.id)
  const employeesQuery = useEmployees()
  const departments = useDepartments()
  const agentsQuery = useAgents()
  const skills = useSkills()
  const assignments = useEmployeeSkills()
  const create = useCreateRecommendation()
  const update = useUpdateRecommendation()
  const remove = useDeleteRecommendation()
  const assign = useCreateProjectMember(project.id)
  const [editor, setEditor] = useState(null)
  const [confirm, setConfirm] = useState(null)

  const departmentIds = new Set((departments.data ?? []).filter((item) => item.company === companyId).map((item) => item.id))
  const employees = (employeesQuery.data ?? []).filter((item) => departmentIds.has(item.department))
  const agents = (agentsQuery.data ?? []).filter((item) => item.company === companyId)
  const employeeMap = new Map(employees.map((item) => [item.id, item]))
  const agentMap = new Map(agents.map((item) => [item.id, item]))
  const required = requirements.isSuccess ? requiredTerms(requirements.data) : null
  const relevantSkills = new Map((skills.data ?? [])
    .filter((item) => item.company === companyId && required?.has(item.name.trim().toLowerCase()))
    .map((item) => [item.id, item.name]))
  const employeeMatches = new Map()
  for (const { employee, skill } of assignments.data ?? []) {
    if (!employeeMap.has(employee) || !relevantSkills.has(skill)) continue
    const names = employeeMatches.get(employee) ?? new Set()
    names.add(relevantSkills.get(skill))
    employeeMatches.set(employee, names)
  }
  const canSeeOverlap = required?.size > 0 && skills.isSuccess && assignments.isSuccess
  const candidateQueries = [employeesQuery, departments, agentsQuery]
  const writerReady = canWrite && candidateQueries.every((query) => query.isSuccess)
  const hasCandidates = employees.length + agents.length > 0
  const busy = assign.isPending || remove.isPending || editor != null || confirm != null
  const sorted = [...(records.data ?? [])].sort((left, right) => left.rank - right.rank
    || Number(right.score) - Number(left.score) || left.id - right.id)

  async function changeAssignment(record) {
    if (!canWrite || !members.isSuccess || assign.isPending) return
    const target = record.employee != null
      ? { member_type: "employee", employee: record.employee }
      : { member_type: "ai_agent", ai_agent: record.ai_agent }
    try {
      await assign.mutateAsync({ ...target, role: record.recommended_role || null })
      toast.success("Candidate assigned to project")
    } catch (error) {
      toast.error(getApiErrorMessage(error, "Could not assign this candidate."))
    }
  }

  async function deleteRecord() {
    if (!canWrite || !confirm || remove.isPending) return
    try {
      await remove.mutateAsync(confirm.id)
      setConfirm(null)
      toast.success("Recommendation deleted")
    } catch (error) {
      toast.error(getApiErrorMessage(error, "Could not delete the recommendation."))
    }
  }

  function editClosed(saved) {
    setEditor(null)
    if (saved) toast.success("Recommendation saved")
  }

  return (
    <section className="space-y-4" aria-labelledby="ranked-candidates">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold tracking-tight" id="ranked-candidates">Ranked candidates</h2>
          <p className="mt-1 text-sm text-muted-foreground">Saved recommendations for {project.name}.</p>
        </div>
        {canWrite && (
          <button type="button" className={action} disabled={!writerReady || !hasCandidates || busy}
            onClick={() => setEditor({ record: null })}>Add recommendation</button>
        )}
      </div>
      {records.isPending && <Status>Loading recommendations…</Status>}
      {records.isError && <Status error retry={() => records.refetch()}>Could not load recommendations for this project.</Status>}
      {records.isSuccess && !sorted.length && <Status>No recommendations have been saved for this project.</Status>}
      {canWrite && writerReady && !hasCandidates && <Status>Add an employee or AI agent to this company before saving a recommendation.</Status>}
      {candidateQueries.some((query) => query.isError) && (
        <Status error retry={() => candidateQueries.filter((query) => query.isError).forEach((query) => query.refetch())}>
          Candidate details could not be loaded.
        </Status>
      )}
      {canWrite && members.isError && (
        <Status error retry={() => members.refetch()}>Could not verify project assignments. Assignment is unavailable until the team loads.</Status>
      )}
      {records.isSuccess && sorted.length > 0 && (
        <ul className="space-y-3">
          {sorted.map((record) => {
            const employee = employeeMap.get(record.employee)
            const agent = agentMap.get(record.ai_agent)
            const alreadyAssigned = (members.data ?? []).some((member) => record.employee != null
              ? member.employee === record.employee : member.ai_agent === record.ai_agent)
            return (
              <CandidateRecommendation key={record.id} record={record} employee={employee} agent={agent}
                matchedSkills={canSeeOverlap ? [...(employeeMatches.get(record.employee) ?? [])].sort() : null}
                canWrite={writerReady} assigned={alreadyAssigned} busy={busy} canAssign={members.isSuccess}
                onEdit={() => setEditor({ record })} onDelete={() => setConfirm(record)}
                onAssign={() => changeAssignment(record)} />
            )
          })}
        </ul>
      )}
      {editor && writerReady && (
        <RecommendationForm record={editor.record} projectId={project.id} employees={employees} agents={agents}
          mutation={editor.record ? update : create} onClose={editClosed} />
      )}
      <ConfirmDialog open={Boolean(confirm) && canWrite} onClose={() => !remove.isPending && setConfirm(null)}
        onConfirm={deleteRecord} title="Delete recommendation?"
        description="This removes the saved recommendation. The project and its team assignments remain in place."
        confirmText="Delete recommendation" loading={remove.isPending} />
    </section>
  )
}

function RecommendationsPage() {
  const context = useActiveCompany()
  const projectsQuery = useProjects()
  const [searchParams, setSearchParams] = useSearchParams()
  const { company, companies, membership, setActiveCompany } = context
  const projects = (projectsQuery.data ?? []).filter((project) => project.company === company?.id)
  const project = projects.find(({ id }) => String(id) === searchParams.get("project")) ?? projects[0]
  const writer = WRITER_ROLES.includes(membership?.role)

  return (
    <main className="mx-auto max-w-5xl space-y-6 pb-10">
      <header className={panel}>
        <p className="text-xs font-semibold uppercase tracking-wider text-blue-700 dark:text-blue-300">Staffing</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">Employee recommendations</h1>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted-foreground">
          Review saved rankings, check current skills and availability, and assign candidates to a project.
        </p>
        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          {company && (
            <label className="space-y-1.5 text-sm font-medium">
              <span>Active company</span>
              <select className={field} value={company.id} onChange={(event) => {
                setActiveCompany(companies.find(({ id }) => String(id) === event.target.value))
                setSearchParams({})
              }}>
                {companies.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
              </select>
            </label>
          )}
          {project && (
            <label className="space-y-1.5 text-sm font-medium">
              <span>Project</span>
              <select className={field} value={project.id} onChange={(event) => setSearchParams({ project: event.target.value })}>
                {projects.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
              </select>
            </label>
          )}
        </div>
        {project && <Link className="mt-4 inline-block text-sm font-semibold text-blue-700 dark:text-blue-300" to={`/projects/${project.id}`}>View project details</Link>}
      </header>

      {(context.isPending || (company && projectsQuery.isPending)) && <Status>Loading companies and projects…</Status>}
      {context.isError && <Status error retry={() => context.refetch()}>Could not load companies.</Status>}
      {company && projectsQuery.isError && <Status error retry={() => projectsQuery.refetch()}>Could not load projects.</Status>}
      {context.isSuccess && !company && <Status>Join or create a company to view recommendations.</Status>}
      {company && projectsQuery.isSuccess && !project && <Status>This company has no projects.</Status>}
      {company && context.membershipQuery.isError && (
        <Status error retry={() => context.membershipQuery.refetch()}>Could not verify your company role. Write actions are unavailable.</Status>
      )}
      {company && project && <ProjectRecommendations key={project.id} companyId={company.id} project={project} canWrite={writer} />}
    </main>
  )
}

export { RecommendationsPage }
