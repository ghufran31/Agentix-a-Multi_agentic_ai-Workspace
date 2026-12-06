import { Component, lazy, Suspense, useEffect, useRef, useState } from "react"
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query"
import { api, tokenStorage } from "@/lib/axios"
import { conversationPath, historyPage, mergeMessages } from "./conversationApi"
import { withConversationTitle } from "./conversationSidebar.js"
import { useActiveCompany } from "@/api/companies"
import { useAuthStore } from "@/stores/authStore"
import { AgentActivity } from "@/components/activity/AgentActivity"
import { OfficeMetrics } from "@/components/activity/OfficeMetrics"
import { ApprovalCard } from "@/components/activity/ApprovalCard"
import { Workspace } from "./Workspace"
import { agents, applyEvent, demoPrompt, initialRun } from "./execution.js"
import { startMockRun } from "./mockAdapter.js"
import { acknowledgeRunControl, canControlRun, workspaceReady } from "./liveControls.js"
import { applyLiveEvent, isLiveActive } from "./liveExecution.js"
import { entityChoiceTask } from "./richResults.js"
import { connectWorkspaceSocket, workspaceSocketUrl } from "./liveSocket.js"

const LivingOffice = lazy(() => import("@/components/office/LivingOffice").then(
  ({ LivingOffice }) => ({ default: LivingOffice }),
))

class OfficeBoundary extends Component {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    return this.state.failed
      ? <p role="status">The 3D office is unavailable. Supervisor Chat and Agent Activity are still available.</p>
      : this.props.children
  }
}

