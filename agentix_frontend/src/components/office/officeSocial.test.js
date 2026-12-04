import assert from "node:assert/strict"
import test from "node:test"
import { OFFICE_SPOTS, officeAgentStatus, supervisorPose } from "./officeState.js"
import { characterClip, makePedestrian, WALK_SPEED } from "./officeMotion.js"
import { advanceOffice, createSocialSchedule, outings } from "./officeSocial.js"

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

test("two agents face each other and take turns before coffee and lounge visits", () => {
  const { people, tick } = simulation()
  const turns = new Set()
  const visited = new Set()
  const gestures = new Set()
  let independentWalk = false
  for (let frame = 0; frame < 9000; frame++) {
    tick()
    if (people.get("research").visit && people.get("project").pace > 0) independentWalk = true
    if (people.get("research").state === "paused" && people.get("rag").state === "paused") {
      const [a, b] = [people.get("research"), people.get("rag")]
      if (Math.abs(a.yaw) < 0.001 && Math.abs(b.yaw - Math.PI) < 0.001) {
        turns.add([characterClip(a, "idle"), characterClip(b, "idle")].join("/"))
      }
    }
    for (const { guests } of outings) for (const guest of guests) {
      const person = people.get(guest.id)
      if (person.state === "paused" && [person.x, person.z].every((value, i) => Math.abs(value - guest.points.at(-1)[i]) < 1e-9)) {
        visited.add(guest.id)
        gestures.add(characterClip(person, "idle"))
      }
    }
  }
  assert.ok(turns.has("talk/listen"))
  assert.ok(turns.has("listen/talk"))
  assert.deepEqual([...visited].sort(), ["gmail", "matching", "rag", "research"])
  assert.ok(gestures.has("sip"))
  assert.ok(gestures.has("relax"))
  assert.ok(independentWalk)
})

test("new work ends a meeting and both agents keep their own chairs", () => {
  const { people, tick, statuses, schedule } = simulation()
  const research = people.get("research")
  for (let frame = 0; frame < 2700 && characterClip(research, "idle") !== "talk"; frame++) tick()
  assert.equal(characterClip(research, "idle"), "talk")
  statuses.set("research", "running")
  tick()
  assert.equal(research.state, "returning")
  assert.equal(people.get("rag").state, "returning")
  for (let frame = 0; frame < 1200 && schedule.session; frame++) tick()
  assert.equal(schedule.session, null)
  assert.equal(characterClip(research, "running"), "typing")
  for (const id of ["research", "rag"]) {
    const person = people.get(id)
    assert.deepEqual([person.x, person.z], person.home.points[0])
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
