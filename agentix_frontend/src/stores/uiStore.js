
import { create } from "zustand"

function getInitialTheme() {
  if (typeof window === "undefined") return "light"

  const stored = localStorage.getItem("agentix.theme")

  return stored === "dark" || stored === "light"
    ? stored
    : "light"
}

function applyTheme(theme) {
  document.documentElement.classList.toggle("dark", theme === "dark")
  document.documentElement.style.colorScheme = theme
}

const initialTheme = getInitialTheme()

applyTheme(initialTheme)

export const useUIStore = create((set) => ({
  theme: initialTheme,
  sidebarOpen: false,

  toggleTheme: () =>
    set((state) => {
      const nextTheme = state.theme === "light" ? "dark" : "light"

      localStorage.setItem("agentix.theme", nextTheme)
      applyTheme(nextTheme)

      return { theme: nextTheme }
    }),

  setSidebarOpen: (open) => set({ sidebarOpen: open }),

  toggleSidebar: () =>
    set((state) => ({ sidebarOpen: !state.sidebarOpen })),
}))
