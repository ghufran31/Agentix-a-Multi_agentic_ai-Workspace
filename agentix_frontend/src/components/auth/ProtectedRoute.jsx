import { Navigate, Outlet, useLocation } from "react-router-dom"
import { useMe } from "@/api/auth"
import { useAuthStore } from "@/stores/authStore"

function ProtectedRoute() {
  const phase = useAuthStore((state) => state.phase)
  const location = useLocation()
  const profile = useMe(phase === "verifying")

  if (phase === "ready") return <Outlet />
  if (phase === "guest") {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search + location.hash }} />
  }

  return (
    <main className="grid min-h-screen place-items-center bg-[#f5f5f7] p-6 text-[#1d1d1f] dark:bg-neutral-950 dark:text-white">
      <div className="w-full max-w-md rounded-3xl border border-black/5 bg-white p-8 text-center shadow-sm dark:border-white/10 dark:bg-neutral-900">
        {profile.isError ? (
          <>
            <h1 className="text-xl font-semibold">Unable to verify your session</h1>
            <p className="mt-2 text-sm text-neutral-500 dark:text-neutral-400" role="alert">
              Check your connection, then try again.
            </p>
            <button type="button" onClick={() => profile.refetch()} className="mt-5 rounded-full bg-blue-600 px-5 py-2 text-sm font-semibold text-white">
              Try again
            </button>
          </>
        ) : <p role="status" className="text-sm">Checking your session…</p>}
      </div>
    </main>
  )
}

export { ProtectedRoute }
