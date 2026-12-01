export function mergeMessages(pages, pending) {
  const saved = (pages ?? []).flatMap(({ items }) => items).reverse()
  const ids = new Set(saved.map(({ client_id }) => client_id))
  return [...saved, ...pending.filter(({ client_id }) => !ids.has(client_id))]
    .map(({ client_id, role, content }) => ({ id: client_id, role, content }))
}
