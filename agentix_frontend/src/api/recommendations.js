import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api } from "@/lib/axios"
import { useAuthStore } from "@/stores/authStore"

const basePath = "/api/v1/recommendations/"
export const recKeys = {
  all: ["recommendations"],
  byProject: (projectId, userId) => ["recommendations", userId, "project", projectId],
}

export function useProjectRecommendations(projectId) {
  const userId = useAuthStore((state) => state.user?.id)
  return useQuery({
    queryKey: recKeys.byProject(projectId, userId),
    enabled: projectId != null && userId != null,
    queryFn: async ({ signal }) => {
      const { data } = await api.get(`${basePath}projects/${projectId}/`, { signal })
      if (!Array.isArray(data)) throw new Error("The recommendation list response was invalid.")
      return data
    },
  })
}

function useRecommendationMutation(mutationFn) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: recKeys.all }),
  })
}

export function useCreateRecommendation() {
  return useRecommendationMutation(async (payload) => (await api.post(basePath, payload)).data)
}

export function useUpdateRecommendation() {
  return useRecommendationMutation(async ({ id, ...payload }) =>
    (await api.patch(`${basePath}${id}/`, payload)).data)
}

export function useDeleteRecommendation() {
  return useRecommendationMutation(async (id) => (await api.delete(`${basePath}${id}/`)).data)
}
