const periods = ["Today", "Yesterday", "Previous 7 days", "Older"]

export function groupConversations(conversations, now = new Date()) {
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const yesterday = new Date(today)
  yesterday.setDate(today.getDate() - 1)
  const lastWeek = new Date(today)
  lastWeek.setDate(today.getDate() - 7)

  const groups = periods.map(label => ({ label, rows: [] }))
  for (const conversation of conversations) {
    const timestamp = Date.parse(conversation.createdAt)
    const index = timestamp >= today ? 0 : timestamp >= yesterday ? 1 : timestamp >= lastWeek ? 2 : 3
    groups[index].rows.push(conversation)
  }
  return groups.filter(group => group.rows.length > 0)
}

export function withConversationTitle(history, id, title) {
  if (!history) return history
  return { ...history, pages: history.pages.map(page => ({
    ...page, items: page.items.map(item => item.id === id ? { ...item, title } : item),
  })) }
}
