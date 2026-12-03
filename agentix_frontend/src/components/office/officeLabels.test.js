import assert from "node:assert/strict"
import test from "node:test"
import { placeOfficeLabels } from "./officeLabels.js"

test("office labels prioritize the selected agent and separate overlapping agents", () => {
  const anchor = { x: 105, y: 80, halfWidth: 40 }
  const labels = placeOfficeLabels([
    { ...anchor, id: "room", priority: 0 },
    { ...anchor, id: "idle", priority: 1, agent: true },
    { ...anchor, id: "selected", priority: 3, agent: true },
    { ...anchor, x: -2, id: "offscreen", priority: 3, agent: true },
  ], 220, 150)
  assert.equal(labels.get("selected").y, 80)
  assert.equal(labels.get("idle").y, 57)
  assert.equal(labels.has("room"), false)
  assert.equal(labels.has("offscreen"), false)
})
