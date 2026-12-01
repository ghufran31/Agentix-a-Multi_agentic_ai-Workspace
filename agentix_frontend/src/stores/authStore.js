import { create } from "zustand"
import { sessionClient, tokenStorage } from "@/lib/axios"
import { useCompanyStore } from "@/stores/companyStore"

export const useAuthStore = create((set) => ({
  user: null,
  isAuthenticated: false,
  phase: tokenStorage.getAccess() || tokenStorage.getRefresh() ? "verifying" : "guest",
  logoutWarning: false,
  setLogoutWarning: (logoutWarning) => set({ logoutWarning }),
  setUser: (user) => set({ user, isAuthenticated: Boolean(user), phase: user ? "ready" : "guest" }),
  login: (access, refresh, user) => {
    sessionClient.startSession(access, refresh)
    set({ user, isAuthenticated: true, phase: "ready", logoutWarning: false })
  },
  clearIdentity: () => {
    useCompanyStore.getState().clearActiveCompany()
    set({ user: null, isAuthenticated: false, phase: "guest" })
  },
}))
