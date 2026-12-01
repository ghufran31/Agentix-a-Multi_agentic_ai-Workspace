export function filterAgents(agents, { companyId, search = "", status = "all" }) {
  if (!Array.isArray(agents) || companyId == null) return []

  const term = search.trim().toLocaleLowerCase()
  return agents.filter((agent) => {
    if (String(agent.company) !== String(companyId)) return false
    if (status !== "all" && agent.status !== status) return false
    if (!term) return true

    return [agent.name, agent.agent_type, agent.description, agent.capabilities]
      .some((value) => String(value ?? "").toLocaleLowerCase().includes(term))
  })
}

export function buildAgentPayload(values, companyId) {
  const numericCompanyId = Number(companyId)
  if (!Number.isInteger(numericCompanyId) || numericCompanyId < 1) {
    throw new Error("Select a company before saving an agent.")
  }

  const name = String(values.name ?? "").trim()
  const agentType = String(values.agent_type ?? "").trim()
  const status = String(values.status ?? "").trim()
  const description = String(values.description ?? "").trim()
  const capabilities = String(values.capabilities ?? "").trim()

  if (!name) throw new Error("Agent name is required.")
  if (name.length > 150) throw new Error("Agent name must be 150 characters or fewer.")
  if (agentType.length > 100) throw new Error("Agent type must be 100 characters or fewer.")
  if (!status) throw new Error("Status is required.")
  if (status.length > 50) throw new Error("Status must be 50 characters or fewer.")

  return {
    company: numericCompanyId,
    name,
    agent_type: agentType || null,
    description: description || null,
    capabilities: capabilities || null,
    status,
  }
}
