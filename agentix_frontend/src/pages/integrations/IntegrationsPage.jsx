import { useEffect, useMemo, useState } from "react"
import { useSearchParams } from "react-router-dom"
import { Link2, Search, X } from "lucide-react"
import { toast } from "sonner"
import {
  useGoogleAuthorize,
  useGoogleDisconnect,
  useGoogleHealth,
  useGoogleReconnect,
  useProviderCatalog,
} from "@/api/integrations"
import { useActiveCompany } from "@/api/companies"
import { WorkspaceCompanySelect } from "@/components/layout/WorkspaceCompanySelect"
import { ProviderCard } from "@/components/integrations/ProviderCard"
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton"
import { PageHeader } from "@/components/shared/PageHeader"
import { cn } from "@/lib/utils"
import { filterProviders, providerStats } from "./integrationPresentation"

const TABS = [
  { id: "all", label: "All Integrations" },
  { id: "connected", label: "Connected" },
  { id: "available", label: "Available" },
]

function StatCard({ label, value, tone = "slate" }) {
  const tones = {
    slate: "bg-slate-500/8 text-slate-700 dark:text-slate-200",
    emerald: "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400",
    indigo: "bg-indigo-500/10 text-indigo-700 dark:text-indigo-300",
  }
  return (
    <div className="flex min-w-0 flex-1 items-center justify-between rounded-2xl border border-border/80 bg-card px-4 py-3.5 shadow-sm">
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">{label}</p>
        <p className="mt-1 text-2xl font-semibold tracking-tight">{value}</p>
      </div>
      <div className={cn("h-9 w-9 rounded-full", tones[tone])} />
    </div>
  )
}

