import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api } from "@/lib/axios"
import { useAuthStore } from "@/stores/authStore"

const route = "/api/v1/documents/"

export function useDocuments({ includeIndexStatus = false } = {}) {
  const userId = useAuthStore((state) => state.user?.id)

  return useQuery({
    queryKey: ["documents", userId, includeIndexStatus],
    queryFn: async ({ signal }) => {
      const { data } = await api.get(route, {
        signal,
        params: includeIndexStatus ? { include_index_status: true } : undefined,
      })
      if (!Array.isArray(data)) throw new Error("The document list response was invalid.")
      return data
    },
    enabled: userId != null,
  })
}

function useDocumentMutation(mutationFn) {
  const queryClient = useQueryClient()
  const userId = useAuthStore((state) => state.user?.id)
  return useMutation({
    mutationFn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["documents", userId] }),
  })
}

export function useCreateDocument() {
  return useDocumentMutation(async (payload) => (await api.post(route, payload)).data)
}

export function useDeleteDocument() {
  return useDocumentMutation(async (id) => (await api.delete(`${route}${id}/`)).data)
}

export function useIndexDocument() {
  return useDocumentMutation(async ({ id, file, reportProgress }) => {
    let data = {}
    if (file) {
      data = new FormData()
      data.append("file", file)
    }
    const response = await api.post(`${route}${id}/index/`, data, {
      timeout: 120000,
      onUploadProgress: file && reportProgress
        ? ({ loaded, total }) => reportProgress(total ? Math.round(100 * loaded / total) : null)
        : undefined,
    })
    return response.data
  })
}
