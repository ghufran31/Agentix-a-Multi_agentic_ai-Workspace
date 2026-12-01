import { useState } from "react"
import { Link } from "react-router-dom"
import { ArrowRight, Bot, Building2, CalendarDays, FileText, FolderKanban, Plug, UserPlus, Users } from "lucide-react"
import { useActiveCompany } from "@/api/companies"
import { useDashboardAnalytics } from "@/api/dashboard"
import { WorkspaceCompanySelect } from "@/components/layout/WorkspaceCompanySelect"
import { AVAILABILITY_LABELS, EMPLOYMENT_LABELS, ROLE_LABELS, WRITER_ROLES } from "@/lib/constants"
import {
  AvailabilityDonut, DashboardLink, DashboardPanel, DistributionBars,
  IntegrationList, MetricCard, ProjectSummaryList,
} from "./DashboardWidgets"
import { humanize, muted, surface } from "./dashboardPresentation"

const metrics = [
  { key: "employees", label: "Employees", icon: Users, to: "/workforce/employees" },
  { key: "departments", label: "Departments", icon: Building2, to: "/workforce/departments" },
  { key: "projects", label: "Projects", icon: FolderKanban, to: "/projects" },
  { key: "documents", label: "Documents", icon: FileText, to: "/documents" },
]
const createActions = [
  { label: "Add employee", to: "/workforce/employees", icon: UserPlus },
  { label: "Create department", to: "/workforce/departments", icon: Building2 },
  { label: "Create project", to: "/projects", icon: FolderKanban },
  { label: "Upload document", to: "/documents", icon: FileText },
]
const workloadLabels = {
  under_50: "Below 50",
  from_50_to_99: "50 to below 100",
  at_least_100: "100 or above",
  unknown: "Unknown",
}

function distribution(rows, labels = {}) {
  return rows.map(({ key, count }) => ({ id: key, label: labels[key] ?? humanize(key), count }))
}

function DashboardLoading() {
  return (
    <div role="status" aria-label="Loading dashboard analytics" className="space-y-4">
      <div className="grid gap-3 min-[420px]:grid-cols-2 xl:grid-cols-4">
        {metrics.map(({ key }) => <div key={key} className={`${surface} h-36 animate-pulse motion-reduce:animate-none`}><div className="h-3 w-1/2 rounded-full bg-neutral-100 dark:bg-white/10" /><div className="mt-5 h-9 w-1/3 rounded-lg bg-neutral-100 dark:bg-white/10" /></div>)}
      </div>
      <div className={`${surface} h-48 animate-pulse motion-reduce:animate-none`} />
    </div>
  )
}

function LoadError({ message, retry }) {
  return <section className={surface} role="alert"><p>{message}</p>
    <button type="button" className="mt-3 rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800" onClick={() => retry()}>Retry</button>
  </section>
}

function WorkspaceActions({ companyId, canWrite }) {
  const actions = canWrite ? createActions.map((action) => ({ ...action, to: `${action.to}?create=1&company=${companyId}` })) : []
  actions.push({ label: canWrite ? "Manage integrations" : "View integrations", to: "/integrations", icon: Plug })
  return (
    <DashboardPanel title="Quick actions">
      <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
        {actions.map(({ label, to, icon: Icon }) => (
          <Link key={label} to={to} className="flex items-center gap-2 rounded-xl border border-neutral-200 px-3 py-2.5 text-sm font-medium hover:bg-neutral-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600 motion-safe:transition-colors dark:border-white/10 dark:hover:bg-white/5"><Icon size={17} aria-hidden="true" className="shrink-0 text-blue-700 dark:text-blue-300" />{label}</Link>
        ))}
      </div>
    </DashboardPanel>
  )
}

