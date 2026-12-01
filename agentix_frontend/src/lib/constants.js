export const ROLES = {
  OWNER: "owner",
  ADMIN: "admin",
  MANAGER: "manager",
  MEMBER: "member",
}

export const WRITER_ROLES = [ROLES.OWNER, ROLES.ADMIN, ROLES.MANAGER]

export const ROLE_LABELS = {
  owner: "Owner",
  admin: "Admin",
  manager: "Manager",
  member: "Member",
}

export const AVAILABILITY_STATUSES = ["available", "partially_available", "unavailable"]
export const AVAILABILITY_LABELS = {
  available: "Available",
  partially_available: "Partially available",
  unavailable: "Unavailable",
}

export const EMPLOYMENT_STATUSES = ["active", "inactive", "on_leave"]
export const EMPLOYMENT_LABELS = {
  active: "Active",
  inactive: "Inactive",
  on_leave: "On leave",
}

export const PROJECT_STATUSES = ["draft", "active", "on_hold", "completed", "cancelled"]
export const PROJECT_STATUS_LABELS = {
  draft: "Draft",
  active: "Active",
  on_hold: "On hold",
  completed: "Completed",
  cancelled: "Cancelled",
}

export const PRIORITIES = ["low", "medium", "high", "urgent"]
export const PRIORITY_LABELS = {
  low: "Low",
  medium: "Medium",
  high: "High",
  urgent: "Urgent",
}

export const AGENT_STATUSES = ["active", "paused", "inactive"]
export const AGENT_STATUS_LABELS = {
  active: "Active",
  paused: "Paused",
  inactive: "Inactive",
}

export const CONNECTION_STATUSES = ["disconnected", "connected", "pending", "error"]
export const CONNECTION_STATUS_LABELS = {
  disconnected: "Disconnected",
  connected: "Connected",
  pending: "Pending",
  error: "Error",
}

export const RECOMMENDATION_STATUSES = ["pending", "accepted", "rejected"]
export const RECOMMENDATION_STATUS_LABELS = {
  pending: "Pending",
  accepted: "Accepted",
  rejected: "Rejected",
}

export const PROJECT_MEMBER_STATUSES = ["active", "inactive"]
export const PROJECT_MEMBER_TYPE_EMPLOYEE = "employee"
export const PROJECT_MEMBER_TYPE_AGENT = "ai_agent"