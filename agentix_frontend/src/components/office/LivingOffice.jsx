import { Component, lazy, Suspense, useEffect, useRef, useState } from "react"
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Expand, Minimize, Minus, Plus, RotateCcw, Settings2 } from "lucide-react"
import { Vector3 } from "three"
import { latestTask, officeAgentStatus, officeRoster, statusColor, statusLabel } from "./officeState"
import { resetOfficeCamera } from "./officeCamera"
import "./livingOffice.css"

const OfficeScene = lazy(() => import("./OfficeScene"))
const ROOM_LABELS = [
  { id: "cabin", position: [-7.2, 0.08, -1.69], text: "Supervisor cabin" },
  { id: "meeting", position: [-7.25, 0.08, 5.46], text: "Meeting room" },
  { id: "coffee", position: [7.5, 0.08, -3.57], text: "Coffee bar" },
  { id: "lounge", position: [7.5, 0.08, 3.91], text: "Lounge" },
  { id: "reserved", position: [0, 0.08, 5.91], text: "Reserved desks · future specialists" },
]

class SceneBoundary extends Component {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    return this.state.failed ? this.props.fallback : this.props.children
  }
}

function CameraButton({ label, onClick, children, pressed, disabled }) {
  return <button className="office-icon-button" type="button" aria-label={label} title={label}
    aria-pressed={pressed} disabled={disabled} onClick={onClick}>{children}</button>
}

function characterResult(task) {
  if (!task?.result) return ""
  if (typeof task.result === "string") return task.result
  if (typeof task.result.summary === "string") return task.result.summary
  return "See the activity panel for the structured result."
}

function Roster({ agents, run, selectedAgent, onSelectAgent }) {
  return (
    <div className="office-roster">
      {agents.filter(agent => !agent.future).map(agent => {
        const status = officeAgentStatus(run, agent.id)
        return (
          <button key={agent.id} type="button" onClick={() => onSelectAgent(agent.id)} aria-pressed={selectedAgent === agent.id}>
            <span className="office-status-dot" style={{ backgroundColor: statusColor(status) }} />
            <span>{agent.name}</span>
            <span className="office-roster-status">{statusLabel(status)}</span>
          </button>
        )
      })}
    </div>
  )
}

function OfficeFallback({ children, recovering = false, onRetry }) {
  return (
    <div className="office-render-fallback" data-recovering={recovering}>
      <strong role="status">{recovering ? "Reconnecting 3D graphics…" : "3D office unavailable"}</strong>
      <p>Supervisor Chat and your agent activity are still available.</p>
      <button type="button" className="office-icon-button" onClick={onRetry}>Restart 3D view</button>
      {children}
    </div>
  )
}

