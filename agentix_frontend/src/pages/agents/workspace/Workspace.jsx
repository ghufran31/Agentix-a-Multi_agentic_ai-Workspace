import { Fragment, useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import {
  ArrowRight, Building2, ChevronDown, CircleHelp, Copy,
  Ellipsis, LayoutGrid, MessageSquare, Moon, PanelLeftClose, PanelLeftOpen,
  PanelRightClose, Plus, RotateCcw, Search, Settings, Sparkles,
  Pencil, Sun, Trash2, UserRound,
} from "lucide-react"
import { useActiveCompany } from "@/api/companies"
import { useLogout } from "@/api/auth"
import { useAuthStore } from "@/stores/authStore"
import { useUIStore } from "@/stores/uiStore"
import { ConfirmDialog } from "@/components/ui/ConfirmDialog"
import { Dialog, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/Dialog"
import { WorkspaceMarkdown } from "./WorkspaceMarkdown"
import { ChatComposer } from "./ChatComposer"
import { canControlRun } from "./liveControls.js"
import { groupConversations } from "./conversationSidebar.js"
import { MessageSkeleton, ProcessingIndicator } from "./ProcessingIndicator"
import { RichExecutionResults } from "./RichExecutionResult"
import { SuggestedActions } from "./SuggestedActions.jsx"
import { textOutsideResearchCards } from "./richResults.js"
import { responseActions } from "./suggestedActions.js"
import "./workspace.css"
import "./immersiveWorkspace.css"
import "./conversationSidebar.css"

const prompts = [
  "Find the best employees for my project.",
  "Research the latest market trends.",
  "Analyze company documents.",
  "Create a project plan.",
  "Summarize my unread emails.",
]
const emptyMessages = []

function IconButton({ label, icon: Icon, ...props }) {
  return <button type="button" className="aw-icon" aria-label={label} title={label} {...props}><Icon size={17} aria-hidden="true" /></button>
}

function WorkspaceHeader({ onSearch, onToggleHistory, onToggleActivity, historyOpen, activityOpen }) {
  const { theme, toggleTheme } = useUIStore()
  const user = useAuthStore((state) => state.user)
  const { company, companies, setActiveCompany } = useActiveCompany()
  const logout = useLogout()

  return (
    <header className="aw-header">
      <div className="aw-header-start">
        <IconButton label={historyOpen ? "Hide conversations" : "Show conversations"} icon={historyOpen ? PanelLeftClose : PanelLeftOpen} onClick={onToggleHistory} aria-expanded={historyOpen} aria-controls="aw-history" />
        <Link className="aw-brand" to="/agents" aria-label="Agentix AI Workspace">
          <span className="aw-brand-mark"><Sparkles size={18} aria-hidden="true" /></span>
          <span>Agentix</span>
        </Link>
        <h1 className="aw-header-title">AI Workspace</h1>
      </div>
      <div className="aw-header-end">
        <button type="button" className="aw-search-trigger" onClick={onSearch} aria-label="Search conversations"><Search size={15} aria-hidden="true" /><span>Search conversations</span></button>
        <label className="aw-company" title={company?.name || "No active company"}>
          <Building2 size={15} aria-hidden="true" />
          <select aria-label="Active company" value={company?.id ?? ""} disabled={!companies.length} onChange={(event) => {
            const next = companies.find(({ id }) => String(id) === event.target.value)
            if (next) setActiveCompany(next)
          }}>
            {!companies.length && <option value="">No company</option>}
            {companies.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
          </select>
        </label>
        <Link className="aw-manual" to="/dashboard" title="Manual Workspace" aria-label="Manual Workspace"><LayoutGrid size={15} aria-hidden="true" /><span>Manual Workspace</span></Link>
        <IconButton label="Toggle theme" icon={theme === "dark" ? Sun : Moon} onClick={toggleTheme} />
        <IconButton label={activityOpen ? "Hide office and activity" : "Show office and activity"} icon={PanelRightClose} onClick={onToggleActivity} aria-expanded={activityOpen} aria-controls="aw-right-panel" />
        <details className="aw-profile">
          <summary aria-label="User profile menu" title="User profile menu">{user?.username?.slice(0, 2).toUpperCase() || <UserRound size={17} />}</summary>
          <div className="aw-profile-menu">
            <strong>{user?.username || "Account"}</strong>
            <Link to="/profile">Profile</Link>
            <button type="button" onClick={() => logout.mutate()}>Sign out</button>
          </div>
        </details>
      </div>
    </header>
  )
}

export function ConversationHistory({ conversations, activeId, filter, setFilter, searchRef, onSelect, onNew, onClose, onRename, onDelete, controls, demo, open }) {
  const [edit, setEdit] = useState(null)
  const [remove, setRemove] = useState(null)
  const [titleDraft, setTitleDraft] = useState("")
  const historyRef = useRef(null)
  useEffect(() => {
    if (!open) historyRef.current?.querySelector(":popover-open")?.hidePopover()
  }, [open])
  const { list, busy, available } = controls
  const visible = conversations.filter((conversation) => conversation.title.toLowerCase().includes(filter.trim().toLowerCase()))
  return (
    <aside ref={historyRef} id="aw-history" className="aw-history" aria-label="Conversation history" inert={!open} aria-hidden={!open}>
      <div className="aw-history-top">
        <span>Conversations</span>
        <IconButton label="Close conversation history" icon={PanelLeftClose} onClick={onClose} />
      </div>
      <button type="button" className="aw-new" onClick={onNew} disabled={!available || busy}><Plus size={17} /> New Chat</button>
      <label className="aw-history-search"><Search size={15} /><input ref={searchRef} placeholder="Search conversations" aria-label="Filter conversation history" value={filter} onChange={(event) => setFilter(event.target.value)} /></label>
      <div className="aw-history-list">
        {!available && <p>Select a company to save conversations.</p>}
        {available && list.isPending && <p role="status">Loading conversations…</p>}
        {list.isError && <button type="button" className="aw-history-entry" onClick={() => list.refetch()}>Retry loading conversations</button>}
        {available && list.isSuccess && !visible.length && <p>{filter ? "No matching conversations in loaded history." : demo ? "Your demo chats will appear here." : "Your conversations will appear here."}</p>}
        {groupConversations(visible).map(({ label, rows }) => (
            <section key={label}>
              <h2>{label}</h2>
              {rows.map(row => <div className="aw-history-row" key={row.id} data-selected={row.id === activeId || undefined}>
                <button className="aw-history-entry" type="button" aria-current={row.id === activeId ? "true" : undefined} title={row.title} onClick={() => onSelect(row)}>
                  <MessageSquare size={15} aria-hidden="true" /><span>{row.title}</span>
                </button>
                <IconButton label={`Actions for ${row.title}`} icon={Ellipsis} disabled={busy}
                  popoverTarget={`aw-conversation-actions-${row.id}`} />
                <div className="aw-conversation-actions" id={`aw-conversation-actions-${row.id}`} popover="auto" role="group"
                  aria-label={`Actions for ${row.title}`}>
                  <button type="button" disabled={busy} onClick={(event) => {
                    event.currentTarget.parentElement.hidePopover()
                    setEdit(row)
                    setTitleDraft(row.title)
                  }}><Pencil size={15} aria-hidden="true" /> Rename</button>
                  <button type="button" disabled={busy} onClick={(event) => {
                    event.currentTarget.parentElement.hidePopover()
                    setRemove(row)
                  }}><Trash2 size={15} aria-hidden="true" /> Delete</button>
                </div>
              </div>)}
            </section>
        ))}
        {list.hasNextPage && <button type="button" className="aw-history-entry" onClick={() => list.fetchNextPage()} disabled={list.isFetchingNextPage}>Load older chats</button>}
      </div>
      <Link className="aw-settings" to="/settings"><Settings size={16} /> Settings</Link>
      <Dialog open={Boolean(edit)} onClose={() => setEdit(null)} className="max-w-sm">
        <DialogHeader><DialogTitle>Rename conversation</DialogTitle></DialogHeader>
        <form onSubmit={async event => {
          event.preventDefault()
          if (edit && titleDraft.trim() && await onRename(edit, titleDraft.trim())) setEdit(null)
        }}>
          <label>Title<input className="aw-conversation-title" maxLength={160} value={titleDraft} onChange={event => setTitleDraft(event.target.value)} required /></label>
          <DialogFooter><button type="submit" className="aw-new" disabled={busy || !titleDraft.trim()}>Save title</button></DialogFooter>
        </form>
      </Dialog>
      <ConfirmDialog open={Boolean(remove)} onClose={() => setRemove(null)} title="Delete conversation?" description="This permanently removes the conversation and its messages." confirmText="Delete" loading={busy} onConfirm={async () => {
        if (remove && await onDelete(remove)) setRemove(null)
      }} />
    </aside>
  )
}

function ExecutionSummary({ tasks = [] }) {
  if (!tasks.length) return null
  return (
    <details className="aw-execution-summary">
      <summary><ChevronDown size={15} aria-hidden="true" /> Execution summary</summary>
      <ul>{tasks.map((task) => (
        <li key={task.id}>
          <strong>{task.title}</strong> · {task.status.replaceAll("_", " ")}
          {typeof task.result === "string" && <p>{task.result}</p>}
          {task.error && <p>{task.error}</p>}
        </li>
      ))}</ul>
    </details>
  )
}

function ChatMessage({ message, tasks, onCopy, demo, streaming, onSelectEntity, actions }) {
  const isUser = message.role === "user"
  const body = isUser && !demo
    ? message.content.replace(/^Select entity (\d+) [a-f0-9]{16}$/i, "Selected record #$1")
    : demo ? message.content : textOutsideResearchCards(message.content, message.tasks)
  return (
    <article className={`aw-message ${isUser ? "aw-message-user" : "aw-message-supervisor"}`} data-streaming={streaming || undefined}>
      {!isUser && <span className="aw-message-mark"><Sparkles size={16} aria-hidden="true" /></span>}
      <div>
        {!isUser && <div className="aw-message-author">Supervisor {demo && <span>Demo</span>}</div>}
        {isUser ? <p>{body}</p> : body && <WorkspaceMarkdown content={body} />}
        {!isUser && <>
          {demo ? <ExecutionSummary tasks={message.tasks ?? tasks} /> :
            <RichExecutionResults tasks={message.tasks} onSelectEntity={onSelectEntity} />}
          <SuggestedActions {...actions} />
          <IconButton label="Copy response" icon={Copy} onClick={() => onCopy(message.content)} />
        </>}
      </div>
    </article>
  )
}

function SupervisorChat({ conversation, run, onSend, onStop, onRetry, onReview, controls, demo, approvalReview, immersive }) {
  const [draft, setDraft] = useState("")
  const [copyStatus, setCopyStatus] = useState("")
  const messages = conversation?.messages ?? emptyMessages
  const scrollRef = useRef(null)
  const pinned = useRef(true)
  const running = ["queued", "running", "waiting", "cancelling"].includes(run?.status)
  const tasks = Array.isArray(run?.tasks) ? run.tasks : Object.values(run?.tasks ?? {})

  const scrollToEnd = () => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight
  }

  useEffect(() => {
    if (pinned.current) scrollToEnd()
  }, [messages, immersive, run?.status, run?.stage, run?.tasks])

  useEffect(() => {
    if (!scrollRef.current) return
    const observer = new ResizeObserver(() => {
      if (pinned.current) scrollToEnd()
    })
    observer.observe(scrollRef.current)
    return () => observer.disconnect()
  }, [])

  async function copy(content) {
    try {
      await navigator.clipboard.writeText(content)
      setCopyStatus("Response copied.")
    } catch {
      setCopyStatus("Could not copy this response. Select and copy the text instead.")
    }
  }

  const processing = running && <ProcessingIndicator run={run} connected={controls.executionReady} demo={demo} />
  const streamingIndex = running && run.response && messages.at(-1)?.role === "assistant"
    ? messages.length - 1 : -1

  return (
    <div className="aw-chat-body">
      <div className="aw-chat-scroll" ref={scrollRef} role="log" aria-label="Supervisor conversation" aria-live="polite" onScroll={(event) => {
        const area = event.currentTarget
        pinned.current = area.scrollHeight - area.scrollTop - area.clientHeight < 56
      }}>
        {controls.messages.hasNextPage && <button type="button" className="aw-history-entry" disabled={controls.messages.isFetchingNextPage} onClick={() => {
          pinned.current = false
          void controls.messages.fetchNextPage()
        }}>Load earlier messages</button>}
        {controls.messages.isError && <button type="button" className="aw-history-entry" onClick={() => controls.messages.refetch()}>Retry loading messages</button>}
        {conversation && controls.messages.isPending && <MessageSkeleton />}
        {messages.length ? messages.map((message, index) => (
          <Fragment key={message.id}>
            {index === streamingIndex && processing}
            <ChatMessage message={message} tasks={index === messages.length - 1 && !running ? tasks : undefined}
              onCopy={copy} demo={demo} streaming={index === streamingIndex}
              actions={{ ...responseActions(run, message.id, { demo, latest: index === messages.length - 1,
                ready: controls.executionReady, busy: controls.busy }), onSubmit: onSend, onReview, onRetry }}
              onSelectEntity={index === messages.length - 1 && message.id === run?.messageId && !running &&
                !controls.busy && controls.executionReady ? onSend : undefined} />
          </Fragment>
        )) : (!conversation || controls.messages.isSuccess) && (
          <div className="aw-welcome">
            <span className="aw-welcome-mark"><Sparkles size={24} aria-hidden="true" /></span>
            <h3>What are we working on?</h3>
            <p>Try a request to see how the Supervisor coordinates the agents.</p>
            <div className="aw-prompts">{prompts.map((prompt) => <button type="button" key={prompt} onClick={() => setDraft(prompt)}>{prompt}<ArrowRight size={13} aria-hidden="true" /></button>)}</div>
          </div>
        )}
        {streamingIndex === -1 && processing}
        {!demo && running && !run.response && <RichExecutionResults tasks={tasks} />}
        {approvalReview}
      </div>
      <ChatComposer draft={draft} onDraftChange={setDraft} onSend={onSend} onAccepted={(content) => {
        pinned.current = true
        setDraft(previous => previous.trim() === content ? "" : previous)
      }} enabled={controls.available && controls.executionReady} busy={controls.busy} running={running}
        onStop={(demo ? run?.status === "running" : canControlRun(run, "cancel")) ? onStop : undefined}
        cancelLabel={demo ? "Stop demo execution" : "Cancel workflow"}
        onLatest={messages.length > 0 ? scrollToEnd : undefined} copyStatus={copyStatus} />
    </div>
  )
}

const constrainPanel = (value) => Math.min(52, Math.max(30, value))
const constrainChatPanel = (value) => Math.min(55, Math.max(25, value))
const wideLayout = "(min-width: 1180px)"

export function Workspace({ office, officeMetrics, activity, conversations = [], activeConversation, onSelectConversation, onNewConversation, onRenameConversation, onDeleteConversation, historyControls, onSend, onStop, onRetry, onRestartDemo, run, demo, onModeChange, connectionLabel, approvalReview }) {
  const [filter, setFilter] = useState("")
  const [historyOpen, setHistoryOpen] = useState(() => typeof window !== "undefined" && window.matchMedia(wideLayout).matches)
  const [activityOpen, setActivityOpen] = useState(true)
  const [immersive, setImmersive] = useState(false)
  const [chatOpen, setChatOpen] = useState(true)
  const [chatWidth, setChatWidth] = useState(33)
  const [immersiveActivity, setImmersiveActivity] = useState(false)

  const [panelWidth, setPanelWidth] = useState(34)
  const searchRef = useRef(null)
  const layoutRef = useRef(null)
  const activityRef = useRef(null)
  const focusSearch = useRef(false)
  const focusActivity = useRef(false)
  const reviewTrigger = useRef(null)

  useEffect(() => {
    if (!immersive) return
    const layout = layoutRef.current
    const onFullscreenChange = () => {
      if (document.fullscreenElement !== layout) setImmersive(false)
    }
    const onEscape = (event) => {
      if (event.key !== "Escape" || event.defaultPrevented) return
      if (immersiveActivity) {
        event.preventDefault()
        setImmersiveActivity(false)
        reviewTrigger.current?.focus()
      } else if (!document.fullscreenElement) setImmersive(false)
    }
    document.addEventListener("fullscreenchange", onFullscreenChange)
    document.addEventListener("keydown", onEscape)
    return () => {
      document.removeEventListener("fullscreenchange", onFullscreenChange)
      document.removeEventListener("keydown", onEscape)
    }
  }, [immersive, immersiveActivity])

  useEffect(() => {
    const viewport = window.matchMedia(wideLayout)
    const onChange = (event) => setHistoryOpen(event.matches)
    viewport.addEventListener("change", onChange)
    return () => viewport.removeEventListener("change", onChange)
  }, [])

  useEffect(() => {
    if (historyOpen && focusSearch.current) {
      searchRef.current?.focus()
      focusSearch.current = false
    }
  }, [historyOpen])

  useEffect(() => {
    if ((immersive ? immersiveActivity : activityOpen) && focusActivity.current) {
      activityRef.current?.focus()
      focusActivity.current = false
    }
  }, [activityOpen, immersive, immersiveActivity])

  async function toggleImmersive() {
    const layout = layoutRef.current
    if (immersive) {
      if (document.fullscreenElement === layout) {
        try { await document.exitFullscreen() } catch { return }
      }
      setImmersive(false)
      return
    }
    setImmersiveActivity(false)
    setImmersive(true)
    try { await layout.requestFullscreen?.() } catch { /* Keep viewport mode when fullscreen is unavailable. */ }
  }

  function reviewActivity() {
    if (immersive) {
      reviewTrigger.current = document.activeElement
      if (immersiveActivity) activityRef.current?.focus()
      else {
        focusActivity.current = true
        setImmersiveActivity(true)
      }
    } else if (activityOpen) activityRef.current?.focus()
    else {
      focusActivity.current = true
      setActivityOpen(true)
    }
  }

  function startSearch() {
    if (historyOpen) searchRef.current?.focus()
    else {
      focusSearch.current = true
      setHistoryOpen(true)
    }
  }

  function resize(event) {
    const bounds = layoutRef.current.getBoundingClientRect()
    setPanelWidth(constrainPanel((bounds.right - event.clientX) / bounds.width * 100))
  }

  function resizeChat(event) {
    const bounds = layoutRef.current.getBoundingClientRect()
    setChatWidth(constrainChatPanel((event.clientX - bounds.left) / bounds.width * 100))
  }

  function closeCompactHistory() {
    if (!window.matchMedia(wideLayout).matches) setHistoryOpen(false)
  }

  return (
    <div className="aw-workspace" data-immersive={immersive}>
      <WorkspaceHeader onSearch={startSearch} onToggleHistory={() => setHistoryOpen((open) => !open)} onToggleActivity={() => setActivityOpen((open) => !open)} historyOpen={historyOpen} activityOpen={activityOpen} />
      <div className="aw-demo-bar">
        <span role="status"><CircleHelp size={15} aria-hidden="true" /><strong>{demo ? "Demo mode" : connectionLabel}</strong>{demo && <span className="aw-demo-description">Simulated execution and results</span>}</span>
        <div>
          {demo && <button type="button" onClick={onRestartDemo} disabled={!historyControls.available || historyControls.busy}><RotateCcw size={14} aria-hidden="true" /> Restart demo</button>}
          <button type="button" onClick={onModeChange}>{demo ? "Live workspace" : "Try demo"}</button>
        </div>
      </div>
      <div className="aw-layout" data-history={historyOpen} data-activity={activityOpen} data-immersive={immersive}
        data-chat-open={chatOpen} data-immersive-activity={immersiveActivity}
        style={{ "--aw-panel-width": `${panelWidth}%`, "--aw-immersive-chat-width": `${chatWidth}%` }} ref={layoutRef}>
        <ConversationHistory open={historyOpen} conversations={conversations} activeId={activeConversation?.id} filter={filter} setFilter={setFilter} searchRef={searchRef} onSelect={(id) => {
          onSelectConversation(id)
          closeCompactHistory()
        }} onNew={() => {
          onNewConversation()
          setFilter("")
          closeCompactHistory()
        }} onClose={() => setHistoryOpen(false)} onRename={onRenameConversation} onDelete={onDeleteConversation} controls={historyControls} demo={demo} />
        <main className="aw-center" id="aw-supervisor-panel" inert={immersive && !chatOpen}>
          <section className="aw-pane aw-chat" aria-labelledby="aw-chat-title">
            <header className="aw-pane-heading"><h2 id="aw-chat-title"><Sparkles size={17} /> Supervisor Chat</h2>
              {immersive && <IconButton label="View agent activity" icon={LayoutGrid} onClick={reviewActivity} />}
            </header>
            {historyControls.error && <p className="aw-history-error" role="alert">{historyControls.error}</p>}
            <SupervisorChat key={activeConversation?.id ?? "new"} conversation={activeConversation} run={run} onSend={onSend} onStop={onStop}
              onRetry={onRetry} onReview={reviewActivity} controls={historyControls} demo={demo} approvalReview={approvalReview} immersive={immersive} />
          </section>
        </main>
        {immersive && chatOpen && <div className="aw-splitter aw-immersive-splitter" role="separator" tabIndex={0} aria-orientation="vertical"
          aria-label="Resize Supervisor Chat" aria-controls="aw-supervisor-panel" aria-valuemin={25} aria-valuemax={55} aria-valuenow={Math.round(chatWidth)}
          onPointerDown={(event) => event.currentTarget.setPointerCapture(event.pointerId)}
          onPointerMove={(event) => {
            if (event.currentTarget.hasPointerCapture(event.pointerId)) resizeChat(event)
          }} onKeyDown={(event) => {
            const adjustment = { ArrowLeft: -3, ArrowRight: 3, Home: -100, End: 100 }[event.key]
            if (adjustment === undefined) return
            event.preventDefault()
            setChatWidth((value) => constrainChatPanel(value + adjustment))
          }} />}
        {!immersive && activityOpen && <div className="aw-splitter" role="separator" tabIndex={0} aria-orientation="vertical" aria-label="Resize office and activity" aria-controls="aw-right-panel" aria-valuemin={30} aria-valuemax={52} aria-valuenow={Math.round(panelWidth)} aria-valuetext={`${Math.round(panelWidth)} percent`} onPointerDown={(event) => {
          event.currentTarget.setPointerCapture(event.pointerId)
          layoutRef.current.dataset.resizing = "true"
          resize(event)
        }} onPointerMove={(event) => {
          if (event.currentTarget.hasPointerCapture(event.pointerId)) resize(event)
        }} onLostPointerCapture={() => {
          delete layoutRef.current.dataset.resizing
        }} onKeyDown={(event) => {
          const adjustment = { ArrowLeft: 3, ArrowRight: -3, Home: -100, End: 100 }[event.key]
          if (adjustment === undefined) return
          event.preventDefault()
          setPanelWidth((value) => constrainPanel(value + adjustment))
        }} />}
        <aside id="aw-right-panel" className="aw-right" aria-label="Office and activity" hidden={!activityOpen}>
          <section className="aw-pane aw-office" aria-labelledby="aw-office-title">
            <header className="aw-pane-heading"><h2 id="aw-office-title"><Building2 size={17} /> Living AI Office</h2><IconButton label="Collapse office and activity" icon={PanelRightClose} onClick={() => setActivityOpen(false)} /></header>
            <div className="aw-office-content">{office({ immersive, onToggleImmersive: toggleImmersive, chatOpen,
              onToggleChat: () => setChatOpen((open) => !open) })}</div>
          </section>
          {!immersive && officeMetrics}
          <section className="aw-pane aw-activity-pane" aria-label="Agent activity" ref={activityRef} tabIndex={-1}>
            <header className="aw-pane-heading"><h2>Agent Activity</h2>
              {immersive && <IconButton label="Close agent activity" icon={PanelRightClose} onClick={() => {
                setImmersiveActivity(false)
                reviewTrigger.current?.focus()
              }} />}
            </header>
            <div className="aw-activity-content">{activity}</div>
          </section>
        </aside>
      </div>
    </div>
  )
}
