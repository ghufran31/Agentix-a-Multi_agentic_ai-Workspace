
import { Link } from "react-router-dom"
import {
  ArrowRight,
  Bot,
  LayoutDashboard,
  Sparkles,
  Zap
} from "lucide-react"
import { Button } from "@/components/ui/Button"
import { ParticleHead3D } from "@/components/3d/ParticleHead3D"

export function LandingHero() {
  return (
    <section className="relative min-h-[650px] flex flex-col items-center justify-center text-center px-6 pt-12">

      <div className="absolute inset-0 flex items-center justify-center pointer-events-none opacity-40">
        <div className="w-full max-w-5xl h-[600px]">
          <ParticleHead3D />
        </div>
      </div>

      <div className="relative z-10 max-w-5xl mx-auto">

        <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-indigo-500/10 border border-indigo-400/20 text-indigo-300 text-xs md:text-sm font-medium mb-9 backdrop-blur-xl">
          <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse shadow-[0_0_10px_#34d399]" />
          Next Generation Multi-Agent Platform
          <Sparkles className="h-3.5 w-3.5" />
        </div>

        <h1 className="text-5xl sm:text-6xl md:text-7xl lg:text-[82px] font-black tracking-tight leading-[1.08] mb-7">
          Build Your
          <br />
          <span className="text-transparent bg-clip-text bg-gradient-to-r from-indigo-400 via-violet-400 to-cyan-400">
            AI Workforce
          </span>
        </h1>

        <p className="text-base md:text-xl text-slate-400 max-w-2xl mx-auto leading-relaxed mb-10">
          One intelligent platform. Multiple AI agents. Unlimited possibilities.
          Create, manage and orchestrate autonomous AI employees that work together
          to transform your business.
        </p>

        <div className="flex flex-col items-center gap-5">

          <Link to="/agents">
            <Button
              size="lg"
              className="group relative h-16 px-9 rounded-xl text-base md:text-lg font-semibold bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white border border-indigo-400/40 shadow-[0_0_40px_rgba(99,102,241,0.35)] hover:shadow-[0_0_55px_rgba(99,102,241,0.5)] transition-all duration-300 hover:scale-105"
            >
              <Bot className="mr-3 h-6 w-6" />
              Explore AI Agent Dashboard
              <ArrowRight className="ml-3 h-5 w-5 transition-transform group-hover:translate-x-1" />
            </Button>
          </Link>

          <div className="flex items-center gap-2 text-sm text-slate-500">
            <Zap className="h-3.5 w-3.5 text-indigo-400" />
            Powered by intelligent multi-agent orchestration
          </div>

        </div>

        <div className="mt-12 flex items-center justify-center">
          <Link
            to="/dashboard"
            className="group flex items-center gap-3 px-4 py-2.5 rounded-lg border border-white/10 bg-white/[0.03] hover:bg-white/[0.07] hover:border-white/20 transition-all duration-300"
          >
            <LayoutDashboard className="h-4 w-4 text-slate-500 group-hover:text-indigo-400 transition-colors" />

            <span className="text-sm text-slate-400 group-hover:text-white transition-colors">
              Prefer manual management?
            </span>

            <span className="text-sm font-semibold text-slate-300 group-hover:text-indigo-400 transition-colors">
              Manual Workspace
            </span>

            <ArrowRight className="h-3.5 w-3.5 text-slate-500 group-hover:translate-x-1 transition-all" />
          </Link>
        </div>

      </div>
    </section>
  )
}