export function LivingOffice({ agents = [], run, selectedAgent, onSelectAgent, embedded = false, demo = true }) {
  const controls = useRef(null)
  const panel = useRef(null)
  const labelNodes = useRef(new Map())
  const [quality, setQuality] = useState("balanced")
  const [settings, setSettings] = useState(false)
  const [full, setFull] = useState(false)
  const [rotate, setRotate] = useState(false)
  const [reduced, setReduced] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches)
  const [contextLost, setContextLost] = useState(false)
  const [sceneVersion, setSceneVersion] = useState(0)
  const chosen = agents.find(agent => agent.id === selectedAgent)
  const chosenTask = latestTask(run, selectedAgent)
  const chosenStatus = chosen ? officeAgentStatus(run, chosen.id) : "idle"
  const labels = [...ROOM_LABELS, ...officeRoster(agents).filter(spot => spot.agent).map(({ agent, x, z }) => ({
    id: agent.id, position: [x, 1.68, z - 0.15], agent,
    text: agent.id === "matching" ? "Matching" : agent.name.replace(/ Agent$/i, ""),
  }))]

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)")
    const update = event => setReduced(event.matches)
    media.addEventListener("change", update)
    return () => media.removeEventListener("change", update)
  }, [])

  useEffect(() => {
    const update = () => setFull(document.fullscreenElement === panel.current)
    document.addEventListener("fullscreenchange", update)
    return () => document.removeEventListener("fullscreenchange", update)
  }, [])

  function fullscreen() {
    if (document.fullscreenElement === panel.current) {
      document.exitFullscreen().catch(() => setFull(false))
    } else if (full) {
      setFull(false)
    } else if (panel.current.requestFullscreen) {
      panel.current.requestFullscreen().catch(() => setFull(true))
    } else {
      setFull(true)
    }
  }

  function zoom(multiplier) {
    if (!controls.current) return
    const control = controls.current
    const camera = control.object
    camera.zoom = Math.max(control.minZoom, Math.min(control.maxZoom, camera.zoom * multiplier))
    camera.updateProjectionMatrix()
    control.dispatchEvent({ type: "change" })
  }

  function pan(x, z) {
    if (!controls.current) return
    const control = controls.current
    const delta = new Vector3(x, 0, z)
    control.target.add(delta)
    control.object.position.add(delta)
    control.update()
  }

  function reset() {
    if (controls.current) resetOfficeCamera(controls.current)
  }

  const roster = <Roster agents={agents} run={run} selectedAgent={selectedAgent} onSelectAgent={onSelectAgent} />

  function restartScene() {
    setContextLost(false)
    setSceneVersion(version => version + 1)
  }

  return (
    <section ref={panel} className={`living-office${full ? " office-fullscreen" : ""}`} data-embedded={embedded} aria-label="Living AI Office">
      <header className="office-header">
        <div>
          {(!embedded || full) && <h2>Living AI Office</h2>}
          <p><span className="office-status-dot office-demo-dot" /> {demo ? "Demonstration" : "Live execution"}</p>
        </div>
        <div className="office-actions">
          <CameraButton label="Office settings" onClick={() => setSettings(!settings)} pressed={settings}><Settings2 size={16} /></CameraButton>
          <CameraButton label={full ? "Exit full screen office" : "Full screen office"} onClick={fullscreen}
            pressed={full}>{full ? <Minimize size={16} /> : <Expand size={16} />}</CameraButton>
        </div>
      </header>
      {settings && <div className="office-settings">
        <label>Rendering <select value={quality} onChange={event => setQuality(event.target.value)}>
          <option value="balanced">Balanced</option><option value="efficient">Efficient</option>
        </select></label>
        <label><input type="checkbox" checked={reduced} onChange={event => setReduced(event.target.checked)} /> Reduce motion</label>
        <label><input type="checkbox" checked={rotate} onChange={event => setRotate(event.target.checked)} /> Allow camera rotation</label>
      </div>}
      <div className="office-stage">
        <SceneBoundary key={sceneVersion} fallback={<OfficeFallback onRetry={restartScene}>{roster}</OfficeFallback>}>
          <Suspense fallback={<p className="office-loading" role="status">Loading the office…</p>}>
            <OfficeScene agents={agents} run={run} selectedAgent={selectedAgent} onSelectAgent={onSelectAgent}
              motion={!reduced && !contextLost} quality={quality} rotate={rotate} controlRef={controls} labels={labels}
              labelNodes={labelNodes} onLostChange={setContextLost} />
          </Suspense>
          <div className="office-projected-labels" hidden={contextLost}>
            {labels.map(({ id, text, agent }) => {
              const status = agent && officeAgentStatus(run, id)
              return (
                <div key={id} className={agent ? "office-projected-agent" : "office-projected-room"} ref={node => {
                  if (node) labelNodes.current.set(id, node)
                  else labelNodes.current.delete(id)
                }}>
                  {agent ? <button type="button" className="office-agent-tag" aria-pressed={selectedAgent === id}
                    aria-label={`${agent.name}, ${statusLabel(status)}`} onClick={() => onSelectAgent(id)}>
                    <span style={{ backgroundColor: statusColor(status) }} />{text}
                  </button> : <span className="office-room-tag">{text}</span>}
                </div>
              )
            })}
          </div>
          {!contextLost && <div className="office-camera-actions" aria-label="Office camera controls">
            <CameraButton label="Zoom in" onClick={() => zoom(1.2)}><Plus size={15} /></CameraButton>
            <CameraButton label="Zoom out" onClick={() => zoom(1 / 1.2)}><Minus size={15} /></CameraButton>
            <CameraButton label="Pan left" onClick={() => pan(-0.65, 0)}><ArrowLeft size={15} /></CameraButton>
            <CameraButton label="Pan right" onClick={() => pan(0.65, 0)}><ArrowRight size={15} /></CameraButton>
            <CameraButton label="Pan forward" onClick={() => pan(0, -0.65)}><ArrowUp size={15} /></CameraButton>
            <CameraButton label="Pan backward" onClick={() => pan(0, 0.65)}><ArrowDown size={15} /></CameraButton>
            <CameraButton label="Reset camera" onClick={reset}><RotateCcw size={14} /></CameraButton>
          </div>}
          {contextLost && <OfficeFallback recovering onRetry={restartScene}>{roster}</OfficeFallback>}
        </SceneBoundary>
      </div>
      <details className="office-agent-roster"><summary>Agent roster</summary>{roster}</details>
      {chosen && <aside className="office-agent-details" aria-label="Selected agent">
        <div><strong>{chosen.name}</strong><button type="button" onClick={() => onSelectAgent(null)} aria-label="Close agent details">×</button></div>
        <p>{chosen.role} · {statusLabel(chosenStatus)}</p>
        {chosenTask?.title && <p>Task · {chosenTask.title}</p>}
        {chosenTask?.activity && <p>Activity · {chosenTask.activity}</p>}
        {chosenTask?.result && <p>Latest demonstration result · {characterResult(chosenTask)}</p>}
        {chosen.future && <p>Reserved for a future specialist.</p>}
      </aside>}
    </section>
  )
}
