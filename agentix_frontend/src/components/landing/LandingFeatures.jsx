
import {
  Users,
  BrainCircuit,
  Network
} from "lucide-react"

const features = [
  {
    icon: Users,
    title: "Human + AI Workforce",
    desc: "Bring human employees and intelligent AI agents together to build powerful teams."
  },
  {
    icon: BrainCircuit,
    title: "Intelligent Automation",
    desc: "Let AI agents understand tasks, make decisions and execute complex workflows."
  },
  {
    icon: Network,
    title: "Multi-Agent Collaboration",
    desc: "Connect specialized agents and coordinate their work through one intelligent system."
  }
]

export function LandingFeatures() {
  return (
    <section className="relative z-10 max-w-6xl mx-auto px-6 pt-20 pb-28">

      <div className="text-center mb-12">
        <p className="text-xs font-bold uppercase tracking-[0.25em] text-indigo-400 mb-3">
          Platform Capabilities
        </p>

        <h2 className="text-3xl md:text-4xl font-bold tracking-tight">
          Everything Your AI Workforce Needs
        </h2>

        <p className="text-slate-500 mt-4 max-w-xl mx-auto text-sm md:text-base">
          A unified environment to manage intelligent agents and human collaboration.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">

        {features.map((feature, index) => {
          const Icon = feature.icon

          return (
            <div
              key={index}
              className="group relative p-7 rounded-2xl bg-[#0b1020]/80 border border-white/[0.08] backdrop-blur-xl hover:border-indigo-500/40 hover:bg-indigo-500/[0.04] transition-all duration-300 hover:-translate-y-1"
            >
              <div className="h-12 w-12 rounded-xl bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center mb-6 group-hover:bg-indigo-500/20 transition-colors">
                <Icon className="h-6 w-6 text-indigo-400" />
              </div>

              <h3 className="text-lg font-bold mb-3">
                {feature.title}
              </h3>

              <p className="text-sm text-slate-400 leading-relaxed">
                {feature.desc}
              </p>

              <div className="absolute bottom-0 left-7 right-7 h-px bg-gradient-to-r from-transparent via-indigo-500/30 to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
            </div>
          )
        })}

      </div>
    </section>
  )
}
