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
    rest: 3 + ordinal * 0.72 + random() * 7,
    deskUntil: 1.5 + random() * 3, deskActivity: "casual", returningForWork: false,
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

function walk(person, target, dt, neighbors) {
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
  const next = amount === remaining ? stop : distance + direction * amount
  const progress = (next - route.stops[leg]) / (route.stops[leg + 1] - route.stops[leg])
  const nextX = x + (endX - x) * progress
  const nextZ = z + (endZ - z) * progress
  if (neighbors) {
    for (const other of neighbors.values()) {
      if (other !== person && (nextX - other.x) ** 2 + (nextZ - other.z) ** 2 < 0.8 ** 2) {
        person.pace = 0
        return
      }
    }
  }
  person.pace = amount / dt
  person.distance = next
  person.x = nextX
  person.z = nextZ
  if (person.distance === stop) person.pace = 0
}

export function stepPedestrian(person, dt, shouldDock, random = Math.random, neighbors) {
  if (dt <= 0) return person
  if (shouldDock && person.state !== "seated") person.returningForWork = true
  const dock = shouldDock || person.returningForWork
  person.age += dt
  switch (person.state) {
    case "seated":
      if (!dock && (person.visit || (!person.reserved && person.age >= person.rest))) {
        person.route = person.visit ? makeRoute([person.home.points[0], ...person.visit.points]) : person.home
        const [, corner, end] = person.route.stops
        person.destination = person.visit ? person.route.stops.at(-1) : corner + (end - corner) * (0.56 + 0.44 * random())
        state(person, "standingUp")
      } else if (dock) person.age = 0
      break
    case "standingUp":
      if (person.age >= STAND_TIME) state(person, dock ? "aligning" : "outbound")
      break
    case "outbound":
    case "paused":
      if (dock || (!person.visit && person.reserved) || (person.state === "paused" && !person.visit && person.age >= person.rest)) {
        state(person, "returning")
      } else if (person.state === "outbound") {
        walk(person, person.destination, dt, neighbors)
        if (person.distance === person.destination) {
          person.rest = 1.4 + random() * 2.7
          person.seat = person.visit?.seat
          state(person, person.seat ? "visitAlign" : "paused")
        }
      } else if (person.visit) face(person, person.visit.yaw, dt)
      break
    case "visitAlign":
      if (dock || !person.visit) {
        person.seat = undefined
        state(person, "returning")
      } else if (face(person, person.seat.yaw, dt)) state(person, "visitSit")
      break
    case "visitSit":
      if (person.age >= SIT_TIME) state(person, dock || !person.visit ? "visitStand" : "visitSeated")
      break
    case "visitSeated":
      if (dock || !person.visit) state(person, "visitStand")
      break
    case "visitStand":
      if (person.age >= STAND_TIME) {
        person.seat = undefined
        state(person, "returning")
      }
      break
    case "returning":
      if (person.distance > 0) walk(person, 0, dt, neighbors)
      if (person.distance === 0) state(person, "aligning")
      break
    case "aligning":
      if (face(person, 0, dt)) state(person, "sittingDown")
      break
    case "sittingDown":
      if (person.age >= SIT_TIME) {
        state(person, "seated")
        person.returningForWork = false
        person.rest = 9 + person.ordinal * 0.75 + random() * 15
        person.deskUntil = 2 + random() * 4
        person.deskActivity = random() < 0.6 ? "casual" : "seated"
      }
      break
  }
  return person
}

export function characterClip(person, status, supervisorPhase) {
  if (person.state === "standingUp" || person.state === "sittingDown") return person.state
  if (person.state === "paused" && person.visit?.gesture) return person.visit.gesture
  const sofa = person.seat?.kind === "sofa"
  if (person.state === "visitSit") return sofa ? "sofaSit" : "sittingDown"
  if (person.state === "visitStand") return sofa ? "sofaRise" : "standingUp"
  if (person.state === "visitSeated") return person.visit?.gesture ?? (sofa ? "sofaRelax" : "meetingListen")
  if (person.state !== "seated") return person.pace > 0 ? "walk" : "stand"
  if (status === "running") return supervisorPhase ?? "typing"
  if (status === "waiting_approval" || status === "queued" || status === "waiting_dependency") return "reading"
  return (status === "idle" || person.age > 2) && person.age < person.deskUntil ? person.deskActivity : "seated"
}
