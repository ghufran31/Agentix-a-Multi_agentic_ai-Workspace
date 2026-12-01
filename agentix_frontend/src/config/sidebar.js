import { Bot, Activity, Sparkles, Cpu } from "lucide-react"

export const sidebarGroups = [
  {
    label: "AGENTS",
    items: [
      { title: "Agents",   href: "/agents",   icon: Bot },
      { title: "Workflow", href: "/workflow", icon: Activity },
    ],
  },
  {
    label: "AI",
    items: [
      { title: "AI Studio", href: "/ai",     icon: Sparkles, badge: "new" },
      { title: "Models",    href: "/models", icon: Cpu },
    ],
  },
]