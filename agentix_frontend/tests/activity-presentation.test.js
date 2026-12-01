import assert from "node:assert/strict"
import test from "node:test"
import { durationBetween, executionGroups } from "../src/components/activity/activityPresentation.js"

test("only explicitly grouped tasks appear together in a parallel branch", () => {
  const plan = [
    { id: "supervisor" },
    { id: "database", parallelGroup: "discovery" },
    { id: "research", parallelGroup: "discovery" },
    { id: "project", dependencies: ["database", "research"] },
  ]
  const display = executionGroups(plan).map(({ tasks, parallel }) => ({
    parallel, ids: tasks.map((task) => task.id),
  }))
  assert.deepEqual(display, [
    { parallel: false, ids: ["supervisor"] },
    { parallel: true, ids: ["database", "research"] },
    { parallel: false, ids: ["project"] },
  ])
})

test("missing or invalid timestamps never produce a fabricated duration", () => {
  const start = "2026-11-30T09:00:00.000Z"
  assert.equal(durationBetween(start, undefined), null)
  assert.equal(durationBetween(start, "invalid"), null)
  assert.equal(durationBetween(start, "2026-11-30T08:59:59.000Z"), null)
  assert.equal(durationBetween(start, "2026-11-30T09:00:00.250Z"), "<1 sec")
  assert.equal(durationBetween(start, "2026-11-30T09:01:01.000Z"), "1 min 1 sec")
})
