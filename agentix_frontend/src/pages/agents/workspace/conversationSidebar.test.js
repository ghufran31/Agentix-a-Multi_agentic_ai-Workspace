import test from "node:test"
import assert from "node:assert/strict"
import { groupConversations, withConversationTitle } from "./conversationSidebar.js"

test("history groups use local calendar days and preserve order", () => {
  const now = new Date(2026, 11, 5, 15)
  const rows = [5, 4, 3, 0, -2, -3].map(day => ({ id: day, createdAt: new Date(2026, 11, day, 23, 59).toISOString() }))
  assert.deepEqual(groupConversations(rows, now).map(group => [group.label, group.rows.map(row => row.id)]), [
    ["Today", [5]], ["Yesterday", [4]], ["Previous 7 days", [3, 0, -2]], ["Older", [-3]],
  ])
})

test("a renamed title updates cached pages without replacing another conversation", () => {
  const history = { pages: [{ items: [{ id: "a", title: "New chat" }] }, { items: [{ id: "b", title: "Notes" }] }], pageParams: [] }
  const updated = withConversationTitle(history, "a", "Compare projects")
  assert.equal(updated.pages[0].items[0].title, "Compare projects")
  assert.equal(updated.pages[1].items[0].title, "Notes")
  assert.equal(history.pages[0].items[0].title, "New chat")
  assert.equal(withConversationTitle(undefined, "a", "Title"), undefined)
})
