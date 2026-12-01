import assert from "node:assert/strict"
import test from "node:test"
import { observeOfficeContext } from "./officeContext.js"

test("context loss requests restoration, invalidates on recovery, and removes listeners on cleanup", () => {
  const canvas = new EventTarget()
  const changes = []
  const unsubscribe = observeOfficeContext(canvas, lost => changes.push(lost), () => changes.push("redraw"))
  const loss = new Event("webglcontextlost", { cancelable: true })
  canvas.dispatchEvent(loss)
  assert.equal(loss.defaultPrevented, true)
  canvas.dispatchEvent(new Event("webglcontextrestored"))
  assert.deepEqual(changes, [true, false, "redraw"])
  unsubscribe()
  assert.equal(canvas.dispatchEvent(new Event("webglcontextlost", { cancelable: true })), true)
  canvas.dispatchEvent(new Event("webglcontextrestored"))
  assert.deepEqual(changes, [true, false, "redraw"])
})
