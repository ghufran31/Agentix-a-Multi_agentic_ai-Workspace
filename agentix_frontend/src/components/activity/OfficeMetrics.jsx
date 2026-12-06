import { Activity, Layers3, Users } from "lucide-react"
import { isLiveActive } from "../../pages/agents/workspace/liveExecution.js"
import { resultKinds } from "../../pages/agents/workspace/richResults.js"
import "./officeMetrics.css"

const capabilityCount = Object.keys(resultKinds).length

export function OfficeMetrics({ agents, run, demo, ready }) {
  const specialists = agents.filter(agent => agent.id !== "supervisor")
  const available = specialists.filter(agent => !agent.future).length
  const workflows = demo || ready ? Number(!demo && isLiveActive(run)) : "—"
  const metrics = [
    { label: "Available specialists", value: `${available}/${specialists.length}`, icon: Users },
    { label: "Registered capabilities", value: capabilityCount, icon: Layers3 },
    { label: "Live workflows", value: workflows, detail: "This conversation", icon: Activity },
  ]
  return <dl className="aw-office-metrics" aria-label="Living AI Office metrics">
    {metrics.map(({ label, value, detail, icon: Icon }) => (
      <div key={label}>
        <dt><Icon size={14} aria-hidden="true" />{label}</dt>
        <dd>{value}{detail && <span>{detail}</span>}</dd>
      </div>
    ))}
  </dl>
}
