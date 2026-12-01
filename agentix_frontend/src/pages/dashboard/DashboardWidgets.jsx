import { ArrowUpRight, Plug } from "lucide-react"
import { Link } from "react-router-dom"
import { ProviderLogo } from "@/components/integrations/ProviderLogo"
import { humanize, muted, surface } from "./dashboardPresentation"

const palette = ["#2563eb", "#0f766e", "#7c3aed", "#b45309", "#64748b"]
const knownProviders = new Set(["gmail", "google_calendar", "google_drive", "google_docs", "google_sheets", "trello", "github", "notion", "discord"])

function deadlineLabel(date) {
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" })
    .format(new Date(date))
}

export function DashboardPanel({ title, description, children, action }) {
  return (
    <section className={surface}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
          {description && <p className={`mt-1 ${muted}`}>{description}</p>}
        </div>
        {action}
      </div>
      <div className="mt-5">{children}</div>
    </section>
  )
}

export function DashboardLink({ to, children }) {
  return <Link to={to} className="inline-flex items-center gap-1 rounded-sm text-sm font-semibold text-blue-700 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-blue-600 dark:text-blue-300">{children}<ArrowUpRight aria-hidden="true" size={14} /></Link>
}

export function MetricCard({ label, value, icon: Icon, to }) {
  return (
    <article className={surface}>
      <div className="flex items-center justify-between gap-3">
        <h2 className={`font-medium ${muted}`}>{label}</h2>
        <span className="rounded-xl bg-blue-50 p-2 text-blue-700 dark:bg-blue-500/15 dark:text-blue-300"><Icon size={18} aria-hidden="true" /></span>
      </div>
      <p className="mb-4 mt-3 text-4xl font-semibold tracking-tight tabular-nums">{value.toLocaleString()}</p>
      <DashboardLink to={to}>View {label.toLowerCase()}</DashboardLink>
    </article>
  )
}

export function DashboardEmpty({ children }) {
  return <p className={`rounded-2xl bg-neutral-50 px-4 py-4 dark:bg-white/5 ${muted}`}>{children}</p>
}

export function DistributionBars({ rows, empty }) {
  if (!rows.some(({ count }) => count > 0)) return <DashboardEmpty>{empty}</DashboardEmpty>
  const max = Math.max(...rows.map(({ count }) => count), 1)
  return (
    <ul className="max-h-72 space-y-3 overflow-y-auto pr-1">
      {rows.map(({ id, label, count }) => (
        <li key={id} className="space-y-1">
          <div className="flex items-start justify-between gap-3 text-sm">
            <span className="min-w-0 break-words">{label}</span><span className="shrink-0 font-semibold tabular-nums">{count.toLocaleString()}</span>
          </div>
          <div aria-hidden="true" className="h-2 rounded-full bg-neutral-100 dark:bg-white/10">
            <div style={{ width: `${count / max * 100}%` }} className="h-full rounded-full bg-blue-600 dark:bg-blue-400" />
          </div>
        </li>
      ))}
    </ul>
  )
}

export function AvailabilityDonut({ rows }) {
  const total = rows.reduce((sum, { count }) => sum + count, 0)
  if (!total) return <DashboardEmpty>No employees to report.</DashboardEmpty>

  const segments = rows.map(({ count }, index) => ({
    length: count / total * 100,
    offset: rows.slice(0, index).reduce((sum, row) => sum + row.count, 0) / total * 100,
  }))
  return (
    <div className="flex flex-wrap items-center justify-center gap-5 sm:justify-start">
      <div className="relative grid h-36 w-36 shrink-0 place-items-center">
        <svg aria-hidden="true" viewBox="0 0 100 100" className="absolute inset-0 h-full w-full -rotate-90">
          <circle cx="50" cy="50" r="42" fill="none" strokeWidth="10" className="stroke-neutral-100 dark:stroke-neutral-800" />
          {segments.map(({ length, offset }, index) => length > 0 && (
            <circle key={rows[index].id} cx="50" cy="50" r="42" pathLength="100" fill="none" strokeWidth="10"
              stroke={palette[index % palette.length]} strokeDasharray={`${length} ${100 - length}`} strokeDashoffset={-offset} />
          ))}
        </svg>
        <div className="text-center"><p className="text-2xl font-semibold tabular-nums">{total.toLocaleString()}</p><p className="text-xs text-neutral-600 dark:text-neutral-400">Employees</p></div>
      </div>
      <ul className="min-w-36 flex-1 space-y-2">
        {rows.map(({ id, label, count }, index) => (
          <li key={id} className="flex justify-between gap-2 text-sm">
            <span className="flex items-center gap-2"><span aria-hidden="true" className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: palette[index % palette.length] }} />{label}</span>
            <span className="shrink-0 font-semibold tabular-nums">{count.toLocaleString()}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function ProjectSummaryList({ projects, empty }) {
  if (!projects.length) return <DashboardEmpty>{empty}</DashboardEmpty>
  return (
    <ul className="divide-y divide-neutral-100 dark:divide-white/10">
      {projects.map((project) => (
        <li key={project.id} className="flex flex-wrap items-center justify-between gap-2 py-3 first:pt-0 last:pb-0">
          <div className="min-w-0 break-words">
            <DashboardLink to={`/projects/${project.id}`}>{project.name}</DashboardLink>
            {project.deadline && <p className={`mt-1 ${muted}`}>Due {deadlineLabel(project.deadline)}</p>}
          </div>
          <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${project.status === "active" ? "bg-emerald-50 text-emerald-800 dark:bg-emerald-400/15 dark:text-emerald-200" : "bg-neutral-100 text-neutral-700 dark:bg-white/10 dark:text-neutral-200"}`}>{humanize(project.status)}</span>
        </li>
      ))}
    </ul>
  )
}

export function IntegrationList({ integrations }) {
  if (!integrations.length) return <DashboardEmpty>No connected integrations.</DashboardEmpty>
  return (
    <ul className="max-h-72 divide-y divide-neutral-100 overflow-y-auto dark:divide-white/10">
      {integrations.map(({ id, provider, account_name: account }) => {
        const providerId = provider.trim().toLowerCase().replace(/[ -]+/g, "_")
        return (
          <li key={id} className="flex items-center gap-3 py-3 first:pt-0 last:pb-0">
            {knownProviders.has(providerId) ? <ProviderLogo providerId={providerId} />
              : <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-neutral-100 dark:bg-white/10"><Plug size={18} aria-hidden="true" /></span>}
            <div className="min-w-0 break-words"><p className="text-sm font-medium">{provider === providerId ? humanize(provider) : provider}</p>{account && <p className={muted}>{account}</p>}</div>
          </li>
        )
      })}
    </ul>
  )
}
