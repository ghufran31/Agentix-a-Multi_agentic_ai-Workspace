export function readable(value) {
  return value ? value.replaceAll("_", " ") : "Not set"
}

export function displayDate(value) {
  if (!value) return "Not set"
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    const parsed = new Date(value)
    return Number.isNaN(parsed.getTime()) ? "Not set" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(parsed)
  }
  // Render a date-only field as a calendar date in any browser time zone.
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeZone: "UTC" })
    .format(new Date(`${value}T00:00:00Z`))
}

export function calendarDay(now = new Date()) {
  return [now.getFullYear(), String(now.getMonth() + 1).padStart(2, "0"), String(now.getDate()).padStart(2, "0")].join("-")
}

const normalized = value => (value ?? "").trim().toLowerCase()
const closed = project => ["completed", "cancelled"].includes(normalized(project.status))
const deadline = value => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value) ? value : null

export function deadlineState(value, status, today = calendarDay()) {
  const due = deadline(value)
  if (!due || closed({ status })) return "scheduled"
  if (due < today) return "overdue"
  return due === today ? "today" : "scheduled"
}

export function projectStats(projects, today = calendarDay()) {
  return {
    total: projects.length,
    active: projects.filter(project => normalized(project.status) === "active").length,
    completed: projects.filter(project => normalized(project.status) === "completed").length,
    overdue: projects.filter(project => deadlineState(project.deadline, project.status, today) === "overdue").length,
  }
}

export function projectOptions(projects, key, defaults) {
  return [...new Set([...defaults, ...projects.map(project => normalized(project[key])).filter(Boolean)])]
}

export function filterProjects(projects, { search, status, priority, sort }) {
  const term = normalized(search)
  const matches = projects.filter(project =>
    (!status || normalized(project.status) === status) &&
    (!priority || normalized(project.priority) === priority) &&
    [project.name, project.description, readable(project.status), readable(project.priority)]
      .some(value => normalized(value).includes(term)))
  if (sort === "deadline") return matches.sort((a, b) =>
    (deadline(a.deadline) ?? "9999-99-99").localeCompare(deadline(b.deadline) ?? "9999-99-99") ||
    a.name.localeCompare(b.name))
  if (sort === "name") return matches.sort((a, b) => a.name.localeCompare(b.name))
  return matches.sort((a, b) => (b.created_at ?? "").localeCompare(a.created_at ?? "") || b.id - a.id)
}
