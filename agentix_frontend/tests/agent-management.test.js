import assert from "node:assert/strict"
import test from "node:test"
import { buildAgentPayload, filterAgents } from "../src/pages/agents/agentManagement.js"

const agents = [
  {
    id: 1,
    company: 10,
    name: "Research Assistant",
    agent_type: "analyst",
    description: "Summarizes reports",
    capabilities: "document review",
    status: "active",
  },
  {
    id: 2,
    company: 10,
    name: "Planner",
    agent_type: "project",
    description: "Plans delivery",
    capabilities: null,
    status: "paused",
  },
  {
    id: 3,
    company: 11,
    name: "Research Assistant",
    agent_type: "analyst",
    description: "Other company",
    capabilities: null,
    status: "active",
  },
]

test("agent search and status filters stay scoped to the selected company", () => {
  assert.deepEqual(
    filterAgents(agents, { companyId: 10, search: "DOCUMENT REVIEW", status: "active" }).map(({ id }) => id),
    [1],
  )
  assert.deepEqual(
    filterAgents(agents, { companyId: 10, status: "all" }).map(({ id }) => id),
    [1, 2],
  )
})

test("agent payloads trim text and encode optional fields as null", () => {
  assert.deepEqual(buildAgentPayload({
    name: "  Research Assistant ",
    agent_type: " analyst ",
    description: " ",
    capabilities: "",
    status: " active ",
  }, "10"), {
    company: 10,
    name: "Research Assistant",
    agent_type: "analyst",
    description: null,
    capabilities: null,
    status: "active",
  })
})

test("agent form payload validation enforces required and schema-sized fields", () => {
  assert.throws(() => buildAgentPayload({ name: "  ", status: "active" }, 10), /Agent name is required/)
  assert.throws(() => buildAgentPayload({ name: "Valid", status: "" }, 10), /Status is required/)
  assert.throws(() => buildAgentPayload({ name: "a".repeat(151), status: "active" }, 10), /150 characters/)
  assert.throws(() => buildAgentPayload({ name: "Valid", agent_type: "t".repeat(101), status: "active" }, 10), /100 characters/)
  assert.throws(() => buildAgentPayload({ name: "Valid", status: "s".repeat(51) }, 10), /50 characters/)
  assert.throws(() => buildAgentPayload({ name: "Valid", status: "active" }, null), /Select a company/)
})
