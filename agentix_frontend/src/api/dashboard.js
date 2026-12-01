import { useQuery } from "@tanstack/react-query"
import { api } from "@/lib/axios"
import { useAuthStore } from "@/stores/authStore"

export function useDashboardAnalytics(companyId) {
  const userId = useAuthStore((state) => state.user?.id)
  return useQuery({
    queryKey: ["dashboard-analytics", userId, companyId],
    queryFn: async ({ signal }) => (
      await api.get(`/api/v1/companies/${companyId}/dashboard/`, { signal })
    ).data,
    enabled: userId != null && companyId != null,
    staleTime: 0,
  })
}
