
import { useState } from "react"
import { Outlet, useLocation } from "react-router-dom"
import { AgentSidebar } from "./AgentSidebar"
import { Topbar } from "./Topbar"

export function AgentLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const location = useLocation()

  const closeSidebar = () => setSidebarOpen(false)

  return (
    <div className="min-h-screen bg-background text-foreground relative transition-colors duration-300">

      <div className="fixed inset-0 pointer-events-none overflow-hidden">
        <div className="absolute top-0 right-0 w-[500px] h-[500px] rounded-full bg-cyan-500/5 blur-3xl" />
        <div className="absolute bottom-0 left-64 w-[500px] h-[500px] rounded-full bg-indigo-500/5 blur-3xl" />
      </div>

      <AgentSidebar
        isOpen={sidebarOpen}
        onClose={closeSidebar}
      />

      <div className="relative min-h-screen md:pl-64">

        <header className="sticky top-0 z-30">
          <Topbar onMenuClick={() => setSidebarOpen(true)} />
        </header>

        <main className="relative min-w-0 p-4 md:p-6 lg:p-8">
          <div
            key={location.pathname}
            className="w-full min-w-0 animate-fade-in"
          >
            <Outlet />
          </div>
        </main>

      </div>
    </div>
  )
}
