
import { Menu, Moon, Sun, LogOut, User, ChevronDown } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import { useAuthStore } from "@/stores/authStore"
import { useUIStore } from "@/stores/uiStore"
import { useLogout } from "@/api/auth"
import { Avatar } from "@/components/ui/Avatar"

function Topbar({ title = "", onMenuClick }) {
  const { toggleSidebar, theme, toggleTheme } = useUIStore()
  const user = useAuthStore((s) => s.user)
  const logout = useLogout()

  const [menuOpen, setMenuOpen] = useState(false)
  const menuRef = useRef(null)

  useEffect(() => {
    const onClick = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(false)
      }
    }

    document.addEventListener("mousedown", onClick)
    return () => document.removeEventListener("mousedown", onClick)
  }, [])

  const handleSidebarClick = () => {
    if (onMenuClick) {
      onMenuClick()
    } else {
      toggleSidebar()
    }
  }

  const safeFirstName = user?.first_name || ""
  const safeLastName = user?.last_name || ""
  const safeUsername = user?.username || "User"
  const safeEmail = user?.email || "No email"

  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center gap-3 bg-white dark:bg-[#0a0f1c] border-b border-slate-200 dark:border-slate-800/60 px-3 sm:px-4 md:px-6 font-sans transition-colors duration-300">

      <button
        type="button"
        aria-label="Open sidebar menu"
        onClick={handleSidebarClick}
        className="flex shrink-0 items-center justify-center rounded-lg p-2 text-slate-500 dark:text-slate-400 hover:text-indigo-600 dark:hover:text-white hover:bg-indigo-50 dark:hover:bg-white/5 transition-colors md:hidden"
      >
        <Menu className="h-6 w-6" />
      </button>

      {title && (
        <h1 className="min-w-0 truncate text-lg font-semibold text-slate-800 dark:text-white">
          {title}
        </h1>
      )}

      <div className="ml-auto flex shrink-0 items-center gap-2 sm:gap-3">

        <button
          type="button"
          onClick={toggleTheme}
          className="rounded-lg p-2 text-slate-500 dark:text-slate-400 hover:text-indigo-600 dark:hover:text-white hover:bg-indigo-50 dark:hover:bg-white/5 transition-colors"
          title="Toggle theme"
        >
          {theme === "dark" ? (
            <Sun className="h-4 w-4" />
          ) : (
            <Moon className="h-4 w-4" />
          )}
        </button>

        <div className="relative" ref={menuRef}>

          <button
            type="button"
            onClick={() => setMenuOpen((o) => !o)}
            className="flex items-center gap-2 rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-white/5 hover:bg-slate-50 dark:hover:bg-white/10 p-1.5 pr-2 sm:pr-3 transition-all"
          >
            {user ? (
              <Avatar
                firstName={safeFirstName}
                lastName={safeLastName}
                username={safeUsername}
              />
            ) : (
              <div className="h-9 w-9 rounded-full bg-slate-100 dark:bg-white/10 animate-pulse" />
            )}

            <span className="hidden sm:block text-sm font-medium text-slate-700 dark:text-slate-200">
              {safeUsername}
            </span>

            <ChevronDown
              className={`h-3.5 w-3.5 text-slate-400 dark:text-slate-500 transition-transform ${
                menuOpen ? "rotate-180" : ""
              }`}
            />
          </button>

          {menuOpen && (
            <div className="absolute right-0 mt-3 w-60 max-w-[calc(100vw-24px)] rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-[#0a0f1c] shadow-xl overflow-hidden z-50">

              <div className="px-4 py-4 border-b border-slate-100 dark:border-white/10">
                <p className="text-sm font-semibold text-slate-800 dark:text-white">
                  {safeFirstName && safeLastName
                    ? `${safeFirstName} ${safeLastName}`
                    : safeUsername}
                </p>

                <p className="text-xs text-slate-500 dark:text-slate-400 truncate mt-1">
                  {safeEmail}
                </p>
              </div>

              <Link
                to="/profile"
                onClick={() => setMenuOpen(false)}
                className="flex items-center gap-3 px-4 py-3 text-sm text-slate-600 dark:text-slate-300 hover:bg-indigo-50 dark:hover:bg-white/5 hover:text-indigo-600 dark:hover:text-white transition-colors"
              >
                <User className="h-4 w-4" />
                Profile
              </Link>

              <button
                type="button"
                onClick={() => {
                  setMenuOpen(false)
                  logout.mutate()
                }}
                className="flex w-full items-center gap-3 px-4 py-3 text-sm text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-500/10 transition-colors"
              >
                <LogOut className="h-4 w-4" />
                Sign out
              </button>

            </div>
          )}
        </div>
      </div>
    </header>
  )
}

export { Topbar }
