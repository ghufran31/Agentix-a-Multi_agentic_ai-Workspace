export function observeOfficeContext(canvas, onLostChange, invalidate) {
  function lost(event) {
    event.preventDefault()
    onLostChange(true)
  }

  function restored() {
    onLostChange(false)
    invalidate()
  }

  canvas.addEventListener("webglcontextlost", lost)
  canvas.addEventListener("webglcontextrestored", restored)
  return () => {
    canvas.removeEventListener("webglcontextlost", lost)
    canvas.removeEventListener("webglcontextrestored", restored)
  }
}
