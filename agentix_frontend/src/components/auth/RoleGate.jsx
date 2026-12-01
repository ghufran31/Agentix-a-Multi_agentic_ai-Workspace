import { useAuthStore } from "@/stores/authStore"
import { WRITER_ROLES } from "@/lib/constants"
import { useCompanies, useCompanyMembers } from "@/api/companies"

function RoleGate({ companyId, allow = WRITER_ROLES, children, fallback = null }) {
  const userId = useAuthStore((state) => state.user?.id)
  const { data: companies = [] } = useCompanies()
  // Older workspace forms submit to the first company. Match that target
  // until those modules pass the company ID associated with each action.
  const targetCompanyId = companyId ?? companies[0]?.id
  const { data: members = [], isSuccess } = useCompanyMembers(targetCompanyId)
  const membership = isSuccess && userId != null
    ? members.find((item) => item.user?.id === userId)
    : null

  return membership && allow.includes(membership.role) ? children : fallback
}

export { RoleGate }
