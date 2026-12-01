import { Bot, Database, FolderKanban, Cpu, CheckCircle2 } from "lucide-react"

const nodesData = [
  { id: "supervisor", label: "Supervisor", icon: Cpu, color: "text-purple-400", border: "border-purple-500" },
  { id: "db_agent", label: "Database Agent", icon: Database, color: "text-cyan-400", border: "border-cyan-500" },
  { id: "project_agent", label: "Project Agent", icon: FolderKanban, color: "text-green-400", border: "border-green-500" },
  { id: "result", label: "Output", icon: Bot, color: "text-amber-400", border: "border-amber-500" },
]

export function AgentWorkflow({ activeStep }) {
  // activeStep: 0 = Idle, 1 = DB Agent, 2 = Project Agent, 3 = Output, 4 = Done
  return (
    <div className="relative w-full h-[300px] flex items-center justify-center">
      {/* Connecting Lines (SVG) */}
      <svg className="absolute inset-0 w-full h-full pointer-events-none" style={{ zIndex: 0 }}>
        {/* Supervisor to DB Agent */}
        <path d="M 250 150 C 350 150, 350 80, 450 80" fill="none" stroke="rgba(255,255,255,0.1)" strokeWidth="2" />
        {/* Supervisor to Project Agent */}
        <path d="M 250 150 C 350 150, 350 220, 450 220" fill="none" stroke="rgba(255,255,255,0.1)" strokeWidth="2" />
        {/* DB Agent to Output */}
        <path d="M 550 80 C 650 80, 650 150, 750 150" fill="none" stroke="rgba(255,255,255,0.1)" strokeWidth="2" />
        {/* Project Agent to Output */}
        <path d="M 550 220 C 650 220, 650 150, 750 150" fill="none" stroke="rgba(255,255,255,0.1)" strokeWidth="2" />

        {/* Animated Flow Lines (Live effect) */}
        {activeStep >= 1 && (
          <path d="M 250 150 C 350 150, 350 80, 450 80" fill="none" stroke="rgba(6,182,212,0.8)" strokeWidth="3" strokeDasharray="10 10" className="animate-[dash_2s_linear_infinite]" />
        )}
        {activeStep >= 2 && (
          <path d="M 250 150 C 350 150, 350 220, 450 220" fill="none" stroke="rgba(34,197,94,0.8)" strokeWidth="3" strokeDasharray="10 10" className="animate-[dash_2s_linear_infinite]" />
        )}
        {activeStep >= 3 && (
          <>
            <path d="M 550 80 C 650 80, 650 150, 750 150" fill="none" stroke="rgba(6,182,212,0.8)" strokeWidth="3" strokeDasharray="10 10" className="animate-[dash_2s_linear_infinite]" />
            <path d="M 550 220 C 650 220, 650 150, 750 150" fill="none" stroke="rgba(34,197,94,0.8)" strokeWidth="3" strokeDasharray="10 10" className="animate-[dash_2s_linear_infinite]" />
          </>
        )}
      </svg>

      {/* Nodes */}
      <div className="relative z-10 flex items-center justify-between w-[800px] max-w-full px-4">

        {/* Supervisor */}
        <div className={`flex flex-col items-center gap-2 transition-all duration-500 ${activeStep >= 1 && activeStep < 4 ? 'scale-110 drop-shadow-[0_0_15px_rgba(168,85,247,0.8)]' : ''}`}>
          <div className={`h-16 w-16 rounded-full border-2 bg-slate-900 flex items-center justify-center ${activeStep >= 1 ? 'border-purple-500 text-purple-400' : 'border-white/20 text-slate-500'}`}>
            <Cpu className="h-8 w-8" />
          </div>
          <span className="text-xs font-bold text-slate-300">Supervisor</span>
          {activeStep > 0 && activeStep < 4 && <span className="text-[10px] text-purple-400 animate-pulse">Processing...</span>}
        </div>

        {/* Middle Agents */}
        <div className="flex flex-col gap-20">

          {/* DB Agent */}
          <div className={`flex flex-col items-center gap-2 transition-all duration-500 ${activeStep === 1 ? 'scale-110 drop-shadow-[0_0_15px_rgba(6,182,212,0.8)]' : ''}`}>
            <div className={`h-14 w-14 rounded-full border-2 bg-slate-900 flex items-center justify-center ${activeStep >= 1 ? 'border-cyan-500 text-cyan-400' : 'border-white/20 text-slate-500'}`}>
              <Database className="h-6 w-6" />
            </div>
            <span className="text-xs font-bold text-slate-300">DB Agent</span>
            {activeStep === 1 && <span className="text-[10px] text-cyan-400 animate-pulse">Fetching Data...</span>}
          </div>

          {/* Project Agent */}
          <div className={`flex flex-col items-center gap-2 transition-all duration-500 ${activeStep === 2 ? 'scale-110 drop-shadow-[0_0_15px_rgba(34,197,94,0.8)]' : ''}`}>
            <div className={`h-14 w-14 rounded-full border-2 bg-slate-900 flex items-center justify-center ${activeStep >= 2 ? 'border-green-500 text-green-400' : 'border-white/20 text-slate-500'}`}>
              <FolderKanban className="h-6 w-6" />
            </div>
            <span className="text-xs font-bold text-slate-300">Project Agent</span>
            {activeStep === 2 && <span className="text-[10px] text-green-400 animate-pulse">Planning...</span>}
          </div>
        </div>

        {/* Output Node */}
        <div className={`flex flex-col items-center gap-2 transition-all duration-500 ${activeStep === 3 || activeStep === 4 ? 'scale-110 drop-shadow-[0_0_15px_rgba(245,158,11,0.8)]' : ''}`}>
          <div className={`h-16 w-16 rounded-full border-2 bg-slate-900 flex items-center justify-center ${activeStep >= 3 ? 'border-amber-500 text-amber-400' : 'border-white/20 text-slate-500'}`}>
            {activeStep === 4 ? <CheckCircle2 className="h-8 w-8" /> : <Bot className="h-8 w-8" />}
          </div>
          <span className="text-xs font-bold text-slate-300">Result</span>
          {activeStep === 4 && <span className="text-[10px] text-amber-400">Done!</span>}
        </div>

      </div>
    </div>
  )
}
