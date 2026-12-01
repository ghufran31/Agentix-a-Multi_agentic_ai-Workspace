
import { Link } from "react-router-dom"
import { Sparkles } from "lucide-react"
import { Button } from "@/components/ui/Button"

export function LandingNavbar() {
  return (
    <header className="relative z-30 max-w-7xl mx-auto w-full px-6 py-6">
      <nav className="flex items-center justify-between">

        <Link to="/" className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center shadow-lg shadow-indigo-500/30">
            <Sparkles className="h-5 w-5 text-white" />
          </div>
          <span className="text-2xl font-bold tracking-tight">
            Agentix<span className="text-indigo-400">.</span>
          </span>
        </Link>

        <div className="flex items-center gap-3">
          <Link to="/login">
            <Button variant="ghost" className="text-slate-300 hover:text-white hover:bg-white/5">
              Sign in
            </Button>
          </Link>

          <Link to="/register">
            <Button className="bg-white text-slate-950 hover:bg-slate-200 rounded-lg px-5">
              Get Started
            </Button>
          </Link>
        </div>

      </nav>
    </header>
  )
}
