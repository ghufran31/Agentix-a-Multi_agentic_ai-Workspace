
import { useNavigate, useLocation } from "react-router-dom"
import {
  Users,
  FolderKanban,
  Bot,
  FileText,
  ArrowRight,
  Briefcase,
  Sparkles,
  Plus,
  Activity,
  Building2
} from "lucide-react"

import { useAuthStore } from "@/stores/authStore"
import { useCompanies } from "@/api/companies"
import { useEmployees } from "@/api/workforce"
import { useProjects } from "@/api/projects"
import { useAgents } from "@/api/agents"
import { useDocuments } from "@/api/documents"

import { PageHeader } from "@/components/shared/PageHeader"
import { Card, CardContent } from "@/components/ui/Card"
import { Button } from "@/components/ui/Button"
import { Skeleton } from "@/components/ui/Skeleton"
import { formatDate } from "@/lib/utils"
import { Robot3D } from "@/components/3d/Robot3D"

function DashboardPage() {
  const user = useAuthStore((s) => s.user)
  const navigate = useNavigate()
  const location = useLocation()

  const isAgentDashboard = location.pathname.startsWith("/agents")
  const basePath = isAgentDashboard ? "/agents" : ""

  const goTo = (path) => navigate(`${basePath}${path}`)

  const { data: companies = [], isLoading: loadingCompanies } = useCompanies()
  const { data: employees = [], isLoading: loadingEmployees } = useEmployees()
  const { data: projects = [], isLoading: loadingProjects } = useProjects()
  const { data: agents = [], isLoading: loadingAgents } = useAgents()
  const { data: documents = [] } = useDocuments()

  const company = companies?.[0]

  const isLoading =
    loadingCompanies ||
    loadingEmployees ||
    loadingProjects ||
    loadingAgents

  const stats = [
    {
      label: "Total Employees",
      value: employees.length,
      icon: Users,
      color: "text-blue-500",
      background: "bg-blue-500/10",
      description: "Workforce members",
      path: "/workforce/employees"
    },
    {
      label: "Active Projects",
      value: projects.length,
      icon: FolderKanban,
      color: "text-indigo-500",
      background: "bg-indigo-500/10",
      description: "Managed projects",
      path: "/projects"
    },
    {
      label: "AI Agents",
      value: agents.length,
      icon: Bot,
      color: "text-violet-500",
      background: "bg-violet-500/10",
      description: "Intelligent assistants",
      path: "/"
    },
    {
      label: "Documents",
      value: documents.length,
      icon: FileText,
      color: "text-emerald-500",
      background: "bg-emerald-500/10",
      description: "Stored documents",
      path: "/documents"
    }
  ]

  const recentProjects = [...projects]
    .sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
    .slice(0, 4)

  const recentAgents = [...agents]
    .sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
    .slice(0, 4)

  const greeting = () => {
    const hour = new Date().getHours()

    if (hour < 12) return "Good morning"
    if (hour < 18) return "Good afternoon"
    return "Good evening"
  }

  return (
    <div className="mx-auto w-full max-w-[1600px] space-y-8 pb-10">

      <PageHeader
        title={`${greeting()}, ${user?.first_name || user?.username || "User"}`}
        description="Here's what's happening across your workspace today."
      />

      {/* HERO SECTION */}

      <section className="relative isolate min-h-[300px] overflow-hidden rounded-2xl border border-slate-800 bg-[#080d1a] shadow-xl md:min-h-[330px]">

        <div className="absolute inset-0 bg-gradient-to-r from-[#101936] via-[#080d1a] to-[#17102f]" />

        <div className="absolute -right-20 -top-32 h-80 w-80 rounded-full bg-indigo-500/20 blur-[100px]" />
        <div className="absolute -bottom-32 left-1/3 h-72 w-72 rounded-full bg-violet-500/15 blur-[100px]" />

        <div className="absolute inset-0 opacity-[0.08]">
          <div
            className="h-full w-full"
            style={{
              backgroundImage:
                "linear-gradient(rgba(255,255,255,.2) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.2) 1px, transparent 1px)",
              backgroundSize: "35px 35px"
            }}
          />
        </div>

        <div className="absolute right-0 top-0 h-full w-full md:w-[55%]">
          <Robot3D />
        </div>

        <div className="relative z-10 flex min-h-[300px] items-center p-7 sm:p-9 md:min-h-[330px] md:p-12">
          <div className="max-w-xl">

            <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-cyan-400/20 bg-cyan-400/10 px-3 py-1.5 text-xs font-semibold tracking-wide text-cyan-300">
              <Sparkles className="h-3.5 w-3.5" />
              AI POWERED WORKSPACE
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]" />
            </div>

            <h2 className="mb-3 text-3xl font-bold leading-tight tracking-tight text-white sm:text-4xl md:text-5xl">
              {company?.name || "Welcome to Agentix"}
            </h2>

            <p className="mb-7 max-w-md text-sm leading-6 text-slate-300 sm:text-base">
              {company?.description ||
                "Bring your workforce, projects and intelligent AI agents together in one powerful workspace."}
            </p>

            <div className="flex flex-wrap items-center gap-3">
              <Button
                onClick={() => goTo("/company")}
                className="h-11 bg-cyan-400 px-5 font-semibold text-slate-950 shadow-lg shadow-cyan-500/10 hover:bg-cyan-300"
              >
                <Building2 className="mr-2 h-4 w-4" />
                {company ? "View Company" : "Create Company"}
                <ArrowRight className="ml-2 h-4 w-4" />
              </Button>

              <button
                type="button"
                onClick={() => goTo("/")}
                className="inline-flex h-11 items-center gap-2 rounded-lg border border-white/15 bg-white/5 px-5 text-sm font-medium text-white transition-colors hover:bg-white/10"
              >
                <Bot className="h-4 w-4" />
                Explore AI Agents
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* STATISTICS */}

      {company && (
        <>
          <section className="space-y-4">

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-lg font-bold tracking-tight text-foreground">
                  Workspace Overview
                </h3>
                <p className="mt-1 text-sm text-muted-foreground">
                  A quick look at your workspace performance
                </p>
              </div>

              <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/5 px-3 py-1.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
                <Activity className="h-3.5 w-3.5" />
                Workspace Active
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {stats.map((stat) => {
                const Icon = stat.icon

                return (
                  <Card
                    key={stat.label}
                    onClick={() => goTo(stat.path)}
                    className="group cursor-pointer border border-border bg-card shadow-sm transition-all duration-300 hover:-translate-y-1 hover:border-primary/40 hover:shadow-lg"
                  >
                    <CardContent className="p-5 sm:p-6">

                      <div className="mb-5 flex items-center justify-between">
                        <div className={`flex h-12 w-12 items-center justify-center rounded-xl ${stat.background}`}>
                          <Icon className={`h-6 w-6 ${stat.color}`} />
                        </div>

                        <ArrowRight className="h-4 w-4 text-muted-foreground opacity-0 transition-all group-hover:translate-x-1 group-hover:opacity-100" />
                      </div>

                      <p className="text-sm font-medium text-muted-foreground">
                        {stat.label}
                      </p>

                      {isLoading ? (
                        <Skeleton className="mt-2 h-9 w-16" />
                      ) : (
                        <h3 className="mt-1 text-3xl font-bold tracking-tight text-foreground">
                          {stat.value}
                        </h3>
                      )}

                      <p className="mt-2 text-xs text-muted-foreground">
                        {stat.description}
                      </p>

                    </CardContent>
                  </Card>
                )
              })}
            </div>
          </section>

          {/* RECENT ACTIVITY */}

          <section className="grid grid-cols-1 gap-6 xl:grid-cols-2">

            {/* PROJECTS */}

            <Card className="overflow-hidden border border-border bg-card shadow-sm">

              <div className="flex items-center justify-between gap-3 border-b border-border p-5 sm:p-6">
                <div>
                  <div className="flex items-center gap-2">
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500/10">
                      <Briefcase className="h-4.5 w-4.5 text-indigo-500" />
                    </div>

                    <h3 className="font-bold text-foreground">
                      Recent Projects
                    </h3>
                  </div>

                  <p className="mt-2 text-xs text-muted-foreground">
                    Latest projects in your workspace
                  </p>
                </div>

                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => goTo("/projects")}
                  className="text-primary"
                >
                  View All
                  <ArrowRight className="ml-1 h-4 w-4" />
                </Button>
              </div>

              <div className="divide-y divide-border">
                {loadingProjects ? (
                  [...Array(3)].map((_, i) => (
                    <div key={i} className="flex items-center gap-4 p-5">
                      <Skeleton className="h-11 w-11 rounded-xl" />
                      <div className="flex-1 space-y-2">
                        <Skeleton className="h-4 w-1/2" />
                        <Skeleton className="h-3 w-1/3" />
                      </div>
                    </div>
                  ))
                ) : recentProjects.length === 0 ? (
                  <div className="p-10 text-center">
                    <FolderKanban className="mx-auto mb-3 h-8 w-8 text-muted-foreground/50" />
                    <p className="text-sm font-medium text-foreground">
                      No projects yet
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Your recently created projects will appear here.
                    </p>
                  </div>
                ) : (
                  recentProjects.map((project) => (
                    <button
                      type="button"
                      key={project.id}
                      onClick={() => goTo(`/projects/${project.id}`)}
                      className="flex w-full items-center gap-4 p-4 text-left transition-colors hover:bg-muted/50 sm:px-6"
                    >
                      <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-indigo-500/10">
                        <FolderKanban className="h-5 w-5 text-indigo-500" />
                      </div>

                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-semibold text-foreground">
                          {project.name}
                        </p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          Created {formatDate(project.created_at)}
                        </p>
                      </div>

                      <div className="flex shrink-0 items-center gap-2">
                        <span className="rounded-md border border-indigo-500/20 bg-indigo-500/10 px-2 py-1 text-[10px] font-semibold capitalize text-indigo-500">
                          {project.status || "Pending"}
                        </span>
                        <ArrowRight className="hidden h-4 w-4 text-muted-foreground sm:block" />
                      </div>
                    </button>
                  ))
                )}
              </div>
            </Card>

            {/* AI AGENTS */}

            <Card className="overflow-hidden border border-border bg-card shadow-sm">

              <div className="flex items-center justify-between gap-3 border-b border-border p-5 sm:p-6">
                <div>
                  <div className="flex items-center gap-2">
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-violet-500/10">
                      <Bot className="h-5 w-5 text-violet-500" />
                    </div>

                    <h3 className="font-bold text-foreground">
                      AI Agents
                    </h3>
                  </div>

                  <p className="mt-2 text-xs text-muted-foreground">
                    Your recently created intelligent agents
                  </p>
                </div>

                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => goTo("/")}
                  className="text-primary"
                >
                  View All
                  <ArrowRight className="ml-1 h-4 w-4" />
                </Button>
              </div>

              <div className="divide-y divide-border">
                {loadingAgents ? (
                  [...Array(3)].map((_, i) => (
                    <div key={i} className="flex items-center gap-4 p-5">
                      <Skeleton className="h-11 w-11 rounded-xl" />
                      <div className="flex-1 space-y-2">
                        <Skeleton className="h-4 w-1/2" />
                        <Skeleton className="h-3 w-1/3" />
                      </div>
                    </div>
                  ))
                ) : recentAgents.length === 0 ? (
                  <div className="p-10 text-center">
                    <Bot className="mx-auto mb-3 h-8 w-8 text-muted-foreground/50" />
                    <p className="text-sm font-medium text-foreground">
                      No AI agents yet
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Your AI agents will appear here once created.
                    </p>
                  </div>
                ) : (
                  recentAgents.map((agent) => (
                    <div
                      key={agent.id}
                      className="flex items-center gap-4 p-4 transition-colors hover:bg-muted/50 sm:px-6"
                    >
                      <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-violet-500/10">
                        <Bot className="h-5 w-5 text-violet-500" />
                      </div>

                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-semibold text-foreground">
                          {agent.name}
                        </p>
                        <p className="mt-1 truncate text-xs text-muted-foreground">
                          {agent.agent_type || "General Agent"}
                        </p>
                      </div>

                      <span
                        className={`shrink-0 rounded-full px-2.5 py-1 text-[10px] font-semibold capitalize ${
                          agent.status === "active"
                            ? "border border-emerald-500/20 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                            : "border border-border bg-muted text-muted-foreground"
                        }`}
                      >
                        {agent.status || "Inactive"}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </Card>

          </section>
        </>
      )}

      {/* EMPTY COMPANY STATE */}

      {!company && !loadingCompanies && (
        <Card className="border border-dashed border-border bg-card">
          <CardContent className="flex flex-col items-center px-6 py-12 text-center">
            <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-primary/10">
              <Building2 className="h-8 w-8 text-primary" />
            </div>

            <h3 className="text-xl font-bold text-foreground">
              Set up your workspace
            </h3>

            <p className="mt-2 max-w-md text-sm leading-6 text-muted-foreground">
              Create your company profile to start managing employees,
              projects, documents and AI agents from one place.
            </p>

            <Button
              onClick={() => goTo("/company")}
              className="mt-6"
            >
              <Plus className="mr-2 h-4 w-4" />
              Create Your Company
            </Button>
          </CardContent>
        </Card>
      )}

    </div>
  )
}

export { DashboardPage }
