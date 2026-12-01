
import { useState, useCallback } from "react"
import {
  ReactFlow,
  Background,
  Handle,
  Position,
  MarkerType,
  useNodesState,
  useEdgesState
} from "@xyflow/react"
import "@xyflow/react/dist/style.css"

import {
  Bot,
  Database,
  Users,
  FolderKanban,
  BrainCircuit,
  Play,
  RotateCcw,
  CheckCircle2,
  Circle,
  Loader2,
  Activity,
  Terminal,
  Sparkles,
  Zap,
  MessageSquare,
  Workflow,
  Cpu
} from "lucide-react"

const initialNodes = [
  {
    id: "supervisor",
    type: "agent",
    position: { x: 300, y: 25 },
    data: {
      label: "Supervisor Agent",
      description: "Analyzes and assigns tasks",
      icon: "supervisor",
      color: "#6366f1",
      status: "idle"
    }
  },
  {
    id: "database",
    type: "agent",
    position: { x: 30, y: 205 },
    data: {
      label: "Database Agent",
      description: "Fetches and analyzes data",
      icon: "database",
      color: "#0ea5e9",
      status: "idle"
    }
  },
  {
    id: "employee",
    type: "agent",
    position: { x: 300, y: 205 },
    data: {
      label: "Employee Agent",
      description: "Handles employee information",
      icon: "employee",
      color: "#10b981",
      status: "idle"
    }
  },
  {
    id: "project",
    type: "agent",
    position: { x: 570, y: 205 },
    data: {
      label: "Project Agent",
      description: "Manages project information",
      icon: "project",
      color: "#f59e0b",
      status: "idle"
    }
  },
  {
    id: "final",
    type: "agent",
    position: { x: 300, y: 385 },
    data: {
      label: "Final Boss Agent",
      description: "Combines all agent results",
      icon: "final",
      color: "#8b5cf6",
      status: "idle"
    }
  }
]

const initialEdges = [
  {
    id: "e1",
    source: "supervisor",
    target: "database",
    animated: false,
    style: { stroke: "var(--border)", strokeWidth: 2 }
  },
  {
    id: "e2",
    source: "supervisor",
    target: "employee",
    animated: false,
    style: { stroke: "var(--border)", strokeWidth: 2 }
  },
  {
    id: "e3",
    source: "supervisor",
    target: "project",
    animated: false,
    style: { stroke: "var(--border)", strokeWidth: 2 }
  },
  {
    id: "e4",
    source: "database",
    target: "final",
    animated: false,
    style: { stroke: "var(--border)", strokeWidth: 2 }
  },
  {
    id: "e5",
    source: "employee",
    target: "final",
    animated: false,
    style: { stroke: "var(--border)", strokeWidth: 2 }
  },
  {
    id: "e6",
    source: "project",
    target: "final",
    animated: false,
    style: { stroke: "var(--border)", strokeWidth: 2 }
  }
]

const iconMap = {
  supervisor: Cpu,
  database: Database,
  employee: Users,
  project: FolderKanban,
  final: BrainCircuit
}

function AgentNode({ data }) {
  const Icon = iconMap[data.icon] || Bot

  return (
    <div
      className="min-w-[200px] rounded-xl border border-border bg-card p-3 shadow-[0_8px_25px_rgba(15,23,42,0.07)] transition-all duration-300"
      style={{
        borderColor:
          data.status === "running"
            ? data.color
            : data.status === "completed"
              ? "#86efac"
              : "var(--border)",
        boxShadow:
          data.status === "running"
            ? `0 0 25px ${data.color}25`
            : "0 5px 20px rgba(15,23,42,0.06)"
      }}
    >
      <Handle
        type="target"
        position={Position.Top}
        className="!h-2.5 !w-2.5 !border-2 !border-card !bg-indigo-400"
      />

      <div className="flex items-center gap-2.5">
        <div
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg"
          style={{ backgroundColor: `${data.color}15` }}
        >
          <Icon size={20} style={{ color: data.color }} />
        </div>

        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-bold text-foreground">
            {data.label}
          </h3>
          <p className="mt-1 text-[10px] text-muted-foreground">
            {data.description}
          </p>
        </div>
      </div>

      <div className="mt-3 flex items-center justify-between border-t border-border pt-2.5">
        <span className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
          Agent Status
        </span>

        {data.status === "running" ? (
          <span className="flex items-center gap-1.5 text-[10px] font-semibold text-indigo-500">
            <Loader2 size={12} className="animate-spin" />
            Running
          </span>
        ) : data.status === "completed" ? (
          <span className="flex items-center gap-1.5 text-[10px] font-semibold text-emerald-500">
            <CheckCircle2 size={12} />
            Completed
          </span>
        ) : (
          <span className="flex items-center gap-1.5 text-[10px] font-medium text-muted-foreground">
            <Circle size={10} />
            Waiting
          </span>
        )}
      </div>

      <Handle
        type="source"
        position={Position.Bottom}
        className="!h-2.5 !w-2.5 !border-2 !border-card !bg-indigo-400"
      />
    </div>
  )
}

