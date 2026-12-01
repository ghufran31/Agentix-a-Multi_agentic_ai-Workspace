import assert from "node:assert/strict"
import test from "node:test"
import { mergeMessages } from "../src/pages/agents/workspace/conversationHistory.js"

test("history displays oldest first across cursor pages and deduplicates local replies", () => {
  const message = (client_id) => ({ client_id, role: "assistant", content: client_id })
  const pages = [{ items: [message("c"), message("b")] }, { items: [message("a")] }]
  const results = mergeMessages(pages, [message("b"), message("d")])
  assert.deepEqual(results.map(({ id }) => id), ["a", "b", "c", "d"])
  assert.deepEqual(results[3], { id: "d", role: "assistant", content: "d" })
})
