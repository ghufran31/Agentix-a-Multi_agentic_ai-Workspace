import test from "node:test"
import assert from "node:assert/strict"
import { isComposerSendKey, submitComposerDraft } from "./composerSubmission.js"

test("Enter submits; Shift+Enter and IME confirmation do not", () => {
  const enter = { key: "Enter", nativeEvent: { isComposing: false } }
  assert.equal(isComposerSendKey(enter), true)
  assert.equal(isComposerSendKey({ ...enter, shiftKey: true }), false)
  assert.equal(isComposerSendKey({ ...enter, nativeEvent: { isComposing: true } }), false)
  assert.equal(isComposerSendKey({ ...enter, key: "Tab" }), false)
})

test("one pending submission blocks duplicates and only accepts an acknowledged message", async () => {
  const lock = { current: false }
  const sent = []
  const accepted = []
  let finish
  const pending = new Promise(resolve => { finish = resolve })
  const input = {
    draft: "  First line\nSecond line  ", enabled: true,
    onSend: (value) => { sent.push(value); return pending },
    onAccepted: (value) => accepted.push(value),
  }
  const first = submitComposerDraft(lock, input)
  await submitComposerDraft(lock, input)
  assert.deepEqual(sent, ["First line\nSecond line"])
  assert.deepEqual(accepted, [])
  finish(true)
  await first
  assert.deepEqual(accepted, sent)
  assert.equal(lock.current, false)
})

test("disabled, blank and failed submissions preserve the draft", async () => {
  const lock = { current: false }
  const input = {
    draft: "keep this", enabled: true,
    onSend: () => false,
    onAccepted: () => assert.fail("Draft must survive"),
  }
  await submitComposerDraft(lock, { ...input, enabled: false, onSend: () => assert.fail("Disabled") })
  await submitComposerDraft(lock, { ...input, draft: "\n ", onSend: () => assert.fail("Blank") })
  await submitComposerDraft(lock, input)
  assert.equal(lock.current, false)
})
