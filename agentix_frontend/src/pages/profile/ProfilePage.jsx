import { RefreshCw } from "lucide-react"
import { useMe } from "@/api/auth"
import { useAuthStore } from "@/stores/authStore"
import { formatDate, getInitials } from "@/lib/utils"

function ProfilePage() {
  const user = useAuthStore((state) => state.user)
  const profile = useMe(Boolean(user))
  const account = profile.data ?? user
  if (!account) return null

  const fullName = [account.first_name, account.last_name].filter(Boolean).join(" ")
  const details = [
    ["Name", fullName || account.username],
    ["Username", account.username],
    ["Email", account.email || "—"],
    ["Member since", account.date_joined ? formatDate(account.date_joined) : "—"],
  ]

  return (
    <section className="mx-auto max-w-4xl space-y-6 pb-10">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">My profile</h1>
        <p className="mt-2 text-sm text-muted-foreground">Your Agentix account details.</p>
      </header>

      <div className="overflow-hidden rounded-3xl border border-border bg-card shadow-sm">
        <div className="flex flex-wrap items-center gap-4 border-b border-border p-6 sm:px-8">
          <span className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-blue-50 text-lg font-semibold text-blue-700 dark:bg-blue-950 dark:text-blue-300" aria-hidden="true">
            {getInitials(account.first_name, account.last_name, account.username)}
          </span>
          <div className="min-w-0 flex-1">
            <h2 className="break-words text-lg font-semibold text-foreground">{fullName || account.username}</h2>
            <p className="text-sm text-muted-foreground">Account information</p>
          </div>
          <button type="button" onClick={() => profile.refetch()} disabled={profile.isFetching}
            className="inline-flex items-center gap-2 rounded-full border border-border px-4 py-2 text-sm font-medium text-foreground transition-colors hover:bg-muted disabled:opacity-50">
            <RefreshCw size={15} className={profile.isFetching ? "motion-safe:animate-spin" : ""} aria-hidden="true" />
            {profile.isFetching ? "Refreshing…" : "Refresh profile"}
          </button>
        </div>

        {profile.isError && <p role="alert" className="mx-6 mt-4 text-sm text-red-600 dark:text-red-400">
          Profile refresh failed. The last verified information is still shown.
        </p>}

        <dl className="divide-y divide-border px-6 sm:px-8">
          {details.map(([label, value]) => (
            <div key={label} className="grid gap-1 py-4 sm:grid-cols-[9rem_1fr] sm:gap-5">
              <dt className="text-sm text-muted-foreground">{label}</dt>
              <dd className="break-words text-sm font-medium text-foreground">{value}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  )
}

export { ProfilePage }
