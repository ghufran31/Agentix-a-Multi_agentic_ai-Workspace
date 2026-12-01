import assert from "node:assert/strict"
import test from "node:test"
import { OFFICE_SPOTS } from "./officeState.js"
import { characterClip, makePedestrian, stepPedestrian, WALK_SPEED } from "./officeMotion.js"
import { advanceSocialSchedule, createSocialSchedule, outings, workStatuses } from "./officeSocial.js"

const ids = ["supervisor", "database", "project", "matching", "research", "rag", "gmail"]
const dt = 1 / 60

function simulation() {
  const people = new Map(ids.map((id, index) => [id, makePedestrian(OFFICE_SPOTS[index], index, () => 0.5)]))
  const schedule = createSocialSchedule()
  const statuses = new Map(ids.map(id => [id, "idle"]))
  statuses.set("database", "running")
  return { people, schedule, statuses, tick() {
    advanceSocialSchedule(schedule, people, statuses, dt, () => 0)
    for (const [id, person] of people) {
      const { x, z } = person
      stepPedestrian(person, dt, workStatuses.has(statuses.get(id)) || (schedule.hold && !person.visit), () => 0.5)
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
  for (let frame = 0; frame < 7200; frame++) {
    tick()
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
      }
    }
  }
  assert.ok(turns.has("talk/listen"))
  assert.ok(turns.has("listen/talk"))
  assert.deepEqual([...visited].sort(), ["gmail", "matching", "rag", "research"])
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
  for (let frame = 0; frame < 1200 && schedule.hold; frame++) tick()
  assert.equal(schedule.hold, false)
  assert.equal(characterClip(research, "running"), "typing")
  for (const id of ["research", "rag"]) {
    const person = people.get(id)
    assert.deepEqual([person.x, person.z], person.home.points[0])
  }
})
