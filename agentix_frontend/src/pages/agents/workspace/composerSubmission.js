export function isComposerSendKey({ key, shiftKey, nativeEvent }) {
  return key === "Enter" && !shiftKey && !nativeEvent.isComposing
}

export async function submitComposerDraft(lock, { draft, enabled, onSend, onAccepted }) {
  const content = draft.trim()
  if (!enabled || !content || lock.current) return
  lock.current = true
  try {
    if (await onSend(content)) onAccepted(content)
  } finally {
    lock.current = false
  }
}
