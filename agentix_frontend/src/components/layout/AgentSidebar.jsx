
import { NavLink, Link } from "react-router-dom"
import {
  Bot,
  Terminal,
  Activity,
  Settings,
  ArrowLeft,
  Zap,
  LayoutDashboard,
  Building2,
  UserRound,
  X
} from "lucide-react"
import { cn } from "@/lib/utils"

const mainNav = [
  { to: "/agents/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/agents/company", label: "Company", icon: Building2 }
]

const agentNav = [
  { to: "/agents", label: "Control Center", icon: Bot, end: true },
  { to: "/agents/logs", label: "System Logs", icon: Terminal },
  { to: "/agents/activity", label: "Activity Monitor", icon: Activity },
  { to: "/agents/settings", label: "Agent Settings", icon: Settings }
]

const navClass = ({ isActive }) =>
  cn(
    "flex items-center gap-3 rounded-lg border px-3 py-2.5 text-sm font-medium transition-all duration-200",
    isActive
      ? "border-cyan-500/20 bg-cyan-500/10 text-cyan-400"
      : "border-transparent text-slate-400 hover:bg-white/5 hover:text-white"
  )

function NavigationItems({ items, onClose }) {
  return (
    <div className="space-y-1">
      {items.map((item) => {
        const Icon = item.icon

        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={onClose}
            className={navClass}
          >
            {({ isActive }) => (
              <>
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
                {isActive && (
                  <Zap className="ml-auto h-3.5 w-3.5 animate-pulse text-cyan-400" />
                )}
              </>
            )}
          </NavLink>
        )
      })}
    </div>
  )
}

export function AgentSidebar({ isOpen = false, onClose = () => {} }) {
  return (
    <>
      {isOpen && (
        <button
          type="button"
          aria-label="Close sidebar overlay"
          onClick={onClose}
          className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm md:hidden"
        />
      )}

      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-[260px] max-w-[85vw] flex-col border-r border-white/5 bg-[#0a0f1c] text-slate-100 shadow-xl transition-transform duration-300 ease-in-out",
          isOpen ? "translate-x-0" : "-translate-x-full md:translate-x-0"
        )}
      >
        <div className="flex h-16 shrink-0 items-center justify-between border-b border-white/5 bg-black/20 px-5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-cyan-500/30 bg-cyan-500/10">
              <Bot className="h-5 w-5 text-cyan-400" />
            </div>

            <div>
              <h2 className="text-base font-bold tracking-tight text-white">
                Agentix AI
              </h2>
              <p className="text-[10px] font-medium tracking-wider text-cyan-400">
                SYSTEM ONLINE
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close menu"
            className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-white/10 hover:text-white md:hidden"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-7 overflow-y-auto px-4 py-6">
          <section>
            <NavigationItems items={mainNav} onClose={onClose} />
          </section>

          <section>
            <div className="mb-3 px-2 text-[10px] font-bold uppercase tracking-[0.18em] text-slate-500">
              AI Workspace
            </div>
            <NavigationItems items={agentNav} onClose={onClose} />
          </section>
        </nav>

        <div className="shrink-0 space-y-2 border-t border-white/5 bg-black/20 p-4">
          <NavLink
            to="/agents/profile"
            onClick={onClose}
            className={navClass}
          >
            <UserRound className="h-4 w-4" />
            My Profile
          </NavLink>

          <Link
            to="/dashboard"
            onClick={onClose}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-cyan-500/20 px-3 py-2.5 text-xs font-medium text-cyan-400 transition-colors hover:bg-cyan-500/10"
          >
            <ArrowLeft className="h-4 w-4" />
            Exit to Manual
          </Link>
        </div>
      </aside>
    </>
  )
}