function WorkspaceSession({ companyId, userId, demo, onModeChange }) {
  const queryClient = useQueryClient()
  const scope = ["workspace-conversations", userId, companyId]
  const path = conversationPath(companyId)
  const selectionKey = `agentix.workspace.selection.${userId}.${companyId}`
  const [choice, setChoice] = useState(() => {
    const id = !demo && companyId && window.localStorage.getItem(selectionKey)
    return id ? { id } : null
  })
  const [demoRows, setDemoRows] = useState([])
  const [runs, setRuns] = useState({})
  const [pending, setPending] = useState({})
  const [summaries, setSummaries] = useState({})
  const [selectedAgent, setSelectedAgent] = useState(null)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const [approvalSubmission, setApprovalSubmission] = useState(null)
  const [connection, setConnection] = useState({ status: "connecting" })
  const lock = useRef(false)
  const controller = useRef()
  const mounted = useRef(false)
  const unconfirmed = useRef(null)

  const history = useInfiniteQuery({
    queryKey: scope, enabled: Boolean(companyId) && !demo, initialPageParam: undefined,
    queryFn: (page) => historyPage(path, page), getNextPageParam: (last) => last.next,
  })
  const conversations = demo ? demoRows : (history.data?.pages ?? []).flatMap(({ items }) => items)
  const selected = choice && (conversations.find(({ id }) => id === choice.id) ?? choice)
  const activeId = selected?.id
  const run = runs[activeId] ?? initialRun
  const ready = workspaceReady(demo, activeId, connection)
  const messageKey = [...scope, activeId, "messages"]
  const messages = useInfiniteQuery({
    queryKey: messageKey, enabled: Boolean(activeId) && !demo, initialPageParam: undefined,
    queryFn: (page) => historyPage(`${conversationPath(companyId, activeId)}messages/`, page),
    getNextPageParam: (last) => last.next,
  })
  const active = selected && {
    ...selected,
    messages: mergeMessages(demo ? undefined : messages.data?.pages, demo ? pending[activeId] ?? []
      : run.response ? [{ client_id: run.messageId ?? `stream-${run.id}`, role: "assistant", content: run.response }] : []).map(
      message => ({ ...message, tasks: summaries[message.id] ?? (message.id === `stream-${run.id}` ? run.tasks : undefined) }),
    ),
  }

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
      controller.current?.stop()
    }
  }, [])

  useEffect(() => {
    if (demo) return
    if (activeId) window.localStorage.setItem(selectionKey, activeId)
    else window.localStorage.removeItem(selectionKey)
  }, [activeId, demo, selectionKey])

  useEffect(() => {
    if (demo || !activeId) return
    const key = ["workspace-conversations", userId, companyId, activeId, "messages"]
    let snapshot = initialRun
    let refresh
    const disconnect = connectWorkspaceSocket({
      url: workspaceSocketUrl(import.meta.env.VITE_WS_BASE_URL || import.meta.env.VITE_API_BASE_URL, window.location.origin),
      conversationId: activeId,
      getToken: tokenStorage.getAccess,
      renewSession: () => api.get("/api/v1/accounts/me/"),
      onStatus: status => setConnection({ conversationId: activeId, status }),
      onEvent(event) {
        const next = applyLiveEvent(snapshot, event)
        if (snapshot === next) return
        snapshot = next
        setRuns(items => ({ ...items, [activeId]: next }))
        if (next.messageId) {
          const choice = entityChoiceTask(next.entityChoices)
          setSummaries(items => ({ ...items, [next.messageId]: choice ? [...next.tasks, choice] : next.tasks }))
        }
        if (event.event_type === "run.queued" || next.messageId) {
          clearTimeout(refresh)
          refresh = setTimeout(() => void queryClient.invalidateQueries({ queryKey: key }), 80)
        }
      },
    })
    return () => {
      clearTimeout(refresh)
      disconnect()
    }
  }, [activeId, companyId, demo, queryClient, userId])

  async function perform(operation) {
    if (lock.current || (!demo && !companyId)) return false
    lock.current = true
    setBusy(true)
    setError("")
    try {
      await operation()
      return true
    } catch (failure) {
      if (mounted.current) setError(failure.response?.data?.detail ||
        "The workspace request could not be confirmed. Please try again.")
      return false
    } finally {
      lock.current = false
      if (mounted.current) setBusy(false)
    }
  }

  async function create(title = "New chat") {
    const data = demo ? { id: crypto.randomUUID(), title, created_at: new Date().toISOString() }
      : (await api.post(path, { title })).data
    if (demo) setDemoRows(rows => [data, ...rows])
    if (mounted.current) {
      setChoice(data)
      setSelectedAgent(null)
    }
    if (!demo) void queryClient.invalidateQueries({ queryKey: scope, exact: true })
    return data
  }

  function send(value, fresh = false) {
    const prompt = typeof value === "string" ? value.trim() : ""
    if (!prompt || !ready || (!demo && isLiveActive(run))) return false
    return perform(async () => {
      if (!demo) {
        const conversation = selected || await create()
        const { id } = conversation
        if (unconfirmed.current?.id !== id || unconfirmed.current.prompt !== prompt) {
          unconfirmed.current = { id, prompt, requestId: crypto.randomUUID() }
        }
        const { data } = await api.post(`${conversationPath(companyId, id)}runs/`, {
          request_id: unconfirmed.current.requestId, message: prompt,
        })
        unconfirmed.current = null
        if (!mounted.current) return
        if (data.conversation_title && conversation.title !== data.conversation_title) {
          queryClient.setQueryData(scope, previous => withConversationTitle(previous, id, data.conversation_title))
          setChoice(current => current?.id === id ? { ...current, title: data.conversation_title } : current)
          void queryClient.invalidateQueries({ queryKey: scope, exact: true })
        }
        setRuns(items => items[id]?.id === data.run_id ? items
          : ({ ...items, [id]: { ...initialRun, id: data.run_id, status: data.status } }))
        void queryClient.invalidateQueries({ queryKey: [...scope, id, "messages"] })
        return
      }
      controller.current?.stop()
      const conversation = (!fresh && selected) || await create(prompt.slice(0, 70))
      const { id } = conversation
      const message = { client_id: crypto.randomUUID(), role: "user", content: prompt }
      if (!mounted.current) return
      setPending(items => ({ ...items, [id]: [...(items[id] ?? []), message] }))
      let snapshot = initialRun
      controller.current = startMockRun(prompt, event => {
        if (!mounted.current) return
        const updated = applyEvent(snapshot, event)
        snapshot = updated
        setRuns(items => ({ ...items, [id]: updated }))
        if (!["run_completed", "run_cancelled"].includes(event.type)) return
        const response = {
          client_id: crypto.randomUUID(), role: "assistant",
          content: event.type === "run_cancelled" ? "Demonstration stopped." : updated.response,
        }
        setSummaries(items => ({ ...items, [response.client_id]: updated.tasks }))
        setPending(items => ({ ...items, [id]: [...(items[id] ?? []), response] }))
      })
    })
  }

  function control(action, approvalId) {
    if (!activeId || !ready || !canControlRun(run, action, approvalId)) return
    return perform(async () => {
      const { data: response } = await api.post(`${conversationPath(companyId, activeId)}runs/${run.id}/actions/`, {
        action, ...(approvalId ? { approval_id: approvalId } : {}),
      })
      if (mounted.current) setRuns(items => ({
        ...items, [activeId]: acknowledgeRunControl(items[activeId], { action, approvalId, response }),
      }))
    })
  }

  const connectionLabels = {
    connecting: "Connecting…", restoring: "Restoring workflow…", connected: "Live",
    reconnecting: "Connection interrupted. Reconnecting…",
    unavailable: "Live updates unavailable for this conversation.", unauthorized: "Sign in again to receive live updates.",
  }
  const agentProps = { agents, run, selectedAgent, onSelectAgent: setSelectedAgent }
  const approvalControls = {
    approvalBusy: busy || !ready || (!demo && run.status !== "waiting"),
    approvalSubmission,
    onApproval: async (id, decision) => {
      if (demo) return controller.current?.resolve(id, decision)
      if (lock.current || !canControlRun(run, decision === "approved" ? "approve" : "reject", id)) return
      setApprovalSubmission({ id, decision })
      try {
        await control(decision === "approved" ? "approve" : "reject", id)
      } finally {
        if (mounted.current) setApprovalSubmission(null)
      }
    },
  }
  return <Workspace
    demo={demo}
    onModeChange={onModeChange}
    connectionLabel={activeId ? connectionLabels[connection.conversationId === activeId ? connection.status : "connecting"] : "Live execution"}
    conversations={conversations.map(row => ({ ...row, createdAt: row.created_at }))}
    activeConversation={active}
    onSelectConversation={(row) => {
      if (lock.current || activeId === row.id) return
      controller.current?.stop()
      setChoice(row)
      setSelectedAgent(null)
    }}
    onNewConversation={() => perform(async () => { controller.current?.stop(); await create() })}
    onRenameConversation={(row, title) => perform(async () => {
      const data = demo ? { ...row, title } : (await api.patch(conversationPath(companyId, row.id), { title })).data
      if (demo) setDemoRows(rows => rows.map(item => item.id === row.id ? data : item))
      else queryClient.setQueryData(scope, previous => withConversationTitle(previous, row.id, data.title))
      if (row.id === activeId && mounted.current) setChoice(data)
      await queryClient.invalidateQueries({ queryKey: scope, exact: true })
    })}
    onDeleteConversation={(row) => perform(async () => {
      if (row.id === activeId) controller.current?.stop()
      if (demo) setDemoRows(rows => rows.filter(item => item.id !== row.id))
      else await api.delete(conversationPath(companyId, row.id))
      if (row.id === activeId && mounted.current) setChoice(null)
      queryClient.removeQueries({ queryKey: [...scope, row.id, "messages"] })
      await queryClient.invalidateQueries({ queryKey: scope, exact: true })
    })}
    historyControls={{
      available: demo || Boolean(companyId), busy, error, executionReady: ready,
      list: demo ? { isSuccess: true } : history, messages: demo ? { isSuccess: true } : messages,
    }}
    onSend={send}
    onRetry={() => !demo && control("retry")}
    onStop={() => demo ? controller.current?.stop() : control("cancel")}
    onRestartDemo={() => send(demoPrompt, true)}
    run={run}
    office={(layout) => <OfficeBoundary><Suspense fallback={<p role="status">Loading the 3D office…</p>}><LivingOffice embedded demo={demo} {...agentProps} {...layout} /></Suspense></OfficeBoundary>}
    approvalReview={!demo && run.approval &&
      <ApprovalCard approval={run.approval} demo={false} agentId={run.tasks.find(task => task.id === run.approval.taskId)?.agentId} {...approvalControls} />}
    officeMetrics={<OfficeMetrics agents={agents} run={run} demo={demo} ready={ready} />}
    activity={<AgentActivity {...agentProps} demo={demo} {...approvalControls} />}
  />
}

export function LivingWorkspacePage() {
  const { company } = useActiveCompany()
  const userId = useAuthStore((state) => state.user?.id)
  const [demo, setDemo] = useState(false)
  return <WorkspaceSession key={JSON.stringify([userId, company?.id, demo])} companyId={company?.id}
    userId={userId} demo={demo} onModeChange={() => setDemo(value => !value)} />
}
