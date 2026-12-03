import assert from "node:assert/strict"
import test from "node:test"
import { deadlineState, filterProjects, projectOptions, projectStats } from "./projectPresentation.js"

const rows = [
  { id: 1, name: "Orchard", status: "active", priority: "high", deadline: "2026-12-02", created_at: "2026-12-01" },
  { id: 2, name: "Beacon", status: "completed", priority: "high", deadline: "2026-11-20", created_at: "2026-11-12" },
  { id: 3, name: "Atlas", status: " on_hold ", priority: "Custom", deadline: null, created_at: "2026-12-03", description: "Orchard report" },
  { id: 4, name: "Relay", status: "cancelled", priority: "low", deadline: "2026-12-01", created_at: "2026-11-01" },
]

test("project statistics use the full directory and exclude closed projects from overdue", () => {
  assert.deepEqual(projectStats(rows, "2026-12-03"), { total: 4, active: 1, completed: 1, overdue: 1 })
  assert.equal(deadlineState("2026-12-03", "active", "2026-12-03"), "today")
  assert.equal(deadlineState(null, "active", "2026-12-03"), "scheduled")
})

test("search, status and priority combine without losing custom API values", () => {
  assert.deepEqual(projectOptions(rows, "priority", ["high", "low"]), ["high", "low", "custom"])
  const filters = { search: "Orchard", status: "on_hold", priority: "custom", sort: "name" }
  assert.deepEqual(filterProjects(rows, filters).map(row => row.id), [3])
  assert.deepEqual(filterProjects(rows, { ...filters, priority: "high" }), [])
})

test("directory sorting is deterministic and puts missing deadlines last", () => {
  const filter = sort => filterProjects(rows, { search: "", status: "", priority: "", sort }).map(row => row.id)
  assert.deepEqual(filter("deadline"), [2, 4, 1, 3])
  assert.deepEqual(filter("name"), [3, 2, 1, 4])
  assert.deepEqual(filter("recent"), [3, 1, 2, 4])
  assert.equal(rows[0].id, 1)
})
