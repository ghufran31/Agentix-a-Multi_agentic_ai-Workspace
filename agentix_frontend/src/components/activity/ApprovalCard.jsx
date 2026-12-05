import { Check, ChevronDown, LoaderCircle, ShieldCheck, TriangleAlert, X } from "lucide-react"
import { approvalLabel, approvalPresentation, approvalStatuses } from "./approvalPresentation.js"
import "./approvalCard.css"

function ReviewValue({ value }) {
  if (Array.isArray(value)) return value.length
    ? <ul className="aaw-review-list">{value.map((item, index) => <li key={index}><ReviewValue value={item} /></li>)}</ul>
    : "None"
  if (value && typeof value === "object") return <ReviewFields fields={Object.entries(value)} />
  if (typeof value === "boolean") return value ? "Yes" : "No"
  return value == null || value === "" ? "Not specified" : String(value)
}

function ReviewFields({ fields }) {
  return <dl className="aaw-review-fields">{fields.map(([key, value]) =>
    <div key={key}><dt>{approvalLabel(key)}</dt><dd><ReviewValue value={value} /></dd></div>,
  )}</dl>
}

export function ApprovalCard({ approval, agentId, onApproval, demo, approvalBusy, approvalSubmission }) {
  const pending = approval.status === "pending" || approval.status === "requested"
  const submitting = approvalSubmission?.id === approval.id && approvalSubmission.decision
  const { title, agent, warning, destructive, fields } = approvalPresentation(approval, agentId)
  const status = approvalStatuses[approval.status] ?? "Request closed"
  const StatusIcon = approval.status === "approved" ? Check : approval.status === "rejected" ? X : ShieldCheck

  return <section className="aaw-approval" data-status={approval.status} aria-label={demo ? "Simulated approval" : "Approval review"}>
    <header className="aaw-review-header">
      <span className="aaw-review-icon"><StatusIcon size={19} aria-hidden="true" /></span>
      <div>
        <p>{demo ? "Simulated approval" : pending ? "Approval required" : "Approval review"}</p>
        <h3>{title}</h3>
        <span>{agent}</span>
      </div>
      {!pending && <span className="aaw-review-status" role="status">{status}</span>}
    </header>
    {(warning || destructive) && <p className="aaw-review-warning">
      <TriangleAlert size={16} aria-hidden="true" /> {warning || "This action changes or removes existing records."}
    </p>}
    {fields.length > 0 && <ReviewFields fields={fields} />}
    {approval.details != null && <details className="aaw-review-technical">
      <summary><ChevronDown size={14} aria-hidden="true" /> Technical details</summary>
      <pre>{JSON.stringify(approval.details, null, 2)}</pre>
    </details>}
    {pending && <div className="aaw-approval-actions" aria-busy={Boolean(submitting)}>
      {[["rejected", "Reject", X], ["approved", "Approve", Check]].map(([decision, label, Icon]) => (
        <button key={decision} type="button" data-decision={decision} disabled={approvalBusy || Boolean(submitting)}
          onClick={() => onApproval(approval.id, decision)}>
          {submitting === decision ? <LoaderCircle className="aaw-review-spinner" size={16} aria-hidden="true" /> : <Icon size={16} aria-hidden="true" />}
          {submitting === decision ? (decision === "approved" ? "Approving…" : "Rejecting…") : label}
        </button>
      ))}
    </div>}
  </section>
}
