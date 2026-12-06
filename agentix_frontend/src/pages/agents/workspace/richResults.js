const groups = {
  project: "database.get_project database.create_project database.list_projects database.update_project database.delete_project",
  employee: "database.list_employees database.get_employee database.create_employee database.update_employee database.delete_employee",
  profile: "database.get_employee_profile database.create_employee_profile database.update_employee_profile database.delete_employee_profile",
  skillAssignment: "database.list_employee_skills database.assign_employee_skill database.update_employee_skill database.remove_employee_skill",
  department: "database.list_departments database.get_department database.create_department database.update_department database.delete_department",
  skill: "database.list_skills database.get_skill database.create_skill database.update_skill database.delete_skill",
  agent: "database.list_ai_agents database.get_ai_agent database.create_ai_agent database.update_ai_agent database.delete_ai_agent",
  requirement: "project.list_requirements project.get_requirement project.create_requirement project.update_requirement project.delete_requirement",
  team: "project.list_team_members matching.assign_project_member matching.remove_project_member",
  specification: "project.plan project.analyze_existing",
  ranking: "matching.rank matching.list_recommendations matching.update_recommendation_status",
  mutation: "matching.save_recommendations",
  mail: "gmail.search gmail.get_message gmail.get_thread gmail.summarize gmail.compose gmail.resolve_employees gmail.send",
  evidence: "rag.answer research.search",
}
export const resultKinds = Object.fromEntries(Object.entries(groups).flatMap(
  ([kind, names]) => names.split(" ").map(name => [name, kind]),
))

const list = (value) => Array.isArray(value) ? value : []
const privateKey = /password|secret|token|credential|cookie|authorization|base64|api.?key|address|email|phone|date_of_birth|raw|metadata|reasoning|trace/i
export const readable = value => value.replaceAll("_", " ").replace(/^./, char => char.toUpperCase())
export function scalarFields(record, keys) {
  return (keys ?? Object.keys(record ?? {}).filter(key => !privateKey.test(key))).map(
    key => [key, record?.[key]],
  ).filter(([, value]) => (typeof value === "string" && value.trim()) ||
    typeof value === "boolean" || Number.isFinite(value)).slice(0, 12)
}

export function safeSourceUrl(value) {
  try {
    const url = new URL(value)
    return ["http:", "https:"].includes(url.protocol) && !url.username && !url.password ? url.href : null
  } catch {
    return null
  }
}

export function verifiedEmployeeSkills(tasks) {
  const byEmployee = new Map()
  for (const task of tasks) {
    if (task.status !== "completed" || task.capability !== "database.list_employee_skills") continue
    for (const row of list(task.result?.assignments)) {
      if (!Number.isInteger(row.employee_id) || typeof row.skill_name !== "string" || !row.skill_name.trim()) continue
      if (!byEmployee.has(row.employee_id)) byEmployee.set(row.employee_id, new Set())
      byEmployee.get(row.employee_id).add(row.skill_name.trim())
    }
  }
  return byEmployee
}

const entities = {
  project: ["project", "projects", ["name", "id", "status", "priority", "start_date", "deadline", "description", "requirement_count", "member_count"]],
  employee: ["employee", "employees", ["first_name", "last_name", "id", "employee_code", "department_name", "employment_status"]],
  profile: ["profile", "profiles", ["job_title", "employee_id", "education", "experience_years", "availability_status", "current_workload", "performance_score", "previous_project_score", "completed_projects", "employment_status"]],
  skillAssignment: ["assignment", "assignments", ["employee_name", "employee_id", "skill_name", "proficiency", "years_experience"]],
  department: ["department", "departments", ["name", "id", "description", "employee_count"]],
  skill: ["skill", "skills", ["name", "id", "category", "description", "assignment_count"]],
  agent: ["ai_agent", "agents", ["name", "id", "agent_type", "status", "description", "capabilities", "project_member_count", "recommendation_count"]],
  requirement: ["requirement", "requirements", ["requirement", "id", "priority", "deadline", "required_skills", "required_roles", "description"]],
  team: ["member", "members", ["candidate_name", "project_member_id", "role", "member_type", "status", "assigned_at"]],
}
const receiptFields = ["project_id", "employee_id", "employee_skill_id", "department_id", "skill_id", "ai_agent_id",
  "requirement_id", "project_member_id", "recommendation_id", "name", "deadline", "requirements_created", "saved_count",
  "reused_count", "role", "member_type", "status", "deleted", "removed", "duplicate_recovered"]

