import { api } from "@/lib/axios"
export { mergeMessages } from "./conversationHistory.js"

export function conversationPath(companyId, conversationId) {
  const base = `/api/v1/workspace/companies/${companyId}/conversations/`
  return conversationId ? `${base}${conversationId}/` : base
}

export async function historyPage(path, { pageParam, signal }) {
  const { data } = await api.get(path, { params: { cursor: pageParam }, signal })
  return {
    items: data.results,
    next: data.next ? new URL(data.next).searchParams.get("cursor") : undefined,
  }
}
