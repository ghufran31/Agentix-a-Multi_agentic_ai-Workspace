import test from "node:test"
import assert from "node:assert/strict"
import { recentActivity, taskDescription } from "./activityPresentation.js"

test("compact activity keeps approvals and running work ahead of results", () => {
  const recent = { id: "recent", status: "completed", completedAt: "2026-12-06T10:00:00Z" }
  const old = { id: "old", status: "completed", completedAt: "2026-12-05T10:00:00Z" }
  const tasks = [old, recent, { id: "active", status: "running" }, { id: "approval", status: "waiting_approval" }]
  assert.deepEqual(recentActivity(tasks).map(task => task.id), ["approval", "active", "recent"])
  assert.equal(tasks[0], old)
})

test("task descriptions preserve available labels or translate registered capability names", () => {
  assert.equal(taskDescription({ capability: "matching.rank", title: "matching.rank" }), "Rank employees for the project")
  assert.equal(taskDescription({ capability: "database.list_departments" }), "List departments")
  assert.equal(taskDescription({ description: "Look up the authorized project" }), "Look up the authorized project")
})
