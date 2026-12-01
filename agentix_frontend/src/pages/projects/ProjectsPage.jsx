import { useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { useActiveCompany } from "@/api/companies"
import { useCreateProject, useProjects } from "@/api/projects"
import { useCreateEntry } from "@/lib/useCreateEntry"
import { WRITER_ROLES } from "@/lib/constants"
import { toast } from "sonner"
import { field, muted, primary, ProjectForm, QueryState, surface, title } from "./ProjectUi"
import { displayDate, readable } from "./projectPresentation"

function CompanyProjects({ company, membership, membershipQuery }) {
  const query = useProjects()
  const create = useCreateProject()
  const navigate = useNavigate()
  const [manualAdding, setAdding] = useState(false)
  const entry = useCreateEntry(company.id)
  const adding = manualAdding || entry.requested
  const [search, setSearch] = useState("")
  const canWrite = membershipQuery.isSuccess && WRITER_ROLES.includes(membership?.role)
  const projects = (query.data ?? []).filter((project) => project.company === company.id)
  const keyword = search.trim().toLowerCase()
  const visible = projects.filter((project) =>
    [project.name, project.description, readable(project.status)].some((value) =>
      value?.toLowerCase().includes(keyword)))

  async function add(payload) {
    const project = await create.mutateAsync(payload)
    toast.success("Project created")
    navigate(`/projects/${project.id}`)
  }

  return (
    <div className="space-y-5">
      {membershipQuery.isError && <div className={surface}><QueryState query={membershipQuery} label="project permissions" /></div>}
      {adding && canWrite && <ProjectForm companyId={company.id} onCancel={() => { setAdding(false); entry.dismiss() }} onSave={add} />}
      <section className={surface} aria-label="Project directory">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">Project directory</h2>
            <p className={muted}>{company.name}</p>
          </div>
          {canWrite && !adding && <button type="button" className={primary} onClick={() => setAdding(true)}>New project</button>}
        </div>
        {query.isPending || query.isError ? (
          <div className="mt-5"><QueryState query={query} label="projects" /></div>
        ) : projects.length ? (
          <>
            <label className="mt-4 block max-w-xs text-sm font-medium">
              Search projects
              <input type="search" className={field} value={search} onChange={(event) => setSearch(event.target.value)} />
            </label>
            {visible.length ? (
              <ul className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {visible.map((project) => (
                  <li key={project.id}>
                    <Link className="block h-full rounded-2xl border border-black/10 p-4 transition hover:bg-neutral-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600 dark:border-white/10 dark:hover:bg-white/5"
                      to={`/projects/${project.id}`}>
                      <h3 className="break-words font-semibold">{project.name}</h3>
                      {project.description && <p className={`mt-1 line-clamp-2 ${muted}`}>{project.description}</p>}
                      <dl className={`mt-4 grid gap-1 ${muted}`}>
                        <div className="flex justify-between gap-2"><dt>Status</dt><dd className="capitalize">{readable(project.status)}</dd></div>
                        <div className="flex justify-between gap-2"><dt>Priority</dt><dd className="capitalize">{readable(project.priority)}</dd></div>
                        <div className="flex justify-between gap-2"><dt>Deadline</dt><dd>{displayDate(project.deadline)}</dd></div>
                      </dl>
                    </Link>
                  </li>
                ))}
              </ul>
            ) : <p className={`mt-5 ${muted}`}>No projects match your search.</p>}
          </>
        ) : <p className={`mt-5 ${muted}`}>This company has no projects yet.</p>}
      </section>
    </div>
  )
}

export function ProjectsPage() {
  const active = useActiveCompany()
  return (
    <div className="mx-auto max-w-6xl space-y-6 pb-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className={title}>Projects</h1>
          <p className={`mt-2 ${muted}`}>Manage deadlines, requirements and team assignments.</p>
        </div>
        {active.company && <label className="w-full max-w-xs text-sm font-medium">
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
