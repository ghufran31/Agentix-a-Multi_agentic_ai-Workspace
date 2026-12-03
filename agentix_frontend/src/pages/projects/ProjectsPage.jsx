import { useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { useActiveCompany } from "@/api/companies"
import { useCreateProject, useProjects } from "@/api/projects"
import { useCreateEntry } from "@/lib/useCreateEntry"
import { PRIORITIES, PROJECT_STATUSES, WRITER_ROLES } from "@/lib/constants"
import { toast } from "sonner"
import { ArrowUpRight, CalendarClock, CircleCheck, Folder, LayoutGrid, List, Plus, Search, Zap } from "lucide-react"
import { field, muted, primary, ProjectBadge, ProjectDeadline, ProjectForm, QueryState, secondary, surface, title } from "./ProjectUi"
import { filterProjects, projectOptions, projectStats, readable } from "./projectPresentation"

const initialFilters = { search: "", status: "", priority: "", sort: "recent" }
const statFields = [
  ["total", "Total projects", Folder], ["active", "Active", Zap],
  ["completed", "Completed", CircleCheck], ["overdue", "Overdue", CalendarClock],
]

function ProjectCard({ project }) {
  return <li>
    <Link className="pj-card" to={`/projects/${project.id}`}>
      <span className="pj-card-icon"><Folder size={19} aria-hidden="true" /></span>
      <div className="pj-card-copy">
        <h3>{project.name}</h3>
        {project.description && <p>{project.description}</p>}
      </div>
      <ArrowUpRight className="pj-card-arrow" size={17} aria-hidden="true" />
      <div className="pj-card-badges">
        <ProjectBadge value={project.status} />
        <ProjectBadge value={project.priority} kind="priority" />
      </div>
      <ProjectDeadline value={project.deadline} status={project.status} />
    </Link>
  </li>
}

function CompanyProjects({ company, membership, membershipQuery }) {
  const query = useProjects()
  const create = useCreateProject()
  const navigate = useNavigate()
  const [manualAdding, setAdding] = useState(false)
  const entry = useCreateEntry(company.id)
  const adding = manualAdding || entry.requested
  const [filters, setFilters] = useState(initialFilters)
  const [view, setView] = useState("grid")
  const canWrite = membershipQuery.isSuccess && WRITER_ROLES.includes(membership?.role)
  const projects = (query.data ?? []).filter((project) => project.company === company.id)
  const visible = filterProjects(projects, filters)
  const stats = projectStats(projects)
  const change = key => ({ value: filters[key], onChange: event =>
    setFilters(current => ({ ...current, [key]: event.target.value })) })

  async function add(payload) {
    const project = await create.mutateAsync(payload)
    toast.success("Project created")
    navigate(`/projects/${project.id}`)
  }

  return (
    <div className="space-y-5">
      {membershipQuery.isError && <div className={surface}><QueryState query={membershipQuery} label="project permissions" /></div>}
      {query.isSuccess && <dl className="pj-stats" aria-label="Project statistics">
        {statFields.map(([key, label, Icon]) => <div key={key} data-stat={key}>
          <dt><Icon size={15} aria-hidden="true" />{label}</dt><dd>{stats[key]}</dd>
        </div>)}
      </dl>}
      {adding && canWrite && <ProjectForm companyId={company.id} onCancel={() => { setAdding(false); entry.dismiss() }} onSave={add} />}
      <section aria-label="Project directory">
        <div className="pj-directory-heading">
          <div>
            <h2 className="pj-section-title">Project directory</h2>
            {query.isSuccess && <p className={muted} aria-live="polite">{visible.length} of {projects.length} projects</p>}
          </div>
          {canWrite && !adding && <button type="button" className={primary} onClick={() => setAdding(true)}>
            <Plus size={16} aria-hidden="true" /> New project
          </button>}
        </div>
        {query.isPending || query.isError ? (
          <div className="mt-5"><QueryState query={query} label="projects" /></div>
        ) : projects.length ? (
          <>
            <div className="pj-toolbar">
              <label className="pj-search">
                <span className="sr-only">Search projects</span><Search size={16} aria-hidden="true" />
                <input type="search" placeholder="Search projects" {...change("search")} />
              </label>
              <div className="pj-filters">
                <select aria-label="Filter by status" className={field} {...change("status")}>
                  <option value="">All statuses</option>
                  {projectOptions(projects, "status", PROJECT_STATUSES).map(value => <option key={value} value={value}>{readable(value)}</option>)}
                </select>
                <select aria-label="Filter by priority" className={field} {...change("priority")}>
                  <option value="">All priorities</option>
                  {projectOptions(projects, "priority", PRIORITIES).map(value => <option key={value} value={value}>{readable(value)}</option>)}
                </select>
                <select aria-label="Sort projects" className={field} {...change("sort")}>
                  <option value="recent">Newest first</option><option value="deadline">Nearest deadline</option><option value="name">Name A–Z</option>
                </select>
              </div>
              <div className="pj-segment" role="group" aria-label="Project view">
                <button type="button" aria-label="Grid view" aria-pressed={view === "grid"} onClick={() => setView("grid")}><LayoutGrid size={17} /></button>
                <button type="button" aria-label="List view" aria-pressed={view === "list"} onClick={() => setView("list")}><List size={18} /></button>
              </div>
            </div>
            {visible.length ? (
              <ul className="pj-directory" data-view={view}>
                {visible.map(project => <ProjectCard key={project.id} project={project} />)}
              </ul>
            ) : <div className="pj-empty"><p>No projects match these filters.</p>
              <button className={secondary} onClick={() => setFilters(initialFilters)}>Clear filters</button></div>}
          </>
        ) : <div className="pj-empty"><Folder size={24} aria-hidden="true" /><p>This company has no projects yet.</p></div>}
      </section>
    </div>
  )
}

export function ProjectsPage() {
  const active = useActiveCompany()
  return (
    <div className="pj-workspace">
      <header className="pj-hero">
        <div>
          <h1 className={title}>Projects</h1>
          <p className={muted}>Track deadlines, shape requirements, and bring your team together.</p>
        </div>
        {active.company && <label className="pj-company text-sm font-medium">
          Active company
          <select className={field} value={active.company.id}
            onChange={(event) => active.setActiveCompany(active.companies.find(({ id }) => String(id) === event.target.value))}>
            {active.companies.map((company) => <option key={company.id} value={company.id}>{company.name}</option>)}
          </select>
        </label>}
      </header>
      {active.isPending || active.isError ? <div className={surface}><QueryState query={active} label="companies" /></div> :
        active.company ? <CompanyProjects key={active.company.id} {...active} /> :
          <div className={surface}><p className={muted}>Create or join a company to manage projects.</p></div>}
    </div>
  )
}
