import { Link } from "react-router-dom"
import { ArrowUpRight } from "lucide-react"
import { useActiveCompany } from "@/api/companies"
import { useAuthStore } from "@/stores/authStore"
import { useUIStore } from "@/stores/uiStore"
import { WorkspaceCompanySelect } from "@/components/layout/WorkspaceCompanySelect"

const surface = "rounded-3xl border border-black/5 bg-white p-6 shadow-sm dark:border-white/10 dark:bg-neutral-900"
const muted = "text-sm text-neutral-500 dark:text-neutral-400"
const link = "inline-flex items-center gap-1 text-sm font-semibold text-blue-700 hover:underline dark:text-blue-300"

export function SettingsPage() {
  const user = useAuthStore((state) => state.user)
  const theme = useUIStore((state) => state.theme)
  const toggleTheme = useUIStore((state) => state.toggleTheme)
  const active = useActiveCompany()

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Settings</h1>
        <p className={`mt-2 ${muted}`}>Manage your browser preferences and active workspace.</p>
      </header>
      <section className={surface} aria-labelledby="appearance">
        <h2 id="appearance" className="text-xl font-semibold">Appearance</h2>
        <fieldset className="mt-4">
          <legend className="text-sm font-medium">Color theme</legend>
          <div className="mt-2 flex flex-wrap gap-3">
            {["light", "dark"].map((option) => (
              <label key={option} className="flex cursor-pointer items-center gap-2 rounded-xl border border-neutral-200 px-4 py-2 text-sm capitalize dark:border-white/15">
                <input type="radio" name="theme" value={option} checked={theme === option} onChange={toggleTheme} />
                {option}
              </label>
            ))}
          </div>
        </fieldset>
        <p className={`mt-3 ${muted}`}>Saved in this browser.</p>
      </section>
      <section className={surface} aria-labelledby="workspace-settings">
        <h2 id="workspace-settings" className="text-xl font-semibold">Workspace</h2>
        <p className={`mb-4 mt-2 ${muted}`}>Company selection applies to this sign-in session.</p>
        {active.isError ? (
          <div role="alert">
            <p className={muted}>Company data could not be loaded.</p>
            <button className={link} type="button" onClick={() => active.refetch()}>Retry</button>
          </div>
        ) : active.isPending ? <p className={muted} role="status">Loading companies…</p> : (
          <WorkspaceCompanySelect companies={active.companies} company={active.company} onChange={active.setActiveCompany} />
        )}
        <Link className={`mt-4 ${link}`} to="/company">Company management <ArrowUpRight aria-hidden="true" size={14} /></Link>
      </section>
      <section className={surface} aria-labelledby="account-settings">
        <h2 id="account-settings" className="text-xl font-semibold">Account</h2>
        <p className={`mt-2 break-words ${muted}`}>{user?.username}{user?.email ? ` · ${user.email}` : ""}</p>
        <Link className={`mt-4 ${link}`} to="/profile">View profile <ArrowUpRight aria-hidden="true" size={14} /></Link>
      </section>
    </div>
  )
}
