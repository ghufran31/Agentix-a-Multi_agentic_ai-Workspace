import { useState } from "react"
import { AlertCircle, Check, ChevronDown, Loader2, Unplug } from "lucide-react"
import { Button } from "@/components/ui/Button"
import { ConfirmDialog } from "@/components/ui/ConfirmDialog"
import { cn } from "@/lib/utils"
import { ProviderLogo } from "./ProviderLogo"

function capabilityLabel(capability) {
  if (capability === "gmail.read") return "Read Gmail"
  if (capability === "gmail.send") return "Send email"
  return capability.replaceAll(".", " ")
}

export function ProviderCard({
  provider,
  connectingProvider,
  onConnect,
  onReconnect,
  onDisconnect,
  disconnecting,
}) {
  const [expanded, setExpanded] = useState(false)
  const [disconnectOpen, setDisconnectOpen] = useState(false)
  const status = provider.connection_status || {}
  const comingSoon = !provider.implemented
  const connected = Boolean(status.connected)
  const reconnectRequired = Boolean(
    status.reconnect_required ||
    ["expired_access_token", "grant_unreadable", "error"].includes(status.health_status),
  )
  const configurationAvailable = provider.configuration_available !== false
  const connecting = connectingProvider === provider.id

  return (
    <>
      <article
        className={cn(
          "group flex min-h-[310px] flex-col rounded-[22px] border bg-card p-5 shadow-[0_1px_2px_rgba(15,23,42,.04),0_10px_32px_rgba(15,23,42,.04)]",
          "transition-all duration-300 hover:-translate-y-1 hover:shadow-[0_18px_50px_rgba(15,23,42,.10)]",
          "dark:shadow-[0_12px_38px_rgba(0,0,0,.18)]",
          connected && "border-emerald-500/25",
          reconnectRequired && "border-amber-500/30",
          comingSoon && "opacity-75",
        )}
      >
        <div className="flex items-start justify-between gap-3">
          <ProviderLogo providerId={provider.id} size="lg" />
          {comingSoon ? (
            <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-semibold text-slate-500 dark:border-white/10 dark:bg-white/5 dark:text-slate-400">
              Coming Soon
            </span>
          ) : connected ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 dark:text-emerald-400">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              Connected
            </span>
          ) : reconnectRequired ? (
            <span className="rounded-full border border-amber-500/20 bg-amber-500/10 px-2.5 py-1 text-[11px] font-semibold text-amber-700 dark:text-amber-400">
              Reconnect
            </span>
          ) : (
            <span className="rounded-full border border-indigo-500/15 bg-indigo-500/8 px-2.5 py-1 text-[11px] font-semibold text-indigo-600 dark:text-indigo-300">
              Available
            </span>
          )}
        </div>

        <div className="mt-5">
          <div className="flex items-baseline justify-between gap-3">
            <h2 className="text-lg font-semibold tracking-tight">{provider.display_name}</h2>
            <span className="text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
              {provider.category?.replaceAll("_", " ")}
            </span>
          </div>
          <p className="mt-2 min-h-[42px] text-sm leading-6 text-muted-foreground">
            {provider.description}
          </p>
        </div>

        <div className="mt-4 flex flex-wrap gap-1.5">
          {(provider.supported_capabilities || []).slice(0, 4).map((capability) => (
            <span key={capability} className="rounded-md bg-slate-100 px-2 py-1 text-[11px] font-medium text-slate-600 dark:bg-white/5 dark:text-slate-300">
              {capabilityLabel(capability)}
            </span>
          ))}
          {!provider.supported_capabilities?.length && (
            <span className="text-xs text-muted-foreground">No capabilities published</span>
          )}
        </div>

        {connected && status.email && (
          <div className="mt-4 rounded-xl border border-emerald-500/15 bg-emerald-500/[0.05] px-3 py-2.5">
            <p className="text-[11px] font-medium text-muted-foreground">Connected account</p>
            <p className="mt-0.5 truncate text-sm font-semibold">{status.email}</p>
          </div>
        )}

        {reconnectRequired && provider.implemented && (
          <div className="mt-4 flex gap-2 rounded-xl border border-amber-500/20 bg-amber-500/[0.06] px-3 py-2.5 text-xs leading-5 text-amber-800 dark:text-amber-300">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>
              {status.health_status === "expired_access_token"
                ? "The Gmail access grant needs to be refreshed or reauthorized."
                : "Reconnect this account before using Gmail."}
            </span>
          </div>
        )}

        {!configurationAvailable && provider.implemented && (
          <div className="mt-4 flex gap-2 rounded-xl border border-sky-500/20 bg-sky-500/[0.06] px-3 py-2.5 text-xs leading-5 text-sky-800 dark:text-sky-300">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>Google OAuth is not configured on this environment.</span>
          </div>
        )}

        {connected && expanded && (
          <div className="mt-4 border-t border-border pt-4">
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              Authorized capabilities
            </p>
            <div className="mt-2 space-y-1.5">
              {(status.granted_capabilities || []).map((capability) => (
                <div key={capability} className="flex items-center gap-2 text-xs">
                  <Check className="h-3.5 w-3.5 text-emerald-500" />
                  {capabilityLabel(capability)}
                </div>
              ))}
              {!status.granted_capabilities?.length && (
                <p className="text-xs text-muted-foreground">No capabilities returned.</p>
              )}
            </div>
          </div>
        )}

        <div className="mt-auto pt-5">
          {comingSoon ? (
            <Button variant="outline" className="w-full" disabled>
              Coming Soon
            </Button>
          ) : connected ? (
            <div className="grid grid-cols-[1fr_auto] gap-2">
              <Button variant="outline" onClick={() => setExpanded((value) => !value)}>
                Manage
                <ChevronDown className={cn("h-4 w-4 transition-transform", expanded && "rotate-180")} />
              </Button>
              <Button
                variant="ghost"
                className="text-rose-600 hover:bg-rose-500/10 hover:text-rose-600 dark:text-rose-400"
                onClick={() => setDisconnectOpen(true)}
                aria-label={`Disconnect ${provider.display_name}`}
              >
                <Unplug className="h-4 w-4" />
              </Button>
            </div>
          ) : reconnectRequired ? (
            <Button className="w-full" onClick={() => onReconnect(provider)} disabled={connecting}>
              {connecting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Reconnect Gmail
            </Button>
          ) : (
            <Button
              className="w-full"
              onClick={() => onConnect(provider)}
              disabled={!configurationAvailable || connecting}
            >
              {connecting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              {configurationAvailable ? "Connect Account" : "Configuration Required"}
            </Button>
          )}
        </div>
      </article>

      <ConfirmDialog
        open={disconnectOpen}
        onClose={() => setDisconnectOpen(false)}
        onConfirm={() => onDisconnect(() => setDisconnectOpen(false))}
        title={`Disconnect ${provider.display_name}?`}
        description="This removes the local Agentix grant. Remote Google access may remain until revoked in Google Account settings."
        confirmText="Disconnect"
        loading={disconnecting}
      />
    </>
  )
}
