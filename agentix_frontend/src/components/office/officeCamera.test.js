import assert from "node:assert/strict"
import test from "node:test"
import { OrthographicCamera } from "three"
import { OFFICE_BOUNDS, resetOfficeCamera } from "./officeCamera.js"
import { Vector3 } from "three"

test("the complete office fits in narrow, wide, and fullscreen orthographic views", () => {
  for (const [width, height] of [[290, 330], [590, 190], [1440, 900]]) {
    const object = new OrthographicCamera(-width / 2, width / 2, height / 2, -height / 2, 0.1, 100)
    const target = new Vector3()
    const control = { object, target, update: () => object.lookAt(target), dispatchEvent() {} }
    resetOfficeCamera(control)
    for (const corner of OFFICE_BOUNDS) {
      const point = corner.clone().project(object)
      assert.ok(Math.abs(point.x) <= 0.921 && Math.abs(point.y) <= 0.921, `${width}×${height}`)
    }
  }
})
