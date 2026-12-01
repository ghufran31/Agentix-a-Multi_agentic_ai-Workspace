
import { NavLink } from "react-router-dom"
import {
  LayoutDashboard,
  Building2,
  Users,
  FileText,
  Plug,
  FolderKanban,
  Layers,
  Settings,
  Sparkles,
  User,
  LogOut,
  X,
  Bot,
  Cpu
} from "lucide-react"

import { cn } from "@/lib/utils"
import { useUIStore } from "@/stores/uiStore"
import { useLogout } from "@/api/auth"
import { Logo } from "./Logo"

const navItems = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/company", label: "Company", icon: Building2 },
  { to: "/workforce/employees", label: "Employees", icon: Users },
  { to: "/workforce/departments", label: "Departments", icon: Building2 },
  { to: "/workforce/skills", label: "Skills", icon: Layers },
  { to: "/projects", label: "Projects", icon: FolderKanban },
  { to: "/documents", label: "Documents", icon: FileText },
  { to: "/integrations", label: "Integrations", icon: Plug },
  { to: "/recommendations", label: "Recommendations", icon: Sparkles },
  { to: "/ai-agents", label: "AI Agents", icon: Bot },
  { to: "/settings", label: "Settings", icon: Settings },
]

function Sidebar() {
  const { sidebarOpen, setSidebarOpen } = useUIStore()
  const logout = useLogout()

  return (
    <>
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/50 md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-navy-900 text-white border-r border-white/10",
          "transform transition-transform duration-200 ease-in-out",
          "md:translate-x-0",
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <div className="flex h-16 items-center justify-between px-4 border-b border-white/10">
          <Logo />

          <button
            className="rounded-md p-1.5 text-white/70 hover:bg-white/10 md:hidden"
            onClick={() => setSidebarOpen(false)}
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">

          <p className="px-3 mb-3 text-[10px] font-bold uppercase tracking-widest text-slate-500">
            Manual Workspace
          </p>

          {navItems.map((item) => {
            const Icon = item.icon

            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                    isActive
                      ? "bg-indigo-600 text-white shadow-sm"
                      : "text-white/70 hover:bg-white/10 hover:text-white"
                  )
                }
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </NavLink>
            )
          })}

          <div className="pt-5 mt-4 border-t border-white/10">
            <p className="px-3 mb-3 text-[10px] font-bold uppercase tracking-widest text-slate-500">
              AI Workspace
            </p>

            <NavLink
              to="/agents"
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                cn(
                  "group flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-semibold transition-all border",
                  isActive
                    ? "bg-cyan-500/15 text-cyan-300 border-cyan-400/30"
                    : "bg-gradient-to-r from-cyan-500/10 to-indigo-500/10 text-cyan-300 border-cyan-400/20 hover:border-cyan-400/50 hover:from-cyan-500/20 hover:to-indigo-500/20"
                )
              }
            >
              <div className="h-9 w-9 rounded-lg bg-cyan-500/10 border border-cyan-400/20 flex items-center justify-center">
                <Bot className="h-5 w-5 text-cyan-400" />
              </div>

              <div className="flex-1">
                <span className="block">Switch to AI</span>
                <span className="text-[10px] font-normal text-cyan-500/70">
                  AI Agent Workspace
                </span>
              </div>

              <Cpu className="h-4 w-4 text-cyan-400 group-hover:scale-110 transition-transform" />
            </NavLink>
          </div>
        </nav>

        <div className="border-t border-white/10 p-3">

          <NavLink
            to="/profile"
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                isActive
                  ? "bg-indigo-600 text-white"
                  : "text-white/70 hover:bg-white/10 hover:text-white"
              )
            }
          >
            <User className="h-4 w-4" />
            Profile
          </NavLink>

          <button
            onClick={() => logout.mutate()}
            className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-white/70 hover:bg-white/10 hover:text-white transition-colors mt-1"
          >
            <LogOut className="h-4 w-4" />
            Sign out
          </button>

        </div>
      </aside>
    </>
  )
}

export { Sidebar }
