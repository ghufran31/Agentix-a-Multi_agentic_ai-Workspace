import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { api, publicApi, sessionClient, validTokens } from "@/lib/axios"
import { useAuthStore } from "@/stores/authStore"

export const authKeys = { me: ["auth", "me"] }

function validateProfile(user) {
  if (!Number.isInteger(user?.id) || typeof user.username !== "string") {
    throw new Error("The server returned an invalid profile.")
  }
  return user
}

export function useMe(enabled = true) {
  return useQuery({
    queryKey: authKeys.me,
    queryFn: async ({ signal }) => validateProfile((await api.get("/api/v1/accounts/me/", { signal })).data),
    enabled,
    staleTime: 5 * 60 * 1000,
    retry: false,
  })
}

export function useLogin() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ username, password }) => {
      const { data: tokens } = await publicApi.post("/api/v1/accounts/login/", { username, password })
      if (!validTokens(tokens)) throw new Error("The server returned an invalid session.")
      try {
        const { data: user } = await publicApi.get("/api/v1/accounts/me/", {
          headers: { Authorization: `Bearer ${tokens.access}` },
        })
        validateProfile(user)
        return { tokens, user }
      } catch (error) {
        // A failed profile verification must not leave a usable local session.
        await publicApi.post("/api/v1/accounts/logout/", { refresh: tokens.refresh }).catch(() => {})
        throw error
      }
    },
    onSuccess: async ({ tokens, user }) => {
      await queryClient.cancelQueries()
      queryClient.clear()
      useAuthStore.getState().clearIdentity()
      queryClient.setQueryData(authKeys.me, user)
      useAuthStore.getState().login(tokens.access, tokens.refresh, user)
    },
  })
}

export function useRegister() {
  return useMutation({
    mutationFn: async (payload) => (await publicApi.post("/api/v1/accounts/register/", payload)).data,
  })
}

export function useLogout() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async () => {
      const revocation = sessionClient.endSession()
      useAuthStore.getState().clearIdentity()
      queryClient.clear()
      try {
        await revocation
      } catch {
        useAuthStore.getState().setLogoutWarning(true)
      }
    },
  })
}