function DashboardAnalytics({ data }) {
  return (
    <>
      <div className="grid gap-3 min-[420px]:grid-cols-2 xl:grid-cols-4">
        {metrics.map(({ key, ...metric }) => <MetricCard key={key} {...metric} value={data.totals[key]} />)}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <DashboardPanel title="Employees by department">
          <DistributionBars rows={data.department_distribution.map(({ id, name, count }) => ({ id, label: name, count }))} empty="No employees have been added to departments." />
        </DashboardPanel>
        <DashboardPanel title="Employee availability">
          <AvailabilityDonut rows={distribution(data.availability_distribution, AVAILABILITY_LABELS)} />
        </DashboardPanel>
        <DashboardPanel title="Project status">
          <DistributionBars rows={distribution(data.project_status_distribution)} empty="No project status data." />
        </DashboardPanel>
        <DashboardPanel title="Employee workload" description="Based on recorded workload in employee profiles.">
          <DistributionBars rows={distribution(data.workload_distribution, workloadLabels)} empty="No employees to report." />
        </DashboardPanel>
        <DashboardPanel title="Employment status">
          <DistributionBars rows={distribution(data.employment_distribution, EMPLOYMENT_LABELS)} empty="No employees to report." />
        </DashboardPanel>
        <DashboardPanel title="Document indexing" action={<DashboardLink to="/documents">Documents</DashboardLink>}>
          <DistributionBars rows={[
            { id: "indexed", label: "Indexed", count: data.document_indexing.indexed },
            { id: "stale", label: "Needs re-indexing", count: data.document_indexing.stale },
            { id: "not_indexed", label: "Not indexed", count: data.document_indexing.not_indexed },
          ]} empty="No documents to index." />
        </DashboardPanel>
        <DashboardPanel title="Recent projects" action={<DashboardLink to="/projects">All projects</DashboardLink>}>
          <ProjectSummaryList projects={data.recent_projects} empty="No projects yet." />
        </DashboardPanel>
        <DashboardPanel title="Upcoming deadlines">
          <ProjectSummaryList projects={data.upcoming_deadlines} empty="No upcoming project deadlines." />
        </DashboardPanel>
        <DashboardPanel title="Connected integrations" action={<DashboardLink to="/integrations">Integrations</DashboardLink>}>
          <IntegrationList integrations={data.connected_integrations} />
        </DashboardPanel>
        <section className={`${surface} flex flex-col items-start justify-between gap-4 bg-[#f8faff] dark:bg-neutral-900`}>
          <div>
            <span className="inline-grid h-10 w-10 place-items-center rounded-xl bg-blue-50 text-blue-700 dark:bg-blue-500/15 dark:text-blue-300"><Bot size={20} aria-hidden="true" /></span>
            <h2 className="mt-3 text-lg font-semibold tracking-tight">AI Workspace</h2>
            <p className={`mt-1 ${muted}`}>Open your dedicated workspace for AI agents.</p>
          </div>
          <Link to="/agents" className="inline-flex items-center gap-2 rounded-xl bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 focus-visible:outline focus-visible:outline-offset-4 focus-visible:outline-blue-600">Open AI Workspace <ArrowRight aria-hidden="true" size={16} /></Link>
        </section>
      </div>
    </>
  )
}

export function ManualDashboardPage() {
  const active = useActiveCompany()
  const analytics = useDashboardAnalytics(active.company?.id)
  const role = active.membershipQuery.isSuccess ? active.membership?.role : null
  const [today] = useState(() => new Intl.DateTimeFormat(undefined, { dateStyle: "full" }).format(new Date()))
  return (
    <div className="space-y-5 text-neutral-950 dark:text-neutral-100">
      <header className="flex flex-wrap items-end justify-between gap-4 py-2">
        <div>
          <p className={`mb-2 flex items-center gap-2 ${muted}`}><CalendarDays size={16} aria-hidden="true" />{today}</p>
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Workspace overview</h1>
          {active.company && <p className="mt-2 text-sm font-medium">{active.company.name}{role && <span className={`ml-2 ${muted}`}>· {ROLE_LABELS[role] ?? humanize(role)} access</span>}</p>}
          {active.membershipQuery.isError && <button type="button" className="mt-2 text-sm text-blue-700 underline dark:text-blue-300" onClick={() => active.membershipQuery.refetch()}>Retry role lookup</button>}
        </div>
        {active.company && <WorkspaceCompanySelect companies={active.companies} company={active.company} onChange={active.setActiveCompany} />}
      </header>
      {active.isError ? <LoadError message="The company list could not be loaded." retry={active.refetch} />
        : active.isPending ? <DashboardLoading />
          : !active.company ? <DashboardPanel title="No company workspace yet" description="Create a company to view its dashboard."><DashboardLink to="/company">Company management</DashboardLink></DashboardPanel>
            : analytics.isError ? <LoadError message="Dashboard analytics could not be loaded." retry={analytics.refetch} />
              : analytics.isPending ? <DashboardLoading /> : (
                <>
                  <WorkspaceActions companyId={active.company.id} canWrite={WRITER_ROLES.includes(role)} />
                  <DashboardAnalytics data={analytics.data} />
                </>
              )}
    </div>
  )
}
