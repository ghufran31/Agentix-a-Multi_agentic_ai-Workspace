import { Outlet, useLocation } from "react-router-dom"
import { Toaster } from "sonner"
import { useUIStore } from "@/stores/uiStore"
import { Sidebar } from "./Sidebar"
import { Topbar } from "./Topbar"

export function ManualLayout() {
  const location = useLocation()
  const theme = useUIStore((state) => state.theme)

  return (
    <div className="min-h-screen bg-[#f6f6f8] dark:bg-background">
      <Sidebar />
      <Toaster theme={theme} position="bottom-right" closeButton />
      <div className="min-w-0 md:pl-64">
        <Topbar />
        <main className="mx-auto max-w-[96rem] p-4 sm:p-6 lg:p-9">
          <div key={location.pathname} className="animate-fade-in">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}