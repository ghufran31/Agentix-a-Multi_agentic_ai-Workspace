const agentNames = {
  database: "Database Agent", project: "Project Agent", matching: "Employee Matching Agent",
  gmail: "Gmail Agent", supervisor: "Supervisor",
}

const titles = {
  "database.create_project": "Save project specification",
  "matching.assign_project_member": "Assign employee or agent to project",
  "gmail.send": "Send email",
}

const fieldLabels = {
  ai_agent_id: "AI agent ID", bcc: "BCC", cc: "CC", email: "Email", sha256: "SHA-256 fingerprint",
  affected_records: "Affected records", changes: "Proposed changes", target: "Affected record",
  requirements_not_persisted: "Requirements excluded from the save",
  additional_fields_not_persisted: "Specification sections excluded from the save",
}

export function approvalLabel(key) {
  return Object.hasOwn(fieldLabels, key) ? fieldLabels[key] : key.replaceAll("_", " ").replace(/\b(id|ai)\b/gi, word => word.toUpperCase())
    .replace(/^./, char => char.toUpperCase())
}

export function approvalPresentation(approval, agentId) {
  const review = approval.details
  const fields = review && typeof review === "object" && !Array.isArray(review)
    ? Object.entries(review).filter(([key]) => !["operation", "warning", "confirmation_required"].includes(key))
    : review == null ? [] : [["details", review]]
  return {
    title: titles[approval.capability] ?? (typeof review?.operation === "string"
      ? approvalLabel(review.operation) : approval.title || "Review proposed action"),
    agent: agentNames[approval.capability?.split(".")[0] || agentId] ?? "Workflow agent",
    warning: typeof review?.warning === "string" ? review.warning : null,
    destructive: review?.confirmation_required === true,
    fields,
  }
}

export const approvalStatuses = {
  approved: "Approved", rejected: "Rejected", cancelled: "Cancelled", submitted: "Decision submitted",
  expired: "Expired", invalid: "Invalid decision", closed: "Request closed",
}
