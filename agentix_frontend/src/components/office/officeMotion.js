export const WALK_SPEED = 0.92
export const STEP_CYCLE = 0.96
export const STAND_TIME = 0.85
export const SIT_TIME = 0.95
export const CHAIR_FRONT = 0.32

// Parallel, exclusive routes use the clear side aisle beside each workstation.
// The Supervisor stays inside the cabin. Nothing crosses a glass partition.
export function chairRoute(spot, ordinal) {
  return makeRoute([
    [spot.x, spot.z + CHAIR_FRONT],
    [spot.x + 1.22, spot.z + CHAIR_FRONT],
    [spot.x + 1.22, spot.z - (ordinal === 0 ? 1.75 : 1.58)],
  ])
}

function makeRoute(points) {
  const stops = [0]
  for (const [i, [x, z]] of points.slice(1).entries()) {
    stops.push(stops[i] + Math.hypot(x - points[i][0], z - points[i][1]))
  }
  return { points, stops }
}

const wrap = (angle) => Math.atan2(Math.sin(angle), Math.cos(angle))

export function makePedestrian(spot, ordinal, random = Math.random) {
  const route = chairRoute(spot, ordinal)
  return {
    route, home: route, x: route.points[0][0], z: route.points[0][1], yaw: 0,
    state: "seated", age: 0, distance: 0, pace: 0, destination: 0, ordinal,
    rest: 2.8 + ordinal * 0.72 + random() * 3.4,
  }
}

function state(person, value) {
  person.state = value
  person.age = 0
  person.pace = 0
}

function face(person, yaw, dt) {
  const offset = wrap(yaw - person.yaw)
  const turn = 4.9 * dt
  if (Math.abs(offset) <= turn) {
    person.yaw = yaw
    return true
  }
  person.yaw = wrap(person.yaw + Math.sign(offset) * turn)
  return false
}

function walk(person, target, dt) {
  const { distance, route } = person
  const forward = target > distance
  const leg = route.stops.findIndex((stop, index) => index && (forward ? distance < stop : distance <= stop)) - 1
  const [x, z] = route.points[leg]
  const [endX, endZ] = route.points[leg + 1]
  const direction = forward ? 1 : -1
  if (!face(person, Math.atan2(direction * (endX - x), direction * (endZ - z)), dt)) {
    person.pace = 0
    return
  }
  const stop = forward ? Math.min(target, route.stops[leg + 1]) : Math.max(target, route.stops[leg])
  const remaining = Math.abs(stop - distance)
  const speed = Math.min(WALK_SPEED, Math.max(0.28, Math.sqrt(3.5 * remaining)), person.pace + 2.8 * dt)
  const amount = Math.min(remaining, dt * speed)
  person.pace = amount / dt
  person.distance = amount === remaining ? stop : distance + direction * amount
  const progress = (person.distance - route.stops[leg]) / (route.stops[leg + 1] - route.stops[leg])
  person.x = x + (endX - x) * progress
  person.z = z + (endZ - z) * progress
  if (person.distance === stop) person.pace = 0
}

export function stepPedestrian(person, dt, shouldDock, random = Math.random) {
  if (dt <= 0) return person
  person.age += dt
  switch (person.state) {
    case "seated":
      if (!shouldDock && (person.visit || person.age >= person.rest)) {
        person.route = person.visit ? makeRoute([person.home.points[0], ...person.visit.points]) : person.home
        const [, corner, end] = person.route.stops
        person.destination = person.visit ? person.route.stops.at(-1) : corner + (end - corner) * (0.56 + 0.44 * random())
        state(person, "standingUp")
      } else if (shouldDock) person.age = 0
      break
    case "standingUp":
      if (person.age >= STAND_TIME) state(person, shouldDock ? "aligning" : "outbound")
      break
    case "outbound":
    case "paused":
      if (shouldDock || (person.state === "paused" && !person.visit && person.age >= person.rest)) {
        state(person, "returning")
      } else if (person.state === "outbound") {
        walk(person, person.destination, dt)
        if (person.distance === person.destination) {
          person.rest = 1.4 + random() * 2.7
          state(person, "paused")
        }
      } else if (person.visit) face(person, person.visit.yaw, dt)
      break
    case "returning":
      if (person.distance > 0) walk(person, 0, dt)
      if (person.distance === 0) state(person, "aligning")
      break
    case "aligning":
      if (face(person, 0, dt)) state(person, "sittingDown")
      break
    case "sittingDown":
      if (person.age >= SIT_TIME) {
        state(person, "seated")
        person.rest = 9 + person.ordinal * 0.75 + random() * 15
      }
      break
  }
  return person
}

export function characterClip(person, status) {
  if (person.state === "standingUp" || person.state === "sittingDown") return person.state
  if (person.state === "paused" && person.visit?.gesture) return person.visit.gesture
  if (person.state !== "seated") return person.pace > 0 ? "walk" : "stand"
  if (status === "waiting_approval") return "reading"
  return status === "running" ? "typing" : "seated"
}
