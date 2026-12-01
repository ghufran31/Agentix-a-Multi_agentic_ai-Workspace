import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api } from "@/lib/axios"

export const connKeys = { list: ["connections"] }
export const integrationKeys = {
  providers: (companyId) => ["integration-providers", companyId],
  health: (companyId) => ["integration-health", companyId],
}

export function useProviderCatalog(companyId) {
  return useQuery({
    queryKey: integrationKeys.providers(companyId),
    queryFn: async ({ signal }) =>
      (await api.get("/api/v1/integrations/providers/", {
        params: { company_id: companyId },
        signal,
      })).data,
    enabled: companyId != null,
  })
}

export function useGoogleHealth(companyId) {
  return useQuery({
    queryKey: integrationKeys.health(companyId),
    queryFn: async ({ signal }) =>
      (await api.get("/api/v1/integrations/google/health/", {
        params: { company_id: companyId },
        signal,
      })).data,
    enabled: companyId != null,
  })
}

export function useGoogleAuthorize(companyId) {
  return useMutation({
    mutationFn: async ({ access = "read" } = {}) =>
      (await api.post("/api/v1/integrations/google/authorize/", {
        company_id: companyId,
        access,
        browser_handoff: true,
      })).data,
  })
}

export function useGoogleReconnect(companyId) {
  return useMutation({
    mutationFn: async ({ access = "read" } = {}) =>
      (await api.post("/api/v1/integrations/google/reconnect/", {
        company_id: companyId,
        access,
        browser_handoff: true,
      })).data,
  })
}

export function useGoogleDisconnect(companyId) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async () =>
      (await api.delete("/api/v1/integrations/google/connection/", {
        params: { company_id: companyId },
      })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: integrationKeys.providers(companyId) })
      qc.invalidateQueries({ queryKey: integrationKeys.health(companyId) })
      qc.invalidateQueries({ queryKey: connKeys.list })
    },
  })
}

export function useConnections() {
  return useQuery({
    queryKey: connKeys.list,
    queryFn: async () => (await api.get("/api/v1/integrations/")).data,
  })
}
export function useCreateConnection() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (payload) => (await api.post("/api/v1/integrations/", payload)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: connKeys.list }),
  })
}
export function useDeleteConnection() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (id) => (await api.delete(`/api/v1/integrations/${id}/`)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: connKeys.list }),
  })
}
