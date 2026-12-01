import { useState } from "react"
import { ArrowLeft, Eye, EyeOff, LoaderCircle, Moon, Sun } from "lucide-react"
import { Link } from "react-router-dom"
import { useUIStore } from "@/stores/uiStore"

export function AuthForm({ title, description, children, footer }) {
  const theme = useUIStore((state) => state.theme)
  const toggleTheme = useUIStore((state) => state.toggleTheme)

  return (
    <main className="grid min-h-screen grid-rows-[auto_1fr] bg-[#f5f5f7] text-[#1d1d1f] dark:bg-neutral-950 dark:text-neutral-100">
      <header className="mx-auto flex w-full max-w-7xl items-center justify-between px-6 py-6 sm:px-12">
        <Link to="/" className="inline-flex items-center gap-2 text-sm font-semibold transition-colors hover:text-blue-600">
          <ArrowLeft size={16} aria-hidden="true" />
          Agentix
        </Link>
        <button
          type="button"
          onClick={toggleTheme}
          aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
          className="rounded-full border border-black/10 bg-white p-2.5 transition-colors hover:bg-neutral-100 dark:border-white/10 dark:bg-neutral-900 dark:hover:bg-neutral-800"
        >
          {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
        </button>
      </header>

      <div className="grid place-items-center px-4 pb-12 pt-4 sm:px-6">
        <section aria-labelledby="auth-title" className="w-full max-w-[31rem] rounded-[2rem] border border-black/5 bg-white p-6 shadow-[0_12px_40px_rgba(0,0,0,0.06)] dark:border-white/10 dark:bg-neutral-900 sm:p-10">
          <h1 id="auth-title" className="text-3xl font-semibold tracking-tight sm:text-4xl">{title}</h1>
          <p className="mt-3 text-sm leading-6 text-neutral-600 dark:text-neutral-400">{description}</p>
          <div className="mt-7">{children}</div>
          <p className="mt-6 text-center text-sm text-neutral-600 dark:text-neutral-400">{footer}</p>
        </section>
      </div>
    </main>
  )
}

export function AuthField({ id, label, password = false, ...props }) {
  const [visible, setVisible] = useState(false)

  return (
    <div className="min-w-0 space-y-1.5">
      <label htmlFor={id} className="block text-sm font-medium">{label}</label>
      <div className="relative">
        <input
          id={id}
          name={id}
          type={password ? (visible ? "text" : "password") : "text"}
          className={`h-11 w-full rounded-xl border border-neutral-200 bg-[#fafafa] px-3 text-base transition-colors focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-neutral-700 dark:bg-neutral-950 ${password ? "pr-12" : ""}`}
          {...props}
        />
        {password && (
          <button type="button" aria-label={`${visible ? "Hide" : "Show"} ${label.toLowerCase()}`}
            onClick={() => setVisible((current) => !current)}
            className="absolute inset-y-0 right-1 grid w-10 place-items-center rounded-lg text-neutral-500 hover:text-blue-600">
            {visible ? <EyeOff size={17} /> : <Eye size={17} />}
          </button>
        )}
      </div>
    </div>
  )
}

export function AuthSubmit({ pending, children }) {
  return (
    <button type="submit" disabled={pending}
      className="flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-blue-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 disabled:cursor-wait disabled:opacity-70">
      {pending && <LoaderCircle size={16} className="motion-safe:animate-spin" aria-hidden="true" />}
      {children}
    </button>
  )
}

export function AuthNotice({ error = false, children }) {
  return (
    <p role={error ? "alert" : "status"}
      className={`rounded-xl border px-3 py-2 text-sm ${error
        ? "border-red-200 bg-red-50 text-red-800 dark:border-red-900 dark:bg-red-950 dark:text-red-200"
        : "border-blue-200 bg-blue-50 text-blue-900 dark:border-blue-900 dark:bg-blue-950 dark:text-blue-200"}`}>
      {children}
    </p>
  )
}