const nodeTypes = {
  agent: AgentNode
}

const wait = (ms) =>
  new Promise((resolve) => setTimeout(resolve, ms))

function SectionTitle({ icon: Icon, title, subtitle, color = "indigo" }) {
  const colors = {
    indigo: "bg-indigo-500/10 text-indigo-500",
    violet: "bg-violet-500/10 text-violet-500",
    emerald: "bg-emerald-500/10 text-emerald-500",
    amber: "bg-amber-500/10 text-amber-500"
  }

  return (
    <div className="flex items-center gap-3">
      <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${colors[color]}`}>
        <Icon size={17} />
      </div>

      <div>
        <h2 className="text-sm font-bold text-foreground">{title}</h2>
        {subtitle && (
          <p className="mt-0.5 text-xs text-muted-foreground">{subtitle}</p>
        )}
      </div>
    </div>
  )
}

export function AgentsPage() {
  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes)
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges)

  const [task, setTask] = useState("")

  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hello! I'm your Agentix Supervisor. Enter a task and I'll coordinate the agents to process it."
    }
  ])

  const [logs, setLogs] = useState([
    "Agentix system initialized",
    "All agents are waiting for tasks"
  ])

  const [running, setRunning] = useState(false)
  const [completed, setCompleted] = useState(false)
  const [activeAgent, setActiveAgent] = useState("None")
  const [finalAnswer, setFinalAnswer] = useState("")

  const addLog = (message) => {
    setLogs((prev) => [
      `${new Date().toLocaleTimeString()}  ${message}`,
      ...prev
    ])
  }

  const updateNode = useCallback(
    (id, status) => {
      setNodes((prev) =>
        prev.map((node) =>
          node.id === id
            ? { ...node, data: { ...node.data, status } }
            : node
        )
      )
    },
    [setNodes]
  )

  const updateEdge = useCallback(
    (source, target, active) => {
      setEdges((prev) =>
        prev.map((edge) =>
          edge.source === source && edge.target === target
            ? {
                ...edge,
                animated: active,
                style: {
                  stroke: active ? "#6366f1" : "var(--border)",
                  strokeWidth: active ? 3 : 2
                }
              }
            : edge
        )
      )
    },
    [setEdges]
  )

  const resetWorkflow = () => {
    setNodes(
      initialNodes.map((node) => ({
        ...node,
        data: { ...node.data, status: "idle" }
      }))
    )

    setEdges(
      initialEdges.map((edge) => ({
        ...edge,
        animated: false,
        style: { stroke: "var(--border)", strokeWidth: 2 }
      }))
    )

    setRunning(false)
    setCompleted(false)
    setActiveAgent("None")
    setFinalAnswer("")
    setTask("")
    setMessages([
      {
        role: "assistant",
        text: "Hello! I'm your Agentix Supervisor. Enter a task and I'll coordinate the agents to process it."
      }
    ])
    setLogs([
      "Workflow reset",
      "All agents are waiting for tasks"
    ])
  }

  const runWorkflow = async () => {
    if (!task.trim() || running) return

    const userTask = task.trim()

    setMessages((prev) => [
      ...prev,
      { role: "user", text: userTask }
    ])

    setTask("")
    setRunning(true)
    setCompleted(false)
    setFinalAnswer("")

    setNodes(
      initialNodes.map((node) => ({
        ...node,
        data: { ...node.data, status: "idle" }
      }))
    )

    setEdges(
      initialEdges.map((edge) => ({
        ...edge,
        animated: false,
        style: { stroke: "var(--border)", strokeWidth: 2 }
      }))
    )

    await wait(300)

    try {
      setActiveAgent("Supervisor Agent")
      updateNode("supervisor", "running")
      addLog("Supervisor Agent received the task")

      await wait(1200)

      updateNode("supervisor", "completed")
      addLog("Supervisor analyzed the task")
      addLog("Supervisor assigned work to specialized agents")

      const agents = [
        {
          id: "database",
          name: "Database Agent"
        },
        {
          id: "employee",
          name: "Employee Agent"
        },
        {
          id: "project",
          name: "Project Agent"
        }
      ]

      for (const agent of agents) {
        setActiveAgent(agent.name)

        updateEdge("supervisor", agent.id, true)
        updateNode(agent.id, "running")

        addLog(`${agent.name} started processing`)

        await wait(1400)

        updateNode(agent.id, "completed")
        updateEdge("supervisor", agent.id, false)

        addLog(`${agent.name} completed its processing`)
      }

      setActiveAgent("Final Boss Agent")

      for (const agent of agents) {
        updateEdge(agent.id, "final", true)
      }

      updateNode("final", "running")
      addLog("Final Boss Agent received all agent results")

      await wait(1600)

      updateNode("final", "completed")

      for (const agent of agents) {
        updateEdge(agent.id, "final", false)
      }

      const answer =
        `Task received: ${userTask}\n\n` +
        `Supervisor Agent: Task analyzed and assigned successfully.\n\n` +
        `Database Agent: Data analysis step completed.\n\n` +
        `Employee Agent: Employee analysis step completed.\n\n` +
        `Project Agent: Project analysis step completed.\n\n` +
        `Final Boss Agent: All agent outputs have been collected and combined. The workflow simulation has completed successfully.\n\n` +
        `Note: These are simulated results. Connect your backend APIs to process real database, employee and project data.`

      setFinalAnswer(answer)

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: answer
        }
      ])

      addLog("Final Boss combined the agent outputs")
      addLog("Workflow completed successfully")

      setCompleted(true)
      setActiveAgent("Completed")
    } catch (error) {
      addLog(`Workflow error: ${error.message}`)

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: "Something went wrong while running the workflow."
        }
      ])
    } finally {
      setRunning(false)
    }
  }

  const onConnect = useCallback(
    (connection) => {
      setEdges((eds) => [
        ...eds,
        {
          ...connection,
          id: `${connection.source}-${connection.target}`,
          markerEnd: { type: MarkerType.ArrowClosed },
          style: { stroke: "#818cf8", strokeWidth: 2 }
        }
      ])
    },
    [setEdges]
  )

  const completedAgents = nodes.filter(
    (node) => node.data.status === "completed"
  ).length

  return (
    <div className="min-h-full bg-background p-3 text-foreground md:p-5">

      <div className="mx-auto max-w-[1800px] space-y-4">

        {/* Header */}

        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">

          <div>
            <div className="mb-1.5 flex items-center gap-2 text-xs font-semibold text-indigo-500">
              <Sparkles size={15} />
              Agentix Intelligence Platform
            </div>

            <h1 className="text-2xl font-extrabold tracking-tight text-foreground md:text-3xl">
              AI Agent Control Center
            </h1>

            <p className="mt-1.5 text-xs text-muted-foreground">
              Manage, monitor and coordinate your intelligent AI workforce.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">

            <div className="flex items-center gap-2 rounded-lg border border-border bg-card px-3 py-2.5 shadow-sm">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  running
                    ? "animate-pulse bg-indigo-500/100"
                    : completed
                      ? "bg-emerald-500/100"
                      : "bg-slate-400"
                }`}
              />

              <span className="text-xs font-semibold text-muted-foreground">
                {running
                  ? "Workflow Running"
                  : completed
                    ? "Workflow Completed"
                    : "System Ready"}
              </span>
            </div>

            <button
              onClick={resetWorkflow}
              disabled={running}
              className="flex items-center gap-2 rounded-lg border border-border bg-card px-3 py-2 text-xs font-semibold text-muted-foreground shadow-sm transition hover:border-indigo-200 hover:bg-indigo-500/100/10 hover:text-indigo-500 disabled:opacity-40"
            >
              <RotateCcw size={15} />
              Reset
            </button>

          </div>
        </div>

        {/* Overview Stats */}

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">

          <div className="rounded-xl border border-border bg-card p-4 shadow-sm">
            <div className="flex items-center justify-between">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-500">
                <Bot size={22} />
              </div>
              <span className="rounded-full bg-indigo-500/10 px-2.5 py-1 text-[10px] font-bold text-indigo-500">
                AI WORKSPACE
              </span>
            </div>
            <p className="mt-3 text-xl font-extrabold text-foreground">05</p>
            <p className="mt-1 text-xs font-medium text-muted-foreground">Total AI Agents</p>
          </div>

          <div className="rounded-xl border border-border bg-card p-4 shadow-sm">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-500">
              <CheckCircle2 size={22} />
            </div>
            <p className="mt-3 text-xl font-extrabold text-foreground">{completedAgents}</p>
            <p className="mt-1 text-xs font-medium text-muted-foreground">Completed Agents</p>
          </div>

          <div className="rounded-xl border border-border bg-card p-4 shadow-sm">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-violet-500/10 text-violet-500">
              <Activity size={22} />
            </div>
            <p className="mt-3 text-xl font-extrabold text-foreground">
              {running ? "Active" : completed ? "Done" : "Idle"}
            </p>
            <p className="mt-1 text-xs font-medium text-muted-foreground">Workflow Activity</p>
          </div>

          <div className="rounded-xl border border-border bg-card p-4 shadow-sm">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-amber-500/10 text-amber-500">
              <Zap size={22} />
            </div>
            <p className="mt-3 text-xl font-extrabold text-foreground">
              {logs.length}
            </p>
            <p className="mt-1 text-xs font-medium text-muted-foreground">System Events</p>
          </div>

        </div>

        {/* Main Layout */}

        <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_290px]">

          <div className="min-w-0 space-y-4">

            {/* Task Input */}

            <div className="rounded-xl border border-border bg-card p-4 shadow-sm md:p-5">

              <div className="mb-4">
                <SectionTitle
                  icon={MessageSquare}
                  title="Give Your Agents a Task"
                  subtitle="Describe the task you want your AI workforce to execute."
                />
              </div>

              <div className="flex flex-col gap-3 sm:flex-row">

                <textarea
                  value={task}
                  onChange={(e) => setTask(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault()
                      runWorkflow()
                    }
                  }}
                  disabled={running}
                  placeholder="Example: Analyze employees and find the best team for a new project..."
                  rows={2}
                  className="min-h-[64px] flex-1 resize-none rounded-lg border border-border bg-muted px-4 py-3 text-sm text-foreground outline-none transition placeholder:text-muted-foreground focus:border-indigo-400 focus:bg-background focus:ring-4 focus:ring-indigo-50 disabled:opacity-50"
                />

                <button
                  onClick={runWorkflow}
                  disabled={!task.trim() || running}
                  className="flex min-h-[64px] items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-indigo-600 to-violet-600 px-5 text-sm font-bold text-white shadow-lg shadow-indigo-200 transition hover:-translate-y-0.5 hover:from-indigo-700 hover:to-violet-700 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:translate-y-0"
                >
                  {running ? (
                    <>
                      <Loader2 size={18} className="animate-spin" />
                      Running
                    </>
                  ) : (
                    <>
                      <Play size={17} fill="currentColor" />
                      Run Workflow
                    </>
                  )}
                </button>

              </div>

              <p className="mt-3 text-[11px] text-muted-foreground">
                Press Enter to run your task. Use Shift + Enter for a new line.
              </p>

            </div>

            {/* Visual Workflow */}

            <div className="overflow-hidden rounded-xl border border-border bg-card shadow-sm">

              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-4 md:px-5">

                <SectionTitle
                  icon={Workflow}
                  title="Visual Agent Network"
                  subtitle="Watch your agents collaborate in real time."
                  color="violet"
                />

                <div className="flex items-center gap-2 rounded-lg bg-muted px-3 py-2">
                  <span className="h-2 w-2 rounded-full bg-emerald-500/100" />
                  <span className="text-[10px] font-bold text-muted-foreground">
                    {running ? "EXECUTING" : completed ? "COMPLETED" : "READY"}
                  </span>
                </div>

              </div>

              <div className="h-[500px] w-full bg-background">

                <ReactFlow
                  nodes={nodes}
                  edges={edges}
                  onNodesChange={onNodesChange}
                  onEdgesChange={onEdgesChange}
                  onConnect={onConnect}
                  nodeTypes={nodeTypes}
                  fitView
                  fitViewOptions={{ padding: 0.2 }}
                  minZoom={0.35}
                  maxZoom={1.25}
                  proOptions={{ hideAttribution: true }}
                >
                  <Background
                    color="var(--border)"
                    gap={20}
                    size={1}
                  />
                </ReactFlow>

              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border px-4 py-2.5">
                <div className="flex flex-wrap items-center gap-4">
                  <span className="flex items-center gap-1.5 text-[10px] font-medium text-muted-foreground">
                    <span className="h-2 w-2 rounded-full bg-slate-400" />
                    Waiting
                  </span>
                  <span className="flex items-center gap-1.5 text-[10px] font-medium text-muted-foreground">
                    <span className="h-2 w-2 rounded-full bg-indigo-500/100" />
                    Running
                  </span>
                  <span className="flex items-center gap-1.5 text-[10px] font-medium text-muted-foreground">
                    <span className="h-2 w-2 rounded-full bg-emerald-500/100" />
                    Completed
                  </span>
                </div>

                <span className="text-[10px] text-muted-foreground">
                  {nodes.length} connected agents
                </span>
              </div>

            </div>

            {/* Agent Communication */}

            <div className="rounded-xl border border-border bg-card p-4 shadow-sm md:p-5">

              <div className="mb-4">
                <SectionTitle
                  icon={Bot}
                  title="Agent Communication"
                  subtitle="Messages between you and your AI supervisor."
                  color="violet"
                />
              </div>

              <div className="max-h-[320px] space-y-3 overflow-y-auto pr-2">

                {messages.map((message, index) => (
                  <div
                    key={index}
                    className={`flex gap-3 ${
                      message.role === "user" ? "flex-row-reverse" : ""
                    }`}
                  >

                    <div
                      className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                        message.role === "user"
                          ? "bg-indigo-500/15 dark:text-indigo-300 text-indigo-500"
                          : "bg-violet-500/15 dark:text-violet-300 text-violet-500"
                      }`}
                    >
                      {message.role === "user" ? (
                        <Users size={18} />
                      ) : (
                        <Bot size={18} />
                      )}
                    </div>

                    <div
                      className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-6 ${
                        message.role === "user"
                          ? "bg-indigo-600 text-white"
                          : "border border-border bg-muted text-muted-foreground"
                      }`}
                    >
                      {message.text}
                    </div>

                  </div>
                ))}

              </div>

            </div>

          </div>

          {/* Right Sidebar */}

          <div className="space-y-4">

            {/* Live Status */}

            <div className="rounded-xl border border-border bg-card p-4 shadow-sm">

              <div className="mb-4">
                <SectionTitle
                  icon={Activity}
                  title="Live Status"
                  subtitle="Current workflow information."
                  color="indigo"
                />
              </div>

              <div className="space-y-4">

                <div>
                  <p className="text-xs font-medium text-muted-foreground">
                    Active Agent
                  </p>
                  <p className="mt-1 text-sm font-bold text-indigo-500">
                    {activeAgent}
                  </p>
                </div>

                <div className="h-px bg-muted" />

                <div>
                  <p className="text-xs font-medium text-muted-foreground">
                    Total Agents
                  </p>
                  <p className="mt-1 text-2xl font-extrabold text-foreground">
                    5
                  </p>
                </div>

                <div className="h-px bg-muted" />

                <div>
                  <p className="text-xs font-medium text-muted-foreground">
                    Workflow Status
                  </p>
                  <p className="mt-1 text-sm font-bold text-foreground">
                    {running
                      ? "Processing..."
                      : completed
                        ? "Successfully Completed"
                        : "Waiting for task"}
                  </p>
                </div>

              </div>

            </div>

            {/* Agent Overview */}

            <div className="rounded-xl border border-border bg-card p-4 shadow-sm">

              <div className="mb-4">
                <SectionTitle
                  icon={Zap}
                  title="Agent Overview"
                  subtitle="Monitor individual agents."
                  color="amber"
                />
              </div>

              <div className="space-y-4">

                {initialNodes.map((agent) => {
                  const currentNode = nodes.find(
                    (node) => node.id === agent.id
                  )

                  const Icon = iconMap[agent.data.icon]
                  const status = currentNode?.data.status || "idle"

                  return (
                    <div
                      key={agent.id}
                      className="flex items-center gap-3"
                    >

                      <div
                        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg"
                        style={{
                          backgroundColor: `${agent.data.color}15`
                        }}
                      >
                        <Icon
                          size={18}
                          style={{ color: agent.data.color }}
                        />
                      </div>

                      <div className="min-w-0 flex-1">
                        <p className="truncate text-xs font-bold text-foreground">
                          {agent.data.label}
                        </p>

                        <p className="mt-1 text-[10px] font-medium text-muted-foreground">
                          {status === "running"
                            ? "Processing"
                            : status === "completed"
                              ? "Completed"
                              : "Waiting"}
                        </p>
                      </div>

                      {status === "running" ? (
                        <Loader2
                          size={16}
                          className="animate-spin text-indigo-500"
                        />
                      ) : status === "completed" ? (
                        <CheckCircle2
                          size={16}
                          className="text-emerald-500"
                        />
                      ) : (
                        <Circle
                          size={15}
                          className="text-muted-foreground"
                        />
                      )}

                    </div>
                  )
                })}

              </div>

            </div>

            {/* Agent Logs */}

            <div className="rounded-xl border border-border bg-card p-4 shadow-sm">

              <div className="mb-4">
                <SectionTitle
                  icon={Terminal}
                  title="Agent Logs"
                  subtitle="Recent system activities."
                  color="emerald"
                />
              </div>

              <div className="max-h-[260px] space-y-2.5 overflow-y-auto">

                {logs.map((log, index) => (
                  <div
                    key={index}
                    className="flex gap-2.5 text-[11px] leading-5"
                  >
                    <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-indigo-400" />
                    <span className="break-words text-muted-foreground">
                      {log}
                    </span>
                  </div>
                ))}

              </div>

            </div>

            {/* Final Output */}

            {finalAnswer && (
              <div className="rounded-xl border border-emerald-500/30 bg-card p-4 shadow-sm">

                <div className="mb-4">
                  <SectionTitle
                    icon={BrainCircuit}
                    title="Final Boss Output"
                    subtitle="Combined agent results."
                    color="emerald"
                  />
                </div>

                <div className="rounded-lg bg-emerald-500/10 p-3">
                  <p className="whitespace-pre-wrap text-[11px] leading-5 text-muted-foreground">
                    {finalAnswer}
                  </p>
                </div>

              </div>
            )}

          </div>

        </div>

        {/* Footer Note */}

        <div className="flex flex-col items-center justify-between gap-2 border-t border-border pt-4 sm:flex-row">
          <div className="flex items-center gap-2 text-xs font-semibold text-muted-foreground">
            <Sparkles size={14} className="text-indigo-500" />
            Agentix AI Intelligence Platform
          </div>

          <p className="text-[11px] text-muted-foreground">
            Intelligent Workforce. Autonomous Future.
          </p>
        </div>

      </div>
    </div>
  )
}

export default AgentsPage
