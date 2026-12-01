import { useState } from "react"
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom"
import { AuthField, AuthForm, AuthNotice, AuthSubmit } from "@/components/auth/AuthForm"
import { useRegister } from "@/api/auth"
import { getApiErrorMessage } from "@/lib/apiError"
import { useAuthStore } from "@/stores/authStore"

function RegisterPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const register = useRegister()
  const authenticated = useAuthStore((state) => state.isAuthenticated)
  const [confirmationError, setConfirmationError] = useState(false)
  const from = location.state?.from

  if (authenticated) return <Navigate to="/dashboard" replace />

  function submit(event) {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget))
    if (values.password !== values.password_confirmation) {
      setConfirmationError(true)
      return
    }
    setConfirmationError(false)
    values.username = values.username.trim()
    values.email = values.email.trim()
    register.mutate(values, {
      onSuccess: () => navigate("/login", {
        replace: true,
        state: { from, registered: true, username: values.username },
      }),
    })
  }

  return (
    <AuthForm title="Create an account" description="Set up your Agentix account to get started."
      footer={<>Already registered? <Link to="/login" state={{ from }} className="font-semibold text-blue-600 hover:underline dark:text-blue-400">Sign in</Link></>}>
      <form onSubmit={submit} className="space-y-4" aria-busy={register.isPending}>
        {confirmationError && <AuthNotice error>Passwords do not match.</AuthNotice>}
        {!confirmationError && register.isError && (
          <AuthNotice error>{getApiErrorMessage(register.error, "Registration failed.")}</AuthNotice>
        )}
        <AuthField id="username" label="Username" autoComplete="username" maxLength={150} required />
        <AuthField id="email" label="Email" type="email" autoComplete="email" maxLength={254} required />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <AuthField id="first_name" label="First name (optional)" autoComplete="given-name" maxLength={150} />
          <AuthField id="last_name" label="Last name (optional)" autoComplete="family-name" maxLength={150} />
        </div>
        <AuthField id="password" label="Password" autoComplete="new-password" minLength={8} password required />
        <AuthField id="password_confirmation" label="Confirm password" autoComplete="new-password" minLength={8} password required />
        <AuthSubmit pending={register.isPending}>{register.isPending ? "Creating account…" : "Create account"}</AuthSubmit>
      </form>
    </AuthForm>
  )
}

export { RegisterPage }
