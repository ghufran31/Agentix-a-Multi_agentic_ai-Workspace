import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api } from "@/lib/axios"
import { useAuthStore } from "@/stores/authStore"

const projectsPath = "/api/v1/projects/"
const projectPath = (id) => `${projectsPath}${id}/`
const normalizedId = (id) => String(id)

export const projectKeys = {
  list: ["projects"],
  detail: (id) => ["projects", normalizedId(id)],
  requirements: (id) => ["projects", normalizedId(id), "requirements"],
  members: (id) => ["projects", normalizedId(id), "members"],
}

function useProjectQuery(path, key, { enabled = true, list = false } = {}) {
  const userId = useAuthStore((state) => state.user?.id)
  return useQuery({
    queryKey: [...key, userId],
    enabled: enabled && userId != null,
    queryFn: async ({ signal }) => {
      const { data } = await api.get(path, { signal })
      if (list && !Array.isArray(data)) throw new Error("The project API returned an unexpected list.")
      return data
    },
  })
}

function useProjectMutation(mutate, key) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: mutate,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: key }),
  })
}

export function useProjects() {
  return useProjectQuery(projectsPath, projectKeys.list, { list: true })
}

export function useProject(id) {
  return useProjectQuery(projectPath(id), projectKeys.detail(id), { enabled: Boolean(id) })
}

export function useCreateProject() {
  return useProjectMutation(async (payload) => (await api.post(projectsPath, payload)).data, projectKeys.list)
}

export function useUpdateProject() {
  return useProjectMutation(
    async ({ id, ...payload }) => (await api.patch(projectPath(id), payload)).data,
    projectKeys.list,
  )
}

export function useDeleteProject() {
  return useProjectMutation(async (id) => (await api.delete(projectPath(id))).data, projectKeys.list)
}

function useProjectCollection(id, kind) {
  return useProjectQuery(`${projectPath(id)}${kind}/`, projectKeys[kind](id), {
    enabled: Boolean(id),
    list: true,
  })
}

function useCreateNested(projectId, kind) {
  return useProjectMutation(
    async (payload) => (await api.post(`${projectPath(projectId)}${kind}/`, payload)).data,
    projectKeys[kind](projectId),
  )
}

function useUpdateNested(projectId, kind) {
  return useProjectMutation(
    async ({ id, ...payload }) => (await api.patch(`${projectPath(projectId)}${kind}/${id}/`, payload)).data,
    projectKeys[kind](projectId),
  )
}

function useDeleteNested(projectId, kind) {
  return useProjectMutation(
    async (id) => (await api.delete(`${projectPath(projectId)}${kind}/${id}/`)).data,
    projectKeys[kind](projectId),
  )
}

export function useProjectRequirements(id) { return useProjectCollection(id, "requirements") }
export function useCreateRequirement(id) { return useCreateNested(id, "requirements") }
export function useUpdateRequirement(id) { return useUpdateNested(id, "requirements") }
export function useDeleteRequirement(id) { return useDeleteNested(id, "requirements") }
export function useProjectMembers(id) { return useProjectCollection(id, "members") }
export function useCreateProjectMember(id) { return useCreateNested(id, "members") }
export function useUpdateProjectMember(id) { return useUpdateNested(id, "members") }
export function useDeleteProjectMember(id) { return useDeleteNested(id, "members") }
