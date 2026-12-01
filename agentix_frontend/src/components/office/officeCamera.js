import { Vector3 } from "three"

export const OFFICE_CAMERA_POSITION = [23, 22, 24]
export const OFFICE_TARGET = [0, 1.18, 0]

// Includes the floor slab, glazing, furniture and the tops of name tags.
export const OFFICE_BOUNDS = [-10.55, 10.55].flatMap(x =>
  [-0.66, 3.15].flatMap(y => [-7, 7].map(z => new Vector3(x, y, z))),
)

export function fitOfficeCamera(control) {
  const camera = control.object
  const corner = new Vector3()
  camera.updateMatrixWorld()
  let halfWidth = 0
  let halfHeight = 0
  for (const point of OFFICE_BOUNDS) {
    corner.copy(point).applyMatrix4(camera.matrixWorldInverse)
    halfWidth = Math.max(halfWidth, Math.abs(corner.x))
    halfHeight = Math.max(halfHeight, Math.abs(corner.y))
  }
  const zoom = 0.92 * Math.min(
    (camera.right - camera.left) / (2 * halfWidth),
    (camera.top - camera.bottom) / (2 * halfHeight),
  )
  if (!Number.isFinite(zoom) || zoom <= 0) return
  control.minZoom = zoom * 0.65
  control.maxZoom = zoom * 2.9
  camera.zoom = zoom
  camera.updateProjectionMatrix()
  control.dispatchEvent({ type: "change" })
}

export function resetOfficeCamera(control) {
  control.target.set(...OFFICE_TARGET)
  control.object.position.set(...OFFICE_CAMERA_POSITION)
  control.update()
  fitOfficeCamera(control)
}
