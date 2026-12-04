export const CHAIR_HEIGHT = 0.59
export const SOFA_HEIGHT = 0.635
export const CUPBOARDS = [
  { x: -7.65, z: -6.23, turn: Math.PI },
  { x: 3.22, z: -6.23, turn: Math.PI },
]

export const MEETING_CENTER = { x: -7.25, z: 3.25 }
const meetingRadius = 1.6
export const MEETING_SEATS = [0, Math.PI / 2, Math.PI, Math.PI * 1.5].map(angle => ({
  x: MEETING_CENTER.x + Math.sin(angle) * meetingRadius,
  z: MEETING_CENTER.z - Math.cos(angle) * meetingRadius,
  yaw: -angle,
  kind: "meeting",
}))

export const LOUNGE_CENTER = { x: 7.5, z: 2.35 }
export const SOFA_SEATS = [-0.79, 0, 0.79].map(offset => ({
  x: LOUNGE_CENTER.x + offset, z: LOUNGE_CENTER.z - 0.83, yaw: 0, kind: "sofa",
}))
