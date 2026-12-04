import assert from "node:assert/strict"
import test from "node:test"
import { OFFICE_SPOTS, officeAgentStatus, supervisorPose } from "./officeState.js"
import { characterClip, makePedestrian, WALK_SPEED } from "./officeMotion.js"
import { advanceOffice, createSocialSchedule, outings } from "./officeSocial.js"
import { CUPBOARDS, MEETING_CENTER, MEETING_SEATS, SOFA_SEATS } from "./officeFurnitureLayout.js"

const ids = ["supervisor", "database", "project", "matching", "research", "rag", "gmail"]
const dt = 1 / 60

function simulation(random = () => 0) {
  const people = new Map(ids.map((id, index) => [id, makePedestrian(OFFICE_SPOTS[index], index, () => 0.5)]))
  const schedule = createSocialSchedule(random)
  const statuses = new Map(ids.map(id => [id, "idle"]))
  statuses.set("database", "running")
  return { people, schedule, statuses, tick() {
    const previous = new Map([...people].map(([id, { x, z }]) => [id, [x, z]]))
    advanceOffice(schedule, people, statuses, dt, random)
    for (const [id, person] of people) {
      const [x, z] = previous.get(id)
      assert.ok(Math.hypot(person.x - x, person.z - z) <= WALK_SPEED * dt + 1e-9)
    }
    for (const [id, person] of people) for (const [otherId, other] of people) {
      if (id !== otherId) assert.ok(Math.hypot(person.x - other.x, person.z - other.z) >= 0.8, `${id} approaches ${otherId}`)
    }
    assert.equal(people.get("database").state, "seated")
  } }
}

test("meeting and lounge guests dock at different seats and take turns seated", () => {
  const { people, tick } = simulation()
  const turns = new Set()
  const visited = new Set()
  const gestures = new Set()
  let independentWalk = false
  for (let frame = 0; frame < 12000; frame++) {
    tick()
    if (people.get("research").visit && people.get("project").pace > 0) independentWalk = true
    const guests = [people.get("research"), people.get("rag")]
    if (guests.every(person => person.state === "visitSeated")) {
      turns.add(guests.map(person => characterClip(person, "idle")).join("/"))
    }
    for (const { kind, guests } of outings) for (const guest of guests) {
      const person = people.get(guest.id)
      if (person.state === (guest.seat ? "visitSeated" : "paused") &&
        Math.hypot(person.x - guest.points.at(-1)[0], person.z - guest.points.at(-1)[1]) < 1e-9) {
        if (guest.seat) assert.equal(person.yaw, guest.seat.yaw)
        visited.add(`${kind}:${guest.id}`)
        gestures.add(characterClip(person, "idle"))
      }
    }
  }
  assert.ok(turns.has("meetingTalk/meetingListen"))
  assert.ok(turns.has("meetingListen/meetingTalk"))
  assert.deepEqual([...visited].sort(), ["coffee:matching", "lounge:gmail", "lounge:matching", "meeting:rag", "meeting:research"])
  assert.ok(gestures.has("sip"))
  assert.ok(gestures.has("sofaTalk"))
  assert.ok(gestures.has("sofaRelax"))
  assert.ok(independentWalk)
})

test("work interrupts either seated visit with a rise, collision-safe return and typing", () => {
  for (const [kind, primary, secondary, rise] of [
    ["meeting", "research", "rag", "standingUp"], ["lounge", "gmail", "matching", "sofaRise"],
  ]) {
    const { people, tick, statuses, schedule } = simulation()
    schedule.remaining = outings.filter(outing => outing.kind === kind)
    const guest = people.get(primary)
    const seated = () => [primary, secondary].every(id => people.get(id).state === "visitSeated")
    for (let frame = 0; frame < 2900 && !seated(); frame++) tick()
    assert.ok(seated(), kind)
    const dock = [guest.x, guest.z]
    statuses.set(primary, "running")
    tick()
    assert.equal(characterClip(guest, "running"), rise)
    assert.equal(people.get(secondary).state, "visitStand")
    assert.deepEqual([guest.x, guest.z], dock)
    for (let frame = 0; frame < 2400 && schedule.session; frame++) tick()
    assert.equal(schedule.session, null)
    assert.equal(characterClip(guest, "running"), "typing")
    for (const id of [primary, secondary]) {
      const person = people.get(id)
      assert.deepEqual([person.x, person.z], person.home.points[0])
    }
  }
})

test("furniture keeps the cupboard backs inside the windows and seats face inward", () => {
  for (const { x, z, turn } of CUPBOARDS) {
    assert.equal(Math.cos(turn), -1)
    assert.ok(z - 0.205 > -6.52 && Math.abs(x) + 0.775 < 9.85)
  }
  for (const { x, z, yaw } of MEETING_SEATS) {
    const [dx, dz] = [MEETING_CENTER.x - x, MEETING_CENTER.z - z]
    assert.ok(dx * Math.sin(yaw) + dz * Math.cos(yaw) > 1.5)
  }
  assert.ok(SOFA_SEATS.every(seat => seat.yaw === 0))
  for (const { guests } of outings) {
    const seats = guests.flatMap(({ seat }) => seat ? [seat] : [])
    assert.equal(new Set(seats).size, seats.length)
  }
})

test("randomized visits stay separated across schedules and unavailable agents are skipped", () => {
  for (let seed = 1; seed <= 8; seed++) {
    let value = seed
    const random = () => ((value = (Math.imul(value, 1664525) + 1013904223) >>> 0) / 2 ** 32)
    const { tick, schedule, people, statuses } = simulation(random)
    statuses.set("research", "waiting_approval")
    const kinds = new Set()
    for (let frame = 0; frame < 5600; frame++) {
      tick()
      if (schedule.session) kinds.add(schedule.session.outing.kind)
      assert.equal(people.get("research").state, "seated")
      if (frame === 3000) statuses.set("research", "queued")
    }
    assert.deepEqual([...kinds].sort(), ["coffee", "lounge"])
  }
})

test("Supervisor plans, coordinates and waits according to the existing run state", () => {
  const person = makePedestrian(OFFICE_SPOTS[0], 0)
  for (const [run, expected] of [
    [{ status: "running", tasks: [] }, "planning"],
    [{ status: "running", tasks: [{ agentId: "project" }] }, "coordinating"],
    [{ status: "waiting" }, "reading"],
    [{ status: "failed" }, "seated"],
    [{ status: "completed" }, "seated"],
  ]) assert.equal(characterClip(person, officeAgentStatus(run, "supervisor"), supervisorPose(run)), expected)
})
