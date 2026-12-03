// Pixel rectangles match the compact tag style without forcing DOM layout in a frame.
export function placeOfficeLabels(labels, width, height) {
  const placed = new Map()
  const occupied = []
  for (const label of labels.slice().sort((a, b) => b.priority - a.priority)) {
    const halfWidth = Math.min(74, label.halfWidth)
    const halfHeight = 10
    if (width < halfWidth * 2 + 12 || height < 56 ||
        label.x < 0 || label.x > width || label.y < 0 || label.y > height) continue
    const x = Math.round(Math.max(halfWidth + 5, Math.min(width - halfWidth - 5, label.x)))
    const candidates = label.agent ? [0, -23, 23, -46, 46] : [0]
    for (const offset of candidates) {
      const y = Math.round(label.y + offset)
      if (y < halfHeight + 4 || y > height - halfHeight - 30) continue
      const box = { x, y, halfWidth, halfHeight }
      if (occupied.some(other => Math.abs(x - other.x) < halfWidth + other.halfWidth + 4 &&
        Math.abs(y - other.y) < halfHeight + other.halfHeight + 3)) continue
      placed.set(label.id, box)
      occupied.push(box)
      break
    }
  }
  return placed
}
