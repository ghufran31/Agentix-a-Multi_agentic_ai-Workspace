import { Sparkles } from "lucide-react"
import { cn } from "@/lib/utils"

function Logo({ className, collapsed = false, size = "md" }) {
  const sizes = {
    sm: { box: "h-8 w-8", icon: "h-4 w-4", text: "text-base" },
    md: { box: "h-9 w-9", icon: "h-5 w-5", text: "text-lg" },
    lg: { box: "h-12 w-12", icon: "h-6 w-6", text: "text-2xl" },
  }
  const s = sizes[size] || sizes.md

  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <div
        className={cn(
          "relative flex items-center justify-center rounded-xl",
          "bg-gradient-to-br from-indigo-500 via-indigo-600 to-violet-600",
          "shadow-lg shadow-indigo-500/30",
          s.box
        )}
      >
        <Sparkles className={cn("text-white", s.icon)} />
        <div className="absolute inset-0 rounded-xl bg-gradient-to-br from-white/20 to-transparent" />
      </div>
      {!collapsed && (
        <span className={cn("font-bold tracking-tight text-white", s.text)}>
          Agentix
        </span>
      )}
    </div>
  )
}

export { Logo }