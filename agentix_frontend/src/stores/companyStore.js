import { create } from "zustand"

export const useCompanyStore = create((set) => ({
  activeCompanyId: null,
  setActiveCompany: (company) => set({ activeCompanyId: company?.id ?? null }),
  clearActiveCompany: () => set({ activeCompanyId: null }),
}))
