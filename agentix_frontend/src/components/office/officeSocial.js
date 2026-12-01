export const workStatuses = new Set(["queued", "waiting_dependency", "running", "waiting_approval"])

// Standing points on the clear edges of the meeting table, counter and lounge.
// The two meeting approaches use separate aisles and never share a path.
export const outings = [
  {
    duration: 6,
    guests: [
      { id: "research", points: [[-4.53, 1.77], [-4.53, 2.03], [-5.16, 2.03]], yaw: 0 },
      { id: "rag", points: [[1.22, 1.77], [1.22, 3.25], [-5.16, 3.25]], yaw: Math.PI },
    ],
  },
  { duration: 3, guests: [{ id: "matching", points: [[4.02, -2.23], [4.02, -3.9], [7.25, -3.9]], yaw: Math.PI }] },
  { duration: 4, guests: [{ id: "gmail", points: [[4.02, 1.77], [4.02, 0.68], [5.7, 0.68]], yaw: 0.85 }] },
]

export function createSocialSchedule() {
  return { wait: 7, index: -1, session: null, hold: false }
}

export function advanceSocialSchedule(schedule, people, statuses, dt, random = Math.random) {
  if (!schedule.session) {
    schedule.wait -= dt
    if (schedule.wait > 0) return
    schedule.index = (schedule.index + 1) % outings.length
    schedule.session = { outing: outings[schedule.index], phase: "gathering", elapsed: 0 }
    schedule.hold = true
  }
  const { session } = schedule
  const { guests, duration } = session.outing
  const everyoneSeated = [...people.values()].every(person => person.state === "seated")
  const available = guests.every(({ id }) => people.has(id) && !workStatuses.has(statuses.get(id)))
  if (!available || session.elapsed >= duration) {
    session.phase = "returning"
    for (const { id } of guests) {
      const person = people.get(id)
      if (person) person.visit = null
    }
  }
  if (session.phase === "returning") {
    if (everyoneSeated) {
      schedule.session = null
      schedule.wait = 8 + 7 * random()
      schedule.hold = false
    }
    return
  }
  if (session.phase === "gathering" && everyoneSeated) {
    for (const guest of guests) people.get(guest.id).visit = { ...guest }
    session.phase = "visiting"
    return
  }
  if (session.phase !== "visiting" || !guests.every(({ id, yaw }) => {
    const person = people.get(id)
    return person.state === "paused" && person.yaw === yaw
  })) return
  if (guests.length > 1) {
    for (const [index, guest] of guests.entries()) {
      people.get(guest.id).visit.gesture = Math.floor(session.elapsed / 2) % guests.length === index ? "talk" : "listen"
    }
  }
  session.elapsed += dt
}
