import { MEETING_SEATS, SOFA_SEATS } from "./officeFurnitureLayout.js"
import { CHAIR_FRONT, stepPedestrian } from "./officeMotion.js"

export const workStatuses = new Set(["queued", "waiting_dependency", "running", "waiting_approval"])

function seatedGuest(id, seat, approach) {
  const dock = [seat.x + Math.sin(seat.yaw) * CHAIR_FRONT, seat.z + Math.cos(seat.yaw) * CHAIR_FRONT]
  return { id, seat, yaw: seat.yaw, points: [...approach(dock), dock] }
}

// Each seat has its own approach. Visitors reverse the same path after standing.
export const outings = [
  {
    kind: "meeting", duration: 6,
    guests: [
      seatedGuest("research", MEETING_SEATS[0], ([, z]) => [[-4.53, 1.77], [-4.53, z]]),
      seatedGuest("rag", MEETING_SEATS[1], ([x]) => [[1.22, 1.77], [1.22, 3.25], [-4.85, 3.25], [-4.85, 3.96], [x, 3.96]]),
    ],
  },
  { kind: "coffee", duration: 5, guests: [{ id: "matching", points: [[4.02, -2.23], [4.02, -3.9], [7.25, -3.9]], yaw: Math.PI }] },
  {
    kind: "lounge", duration: 5,
    guests: [
      seatedGuest("gmail", SOFA_SEATS[0], ([x]) => [[4.02, 1.77], [4.02, 1.99], [x, 1.99]]),
      seatedGuest("matching", SOFA_SEATS[2], ([x]) => [[4.02, -2.23], [4.02, -3.55], [9.18, -3.55], [9.18, 1.99], [x, 1.99]]),
    ],
  },
]

export function createSocialSchedule(random = Math.random) {
  return { wait: 4 + random() * 8, last: null, remaining: [...outings], session: null }
}

export function advanceSocialSchedule(schedule, people, statuses, dt, random = Math.random) {
  const available = (outing) => outing.guests.every(({ id }) => people.has(id) && !workStatuses.has(statuses.get(id)))
  if (!schedule.session) {
    schedule.wait -= dt
    if (schedule.wait > 0) return
    if (!schedule.remaining.length) schedule.remaining = [...outings]
    const remaining = schedule.remaining.filter(available)
    const eligible = remaining.length ? remaining : outings.filter(available)
    if (!eligible.length) {
      schedule.wait = 2 + 3 * random()
      return
    }
    const alternatives = eligible.filter(outing => outing !== schedule.last)
    const pool = alternatives.length ? alternatives : eligible
    const outing = pool[Math.floor(random() * pool.length)]
    schedule.remaining = schedule.remaining.filter(candidate => candidate !== outing)
    schedule.last = outing
    schedule.session = { outing, phase: "gathering", elapsed: 0, transit: 0, duration: outing.duration + random() * 3 }
    for (const { id } of outing.guests) people.get(id).reserved = true
  }

  const { session } = schedule
  const { guests, kind } = session.outing
  const guestsSeated = guests.every(({ id }) => !people.has(id) || people.get(id).state === "seated")
  session.transit += dt
  if (session.phase !== "returning" &&
    (!available(session.outing) || session.elapsed >= session.duration || (!session.elapsed && session.transit > 35))) {
    session.phase = "returning"
    for (const { id } of guests) {
      const person = people.get(id)
      if (person) person.visit = null
    }
  }
  if (session.phase === "returning") {
    if (guestsSeated) {
      for (const { id } of guests) {
        const person = people.get(id)
        if (person) person.reserved = false
      }
      schedule.session = null
      schedule.wait = 4 + 9 * random()
    }
    return
  }
  if (session.phase === "gathering" && guestsSeated) {
    for (const guest of guests) people.get(guest.id).visit = { ...guest }
    session.phase = "visiting"
  }
  if (session.phase !== "visiting" || !guests.every(({ id, yaw, seat }) => {
    const person = people.get(id)
    return person.state === (seat ? "visitSeated" : "paused") && Math.abs(person.yaw - yaw) < 0.01
  })) return
  for (const [index, guest] of guests.entries()) {
    const speaking = Math.floor(session.elapsed / 2.4) % guests.length === index
    const gesture = kind === "meeting" ? (speaking ? "meetingTalk" : "meetingListen")
      : kind === "lounge" ? (speaking ? "sofaTalk" : "sofaRelax") : "sip"
    people.get(guest.id).visit.gesture = gesture
  }
  session.elapsed += dt
}

export function advanceOffice(schedule, people, statuses, delta, random = Math.random) {
  const dt = Math.min(delta, 0.25)
  advanceSocialSchedule(schedule, people, statuses, dt, random)
  for (const [id, person] of people) {
    const resting = person.state === "seated" || person.state === "paused"
    stepPedestrian(person, resting ? dt : Math.min(dt, 0.06), workStatuses.has(statuses.get(id)), random, people)
  }
}
