import { useEffect } from "react"
import { useQueryClient } from "@tanstack/react-query"
import { useMe } from "@/api/auth"
import { sessionClient } from "@/lib/axios"
import { useAuthStore } from "@/stores/authStore"

function AuthBootstrap({ children }) {
  const phase = useAuthStore((state) => state.phase)
  const queryClient = useQueryClient()
  const { data, isSuccess } = useMe(phase === "verifying")

  useEffect(() => {
    sessionClient.onExpired(() => {
      useAuthStore.getState().clearIdentity()
      queryClient.clear()
    })
    return () => sessionClient.onExpired(() => {})
  }, [queryClient])

  useEffect(() => {
    if (phase === "verifying" && isSuccess) useAuthStore.getState().setUser(data)
  }, [data, isSuccess, phase])

  return children
}

export { AuthBootstrap }
