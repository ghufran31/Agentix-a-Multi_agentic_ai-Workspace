import assert from "node:assert/strict"
import test from "node:test"
import {
  filterProviders,
  providerStats,
} from "../src/pages/integrations/integrationPresentation.js"

const providers = [
  {
    id: "gmail",
    display_name: "Gmail",
    description: "Email integration",
    category: "communication",
    implemented: true,
    supported_capabilities: ["gmail.read", "gmail.send"],
    connection_status: { connected: true },
  },
  {
    id: "discord",
    display_name: "Discord",
    description: "Messaging integration",
    category: "communication",
    implemented: false,
    supported_capabilities: [],
    connection_status: { connected: false },
  },
  {
    id: "github",
    display_name: "GitHub",
    description: "Developer workflow",
    category: "development",
    implemented: false,
    supported_capabilities: [],
    connection_status: { connected: false },
  },
]

test("search matches provider name and capabilities", () => {
  assert.deepEqual(
    filterProviders(providers, { search: "gmail", tab: "all" }).map(({ id }) => id),
    ["gmail"],
  )
  assert.deepEqual(
    filterProviders(providers, { search: "gmail.send", tab: "all" }).map(({ id }) => id),
    ["gmail"],
  )
})

test("connected, available and category filters compose", () => {
  assert.deepEqual(
    filterProviders(providers, { tab: "connected" }).map(({ id }) => id),
    ["gmail"],
  )
  assert.deepEqual(
    filterProviders(providers, { tab: "available", category: "communication" }).map(({ id }) => id),
    [],
  )
  assert.deepEqual(
    filterProviders(providers, { tab: "all", category: "development" }).map(({ id }) => id),
    ["github"],
  )
})

test("provider statistics reflect real implementation and connection states", () => {
  assert.deepEqual(providerStats(providers), {
    connected: 1,
    available: 0,
    comingSoon: 2,
  })
})
