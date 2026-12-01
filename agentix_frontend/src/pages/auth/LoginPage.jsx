import { Link, Navigate, useLocation, useNavigate } from "react-router-dom"
import { AuthField, AuthForm, AuthNotice, AuthSubmit } from "@/components/auth/AuthForm"
import { useLogin } from "@/api/auth"
import { getApiErrorMessage } from "@/lib/apiError"
import { useAuthStore } from "@/stores/authStore"

function destination(from) {
  return typeof from === "string" && from.startsWith("/") && !from.startsWith("//") && !from.startsWith("/\\")
    ? from
    : "/dashboard"
}

function LoginPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const login = useLogin()
  const authenticated = useAuthStore((state) => state.isAuthenticated)
  const logoutWarning = useAuthStore((state) => state.logoutWarning)
  const next = destination(location.state?.from)

  if (authenticated) return <Navigate to={next} replace />

  function submit(event) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    login.mutate(
      { username: values.get("username").trim(), password: values.get("password") },
      { onSuccess: () => navigate(next, { replace: true }) }
    )
  }

  return (
    <AuthForm title="Sign in" description="Access your Agentix workspace."
      footer={<>New to Agentix? <Link to="/register" state={{ from: next }} className="font-semibold text-blue-600 hover:underline dark:text-blue-400">Create an account</Link></>}>
      <form onSubmit={submit} className="space-y-4" aria-busy={login.isPending}>
        {location.state?.registered && <AuthNotice>Your account was created. Sign in to continue.</AuthNotice>}
        {logoutWarning && <AuthNotice>Signed out locally. The server could not confirm session revocation.</AuthNotice>}
        {login.isError && <AuthNotice error>{getApiErrorMessage(login.error, "Sign-in failed.")}</AuthNotice>}
        <AuthField id="username" label="Username" autoComplete="username" defaultValue={location.state?.username || ""} required />
        <AuthField id="password" label="Password" autoComplete="current-password" password required />
        <AuthSubmit pending={login.isPending}>{login.isPending ? "Signing in…" : "Sign in"}</AuthSubmit>
      </form>
    </AuthForm>
  )
}

export { LoginPage }
