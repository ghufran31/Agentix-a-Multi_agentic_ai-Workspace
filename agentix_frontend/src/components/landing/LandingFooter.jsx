
import { Sparkles } from "lucide-react"
import { Link } from "react-router-dom"

export function LandingFooter() {
  return (
    <footer className="relative z-10 border-t border-white/[0.06] py-7 px-6">
      <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">

        <Link to="/" className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-indigo-400" />
          <span className="font-bold text-sm">Agentix</span>
        </Link>

        <p className="text-xs text-slate-600">
          Intelligent Workforce. Autonomous Future.
        </p>

      </div>
    </footer>
  )
}
