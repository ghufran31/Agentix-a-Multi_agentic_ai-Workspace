
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api } from "@/lib/axios"
import { useAuthStore } from "@/stores/authStore"

export const deptKeys = {
  list: ["departments"],
  forUser: (userId) => ["departments", userId],
}

export const empKeys = {
  list: ["employees"],
  detail: (id) => ["employees", id],
  profile: (empId) => ["employees", empId, "profile"],
}

export const skillKeys = {
  list: ["skills"],
  detail: (id) => ["skills", id],
}

export const empSkillKeys = {
  list: ["employee-skills"],
  detail: (id) => ["employee-skills", id],
}

const getList = (data) => {
  if (Array.isArray(data)) return data
  if (Array.isArray(data?.results)) return data.results
  if (Array.isArray(data?.departments)) return data.departments
  if (Array.isArray(data?.data)) return data.data
  return []
}

// Departments
export function useDepartments() {
  const userId = useAuthStore((state) => state.user?.id)
  return useQuery({
    queryKey: deptKeys.forUser(userId),
    enabled: userId != null,
    queryFn: async ({ signal }) => {
      const { data } = await api.get("/api/v1/workforce/departments/", { signal })
      if (!Array.isArray(data)) {
        throw new Error("The server returned an unexpected department list.")
      }
      return data
    },
  })
}

export function useCreateDepartment() {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async (payload) =>
      (await api.post("/api/v1/workforce/departments/", payload)).data,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: deptKeys.list }),
  })
}

export function useUpdateDepartment() {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async ({ id, ...payload }) =>
      (await api.patch(`/api/v1/workforce/departments/${id}/`, payload)).data,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: deptKeys.list }),
  })
}

export function useDeleteDepartment() {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async (id) =>
      (await api.delete(`/api/v1/workforce/departments/${id}/`)).data,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: deptKeys.list }),
  })
}

// Employees
export function useEmployees() {
  return useQuery({
    queryKey: empKeys.list,
    queryFn: async () => {
      const response = await api.get("/api/v1/workforce/employees/")
      return getList(response.data)
    },
  })
}

export function useEmployee(id) {
  return useQuery({
    queryKey: empKeys.detail(id),
    queryFn: async () =>
      (await api.get(`/api/v1/workforce/employees/${id}/`)).data,
    enabled: !!id,
  })
}

export function useCreateEmployee() {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async (payload) => {
      console.log("CREATE EMPLOYEE REQUEST:", payload)
      return (await api.post("/api/v1/workforce/employees/", payload)).data
    },
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: empKeys.list }),
  })
}

export function useUpdateEmployee() {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async ({ id, ...payload }) =>
      (await api.patch(`/api/v1/workforce/employees/${id}/`, payload)).data,
    onSuccess: (_, vars) => {
      qc.invalidateQueries({ queryKey: empKeys.list })
      qc.invalidateQueries({ queryKey: empKeys.detail(vars.id) })
    },
  })
}

export function useDeleteEmployee() {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async (id) =>
      (await api.delete(`/api/v1/workforce/employees/${id}/`)).data,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: empKeys.list }),
  })
}

// Employee AI Profile
export function useEmployeeProfile(empId) {
  return useQuery({
    queryKey: empKeys.profile(empId),
    queryFn: async () =>
      (await api.get(`/api/v1/workforce/employees/${empId}/profile/`)).data,
    enabled: !!empId,
    retry: false,
  })
}

export function useCreateEmployeeProfile(empId) {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async (payload) =>
      (await api.post(`/api/v1/workforce/employees/${empId}/profile/`, payload)).data,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: empKeys.profile(empId) }),
  })
}

export function useUpdateEmployeeProfile(empId) {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async (payload) =>
      (await api.patch(`/api/v1/workforce/employees/${empId}/profile/`, payload)).data,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: empKeys.profile(empId) }),
  })
}

export function useDeleteEmployeeProfile(empId) {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async () =>
      (await api.delete(`/api/v1/workforce/employees/${empId}/profile/`)).data,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: empKeys.profile(empId) }),
  })
}

// Skills
export function useSkills() {
  return useQuery({
    queryKey: skillKeys.list,
    queryFn: async () => {
      const { data } = await api.get("/api/v1/workforce/skills/")
      if (!Array.isArray(data)) throw new Error("The server returned an unexpected skill list.")
      return data
    },
  })
}

export function useCreateSkill() {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async (payload) =>
      (await api.post("/api/v1/workforce/skills/", payload)).data,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: skillKeys.list }),
  })
}

export function useUpdateSkill() {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async ({ id, ...payload }) =>
      (await api.patch(`/api/v1/workforce/skills/${id}/`, payload)).data,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: skillKeys.list }),
  })
}

export function useDeleteSkill() {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async (id) =>
      (await api.delete(`/api/v1/workforce/skills/${id}/`)).data,
    onSuccess: () => Promise.all([
      qc.invalidateQueries({ queryKey: skillKeys.list }),
      qc.invalidateQueries({ queryKey: empSkillKeys.list }),
    ]),
  })
}

// Employee Skills
export function useEmployeeSkills() {
  return useQuery({
    queryKey: empSkillKeys.list,
    queryFn: async () => {
      const { data } = await api.get("/api/v1/workforce/employee-skills/")
      if (!Array.isArray(data)) throw new Error("The server returned an unexpected assignment list.")
      return data
    },
  })
}

export function useCreateEmployeeSkill() {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async (payload) =>
      (await api.post("/api/v1/workforce/employee-skills/", payload)).data,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: empSkillKeys.list }),
  })
}

export function useUpdateEmployeeSkill() {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async ({ id, ...payload }) =>
      (await api.patch(`/api/v1/workforce/employee-skills/${id}/`, payload)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: empSkillKeys.list }),
  })
}

export function useDeleteEmployeeSkill() {
  const qc = useQueryClient()

  return useMutation({
    mutationFn: async (id) =>
      (await api.delete(`/api/v1/workforce/employee-skills/${id}/`)).data,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: empSkillKeys.list }),
  })
}