function IntegrationsPage() {
  const active = useActiveCompany()
  const companyId = active.company?.id
  const catalog = useProviderCatalog(companyId)
  const health = useGoogleHealth(companyId)
  const authorize = useGoogleAuthorize(companyId)
  const reconnect = useGoogleReconnect(companyId)
  const disconnect = useGoogleDisconnect(companyId)
  const [searchParams, setSearchParams] = useSearchParams()
  const [search, setSearch] = useState("")
  const [category, setCategory] = useState("all")
  const [tab, setTab] = useState("all")
  const [connectingProvider, setConnectingProvider] = useState(null)

  useEffect(() => {
    const oauth = searchParams.get("oauth")
    const oauthError = searchParams.get("oauth_error")
    if (oauth === "success") {
      toast.success("Gmail connected successfully")
      catalog.refetch()
      health.refetch()
    } else if (oauth === "error") {
      toast.error(oauthError ? `Google authorization failed: ${oauthError}` : "Google authorization failed")
    } else if (oauthError) {
      toast.error(`Google authorization failed: ${oauthError}`)
    }
    if (oauth || oauthError) {
      const next = new URLSearchParams(searchParams)
      next.delete("oauth")
      next.delete("oauth_error")
      setSearchParams(next, { replace: true })
    }
  }, [searchParams, setSearchParams, catalog, health])

  const providers = useMemo(() => {
    const rows = catalog.data?.providers || []
    if (!health.data) return rows
    return rows.map((provider) =>
      provider.id === "gmail"
        ? {
            ...provider,
            configuration_available: health.data.configuration_available,
            connection_status: {
              ...provider.connection_status,
              ...health.data,
              reconnect_required:
                health.data.reconnect_required ??
                ["expired_access_token", "grant_unreadable", "error"].includes(health.data.health_status),
            },
          }
        : provider,
    )
  }, [catalog.data, health.data])

  const categories = useMemo(() => {
    return ["all", ...new Set(providers.map((provider) => provider.category).filter(Boolean))]
  }, [providers])

  const filteredProviders = useMemo(() => {
    return filterProviders(providers, { search, category, tab })
  }, [providers, search, category, tab])
  const stats = providerStats(providers)

  const beginAuthorization = (provider, reconnectFlow = false) => {
    if (!companyId) {
      toast.error("Select a company before connecting an integration")
      return
    }
    setConnectingProvider(provider.id)
    const mutation = reconnectFlow ? reconnect : authorize
    mutation.mutate(
      { access: "read" },
      {
        onSuccess: (data) => {
          if (data.handoff_url && data.handoff_token) {
            const form = document.createElement("form")
            form.method = "POST"
            form.action = data.handoff_url
            const ticket = document.createElement("input")
            ticket.type = "hidden"
            ticket.name = "ticket"
            ticket.value = data.handoff_token
            form.append(ticket)
            document.body.append(form)
            form.submit()
            return
          }
          if (!data.authorization_url) {
            setConnectingProvider(null)
            toast.error("Google did not return an authorization URL")
            return
          }
          window.location.assign(data.authorization_url)
        },
        onError: (error) => {
          setConnectingProvider(null)
          toast.error(error.response?.data?.code || "Could not start Google authorization")
        },
      },
    )
  }

  const handleDisconnect = (provider, close) => {
    disconnect.mutate(undefined, {
      onSuccess: (data) => {
        close()
        toast.success(data.revoked ? "Gmail disconnected" : "Gmail disconnected locally")
      },
      onError: (error) => {
        toast.error(error.response?.data?.code || "Could not disconnect Gmail")
      },
    })
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Integrations"
        description="Connect Agentix to the tools your workspace uses."
        actions={
          <WorkspaceCompanySelect
            companies={active.companies}
            company={active.company}
            onChange={active.setActiveCompany}
            disabled={active.isLoading}
          />
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StatCard label="Connected" value={stats.connected} tone="emerald" />
        <StatCard label="Available" value={stats.available} tone="indigo" />
        <StatCard label="Coming Soon" value={stats.comingSoon} tone="slate" />
      </div>

      <div className="rounded-[22px] border border-border/80 bg-card p-3 shadow-sm sm:p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-1 rounded-xl bg-slate-100 p-1 dark:bg-white/5">
            {TABS.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={cn(
                  "rounded-lg px-3.5 py-2 text-sm font-medium transition-all",
                  tab === item.id
                    ? "bg-white text-slate-900 shadow-sm dark:bg-white/10 dark:text-white"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                {item.label}
              </button>
            ))}
          </div>

          <div className="relative w-full lg:w-72">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search integrations"
              className="h-10 w-full rounded-xl border border-input bg-background pl-9 pr-9 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/15"
            />
            {search && (
              <button
                type="button"
                onClick={() => setSearch("")}
                aria-label="Clear search"
                className="absolute right-2 top-1/2 -translate-y-1/2 rounded-md p-1 text-muted-foreground hover:bg-slate-100 hover:text-foreground dark:hover:bg-white/10"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>

        <div className="mt-3 flex gap-2 overflow-x-auto pb-1">
          {categories.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => setCategory(item)}
              className={cn(
                "whitespace-nowrap rounded-full border px-3 py-1.5 text-xs font-medium transition-all",
                category === item
                  ? "border-indigo-500/30 bg-indigo-500/10 text-indigo-700 dark:text-indigo-300"
                  : "border-border text-muted-foreground hover:border-indigo-500/20 hover:text-foreground",
              )}
            >
              {item === "all" ? "All categories" : item.replaceAll("_", " ")}
            </button>
          ))}
        </div>
      </div>

      {catalog.isLoading || health.isLoading ? (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <LoadingSkeleton key={index} className="h-[310px] rounded-[22px]" />
          ))}
        </div>
      ) : catalog.isError || health.isError ? (
        <div className="rounded-[22px] border border-rose-500/20 bg-rose-500/[0.04] p-8 text-center">
          <Link2 className="mx-auto h-6 w-6 text-rose-500" />
          <p className="mt-3 font-semibold">Unable to load integrations</p>
          <p className="mt-1 text-sm text-muted-foreground">Check the active company and backend connection.</p>
        </div>
      ) : filteredProviders.length ? (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
          {filteredProviders.map((provider) => (
            <ProviderCard
              key={provider.id}
              provider={provider}
              connectingProvider={connectingProvider}
              onConnect={(item) => beginAuthorization(item, false)}
              onReconnect={(item) => beginAuthorization(item, true)}
              onDisconnect={(close) => handleDisconnect(provider, close)}
              disconnecting={disconnect.isPending}
            />
          ))}
        </div>
      ) : (
        <div className="rounded-[22px] border border-dashed border-border px-6 py-16 text-center">
          <Search className="mx-auto h-6 w-6 text-muted-foreground" />
          <p className="mt-3 font-semibold">No integrations found</p>
          <p className="mt-1 text-sm text-muted-foreground">Try a different search or category.</p>
        </div>
      )}
    </div>
  )
}

export { IntegrationsPage }
