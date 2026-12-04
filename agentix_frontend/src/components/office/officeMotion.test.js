import test from "node:test"
import assert from "node:assert/strict"
import { OFFICE_SPOTS } from "./officeState.js"
import { chairRoute, characterClip, makePedestrian, stepPedestrian, WALK_SPEED } from "./officeMotion.js"

test("all seven pedestrians walk concurrently in separate routes and return to their assigned chairs", () => {
  const people = OFFICE_SPOTS.map((spot, index) => makePedestrian(spot, index, () => 0.5))
  const clips = people.map(() => new Set())
  const dt = 1 / 60
  let concurrent = 0
  for (let frame = 0; frame < 1700; frame++) {
    for (const [index, person] of people.entries()) {
      const previous = [person.x, person.z]
      stepPedestrian(person, dt, frame >= 720 + index * 30, () => 0.5)
      clips[index].add(characterClip(person, "idle"))
      assert.ok(Math.hypot(person.x - previous[0], person.z - previous[1]) <= WALK_SPEED * dt + 1e-9)
      for (const other of people.slice(0, index)) {
        assert.ok(Math.hypot(person.x - other.x, person.z - other.z) >= 0.85)
      }
    }
    concurrent = Math.max(concurrent, people.filter(person => person.pace > 0).length)
  }
  assert.ok(concurrent >= 2)
  for (const [i, person] of people.entries()) {
    for (const clip of ["standingUp", "walk", "sittingDown", "seated"]) assert.ok(clips[i].has(clip), `${i}: ${clip}`)
    assert.equal(person.state, "seated")
    assert.equal(person.yaw, 0)
    assert.deepEqual([person.x, person.z], chairRoute(OFFICE_SPOTS[i], i).points[0])
    assert.equal(characterClip(person, "running"), "typing")
    assert.equal(characterClip(person, "waiting_approval"), "reading")
    assert.equal(characterClip(person, "completed"), "seated")
  }
})

test("task assignment during the outbound leg follows the same path home without a position jump", () => {
  const person = makePedestrian(OFFICE_SPOTS[3], 3, () => 0.5)
  const dt = 1 / 60
  while (person.distance < 1.5) stepPedestrian(person, dt, false, () => 0.5)
  const before = person.distance
  stepPedestrian(person, dt, true)
  assert.equal(person.distance, before)
  assert.equal(person.state, "returning")
  for (let frame = 0; frame < 450; frame++) stepPedestrian(person, dt, true)
  assert.equal(person.state, "seated")
})

test("a pedestrian yields to a blocked aisle and resumes when clear", () => {
  const person = makePedestrian(OFFICE_SPOTS[1], 1, () => 0)
  const dt = 1 / 60
  while (person.distance < 0.1) stepPedestrian(person, dt, false, () => 0)
  const blocker = { x: person.x + 0.8, z: person.z }
  const people = new Map([["walker", person], ["blocker", blocker]])
  const before = person.distance
  stepPedestrian(person, dt, false, () => 0, people)
  assert.equal(person.distance, before)
  people.delete("blocker")
  stepPedestrian(person, dt, false, () => 0, people)
  assert.ok(person.distance > before)
})

test("walk routes are clear of foreign workstations and cabin walls", () => {
  const stations = [...OFFICE_SPOTS, ...[-2.9, -0.98, 0.98, 2.9].map(x => ({ x, z: 4.35 }))]
  for (const [ordinal, spot] of OFFICE_SPOTS.entries()) {
    const route = chairRoute(spot, ordinal)
    for (const [i, [x, z]] of route.points.slice(0, -1).entries()) {
      const [endX, endZ] = route.points[i + 1]
      for (let t = 0; t <= 100; t++) {
        const px = x + (endX - x) * t / 100
        const pz = z + (endZ - z) * t / 100
        assert.ok(ordinal === 0 ? px < -5.1 && pz < -1.6 : px > -4.4)
        for (const station of stations) {
          assert.ok(Math.abs(px - station.x) > 1.095 || pz < station.z + 0.33 || pz > station.z + 1.50)
          if (station !== spot) assert.ok(Math.hypot(px - station.x, pz - station.z) > 0.61)
        }
      }
    }
  }
})
