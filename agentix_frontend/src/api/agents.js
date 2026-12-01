import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api } from "@/lib/axios"

export const agentKeys = { list: ["agents"], detail: (id) => ["agents", id] }

export function useAgents() {
  return useQuery({
    queryKey: agentKeys.list,
    queryFn: async () => (await api.get("/api/v1/agents/")).data,
  })
}
export function useCreateAgent() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (payload) => (await api.post("/api/v1/agents/", payload)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: agentKeys.list }),
  })
}
export function useUpdateAgent() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, ...payload }) =>
      (await api.patch(`/api/v1/agents/${id}/`, payload)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: agentKeys.list }),
  })
}
export function useDeleteAgent() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (id) => (await api.delete(`/api/v1/agents/${id}/`)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: agentKeys.list }),
  })
}