export function responseView(task) {
  const capability = task.capability ?? task.title ?? ""
  if (capability === "supervisor.entity_choices") return {
    title: `Select a ${task.presentation.kind}`, kind: "entityChoices", status: task.status,
    rows: task.presentation.records, token: task.presentation.token,
  }
  const title = readable(capability.split(".").at(-1) || "Result")
  const kind = resultKinds[capability] ?? "fallback"
  const data = { ...task.result, ...task.presentation }
  if (capability === "matching.assignment_summary") {
    const count = Number.isInteger(data.count) ? data.count : 0
    const project = Number.isInteger(data.project_id) ? ` to project #${data.project_id}` : ""
    return { title: "Team assignment", kind: "mutationConfirmation", status: task.status,
      text: `Assigned ${count} employee${count === 1 ? "" : "s"}${project}.` }
  }
  if (capability === "supervisor.entity_choices") return { title: `Matching ${data.kind} records`, kind: "entityChoices",
    status: task.status, rows: list(data.records), token: data.token }
  const base = { title, kind, capability, status: task.status }
  if (task.status !== "completed") return { ...base, text: task.error }
  if (data.count_only === true && Number.isInteger(data.total)) return { ...base, kind: "count", total: data.total }
  if (kind === "evidence") return { ...base, text: data.answer, researchMarkdown: data.research_markdown,
    findings: list(data.findings), sources: list(data.cited_sources), citations: list(data.citations) }
  if (kind === "ranking") return { ...base, rows: data.candidates ?? data.recommendations ?? (data.recommendation ? [data.recommendation] : []), total: data.total, offset: data.offset }
  if (capability === "database.list_employees" && data.order_by && Array.isArray(data.employees)) {
    const offset = Number.isInteger(data.offset) ? data.offset : 0
    const rows = data.employees.map((row, index) => ({
      ...row,
      rank: row.rank ?? offset + index + 1,
      employee_name: row.employee_name ||
        [row.first_name, row.last_name].filter(value => typeof value === "string" && value.trim()).join(" ") ||
        `Employee #${row.id}`,
    }))
    return { ...base, title: `Employees ranked by ${readable(data.order_by)}`, kind: "employeeRanking",
      rows, total: data.total, offset, preserveColumns: true,
      keys: ["rank", "employee_name", "department_name", "job_title", "performance_score",
        "experience_years", "availability_status", "current_workload"] }
  }
  if (kind === "specification") return { ...base, text: data.answer, specification: data.specification ?? data.proposal?.specification, fields: scalarFields(data, ["milestone_count", "current_requirement_count"]) }
  if (kind === "mail") return { ...base, rows: list(data.messages).map(message => Object.fromEntries(scalarFields(message, ["subject", "sender"]))),
    text: capability === "gmail.compose" ? data.body : undefined,
    fields: scalarFields(data, ["subject", "message_count", "has_more", "truncated", "has_summary", "address_count", "delivered", "duplicate_recovered"]) }
  if (kind === "mutation") return { ...base, fields: scalarFields(data, receiptFields) }
  if (entities[kind]) {
    const [record, records, keys] = entities[kind]
    if (Array.isArray(data[records])) return { ...base, rows: data[records], keys, total: data.total, offset: data.offset }
    if (data[record] && typeof data[record] === "object") {
      const recordFields = scalarFields(data[record], keys)
      return { ...base, record: Object.fromEntries(recordFields),
        fields: [...recordFields, ...scalarFields(data, receiptFields.filter(key => !keys.includes(key)))] }
    }
    return { ...base, fields: scalarFields(data, receiptFields) }
  }
  return { ...base, fields: scalarFields(data) }
}

export function conciseMutationTasks(tasks) {
  const terminal = tasks.filter(task => ["completed", "failed", "blocked", "cancelled"].includes(task.status))
  const groups = new Map()
  const summarized = new Set()
  const assignedRecommendations = new Set()
  for (const task of terminal) {
    if (task.capability !== "matching.assign_project_member" || task.status !== "completed") continue
    const result = task.result ?? task.output ?? {}
    if (!Number.isInteger(result.project_id)) continue
    const group = groups.get(result.project_id) ?? { count: 0 }
    group.count += 1
    if (Number.isInteger(result.recommendation_id)) assignedRecommendations.add(result.recommendation_id)
    groups.set(result.project_id, group)
    summarized.add(task)
  }
  if (!groups.size) return terminal
  for (const task of terminal) {
    if (task.capability !== "matching.update_recommendation_status") continue
    const result = task.result ?? task.output ?? {}
    const recommendationId = result.recommendation?.id
    if (assignedRecommendations.has(recommendationId)) summarized.add(task)
  }
  return [
    ...terminal.filter(task => !summarized.has(task)),
    ...[...groups].map(([project_id, group]) => ({
      id: `assignment-summary-${project_id}`,
      capability: "matching.assignment_summary",
      status: "completed",
      result: { project_id, count: group.count },
    })),
  ]
}

export function entityChoiceTask(choices) {
  if (!choices?.records?.length || !/^[a-f0-9]{16}$/.test(choices.token)) return null
  return { id: `entity-choices-${choices.token}`, capability: "supervisor.entity_choices",
    status: "completed", presentation: choices }
}

export function entityChoiceCommand(id, token) {
  return `Select entity ${id} ${token}`
}

export function matchingScoreText(score) {
  if (score == null || score === "") return ""
  const numeric = Number(score)
  if (!Number.isFinite(numeric) || numeric < 0 || numeric > 1) return String(score)
  return new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 3 }).format(numeric)
}

export function textOutsideResearchCards(text, tasks = []) {
  for (const task of tasks) {
    const markdown = task.status === "completed" && task.presentation?.research_markdown
    if (task.capability === "research.search" && markdown) text = text.replace(markdown, "")
  }
  return text.trim()
}
