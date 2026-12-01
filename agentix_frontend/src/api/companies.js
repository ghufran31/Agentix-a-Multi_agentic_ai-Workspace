import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api } from "@/lib/axios"
import { useAuthStore } from "@/stores/authStore"
import { useCompanyStore } from "@/stores/companyStore"

const basePath = "/api/v1/companies/"

export const companyKeys = {
  list: (userId) => ["companies", userId],
  detail: (userId, id) => ["companies", userId, id],
  members: (userId, id) => ["companies", userId, id, "members"],
}

function requireList(data) {
  if (!Array.isArray(data)) throw new Error("The company API returned an unexpected list response.")
  return data
}

export function useCompanies() {
  const userId = useAuthStore((state) => state.user?.id)
  return useQuery({
    queryKey: companyKeys.list(userId),
    queryFn: async ({ signal }) => requireList((await api.get(basePath, { signal })).data),
    enabled: userId != null,
  })
}

export function useCompany(id) {
  const userId = useAuthStore((state) => state.user?.id)
  return useQuery({
    queryKey: companyKeys.detail(userId, id),
    queryFn: async ({ signal }) => (await api.get(`${basePath}${id}/`, { signal })).data,
    enabled: userId != null && id != null,
  })
}

export function useCompanyMembers(id) {
  const userId = useAuthStore((state) => state.user?.id)
  return useQuery({
    queryKey: companyKeys.members(userId, id),
    queryFn: async ({ signal }) =>
      requireList((await api.get(`${basePath}${id}/members/`, { signal })).data),
    enabled: userId != null && id != null,
  })
}

export function useActiveCompany() {
  const userId = useAuthStore((state) => state.user?.id)
  const activeCompanyId = useCompanyStore((state) => state.activeCompanyId)
  const setActiveCompany = useCompanyStore((state) => state.setActiveCompany)
  const listQuery = useCompanies()
  const companies = listQuery.data ?? []
  const company = companies.find(({ id }) => id === activeCompanyId) ?? companies[0] ?? null
  const membershipQuery = useCompanyMembers(company?.id)
  const membership = membershipQuery.isSuccess
    ? membershipQuery.data.find((member) => member.user.id === userId)
    : undefined

  return { ...listQuery, companies, company, membership, membershipQuery, setActiveCompany }
}

export function useCreateCompany() {
  const userId = useAuthStore((state) => state.user?.id)
  const queryClient = useQueryClient()
  const setActiveCompany = useCompanyStore((state) => state.setActiveCompany)
  return useMutation({
    mutationFn: async (payload) => (await api.post(basePath, payload)).data,
    onSuccess: (company) => {
      if (useAuthStore.getState().user?.id !== userId) return
      queryClient.setQueryData(companyKeys.list(userId), (list) => [
        ...(list ?? []).filter((item) => item.id !== company.id), company,
      ])
      queryClient.setQueryData(companyKeys.detail(userId, company.id), company)
      setActiveCompany(company)
      queryClient.invalidateQueries({ queryKey: companyKeys.list(userId) })
    },
  })
}

export function useUpdateCompany() {
  const userId = useAuthStore((state) => state.user?.id)
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, ...payload }) =>
      (await api.patch(`${basePath}${id}/`, payload)).data,
    onSuccess: (details, { id }) => {
      if (useAuthStore.getState().user?.id !== userId) return
      queryClient.setQueryData(companyKeys.list(userId), (list) =>
        list?.map((company) => company.id === id ? { ...company, ...details } : company))
      queryClient.setQueryData(companyKeys.detail(userId, id), (company) =>
        company ? { ...company, ...details } : undefined)
      queryClient.invalidateQueries({ queryKey: companyKeys.detail(userId, id) })
    },
  })
}
