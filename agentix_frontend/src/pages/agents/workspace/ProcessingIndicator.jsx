import { useEffect, useState } from "react"
import { Check, Circle, Clock3, Sparkles } from "lucide-react"
import { extendedProcessingNote, processingClock, processingView } from "./processingView.js"
import "./processingIndicator.css"

export function MessageSkeleton() {
  return (
    <div className="aw-processing-skeleton" role="status" aria-label="Loading conversation history">
      <span aria-hidden="true" /><span aria-hidden="true" /><span aria-hidden="true" />
    </div>
  )
}

export function ProcessingIndicator({ run, connected, demo }) {
  const [elapsed, setElapsed] = useState(null)
  const view = processingView(run, { connected, demo })
  const { id, startedAt } = run
  useEffect(() => {
    const clock = processingClock(startedAt, Date.now(), performance.now())
    const tick = () => setElapsed({ id, startedAt, seconds: clock(performance.now()) })
    const initial = window.setTimeout(tick, 0)
    const interval = window.setInterval(tick, 1000)
    return () => {
      window.clearTimeout(initial)
      window.clearInterval(interval)
    }
  }, [id, startedAt])

  const seconds = elapsed && elapsed.id === id && elapsed.startedAt === startedAt ? elapsed.seconds : 0
  const clock = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`
  const note = extendedProcessingNote(view, seconds)

  return (
    <section className="aw-processing" data-state={view.state} data-animated={view.animated} aria-label="Workflow status">
      <div className="aw-processing-header">
        <span className="aw-processing-orb" aria-hidden="true"><Sparkles size={19} strokeWidth={1.7} /></span>
        <div className="aw-processing-copy" role="status" aria-atomic="true">
          <h3>{view.title}{demo && <span className="aw-processing-demo">Demo</span>}</h3>
          {(note || view.detail) && <p>{note || view.detail}</p>}
          {view.state === "execution" && view.activeAgents.length > 0 && (
            <p>{view.activeAgents.join(" · ")}</p>
          )}
        </div>
        {clock && <span className="aw-processing-clock" aria-live="off" title="Elapsed time">
          <Clock3 size={13} aria-hidden="true" />
          <time dateTime={`PT${seconds}S`} aria-label={`${seconds} ${seconds === 1 ? "second" : "seconds"} elapsed`}>{clock}</time>
        </span>}
      </div>
      {view.animated && <div className="aw-processing-track" role="progressbar" aria-label={view.title}><span /></div>}
      <ol className="aw-processing-steps" aria-label="Workflow timeline">
        {view.steps.map(step => (
          <li key={step.label} data-step={step.state} aria-current={["current", "paused"].includes(step.state) ? "step" : undefined}>
            <span className="aw-processing-node" aria-hidden="true">
              {step.state === "done" ? <Check size={11} /> : <Circle size={7} fill="currentColor" />}
            </span>
            <span>{step.label}</span>
          </li>
        ))}
      </ol>
    </section>
  )
}
