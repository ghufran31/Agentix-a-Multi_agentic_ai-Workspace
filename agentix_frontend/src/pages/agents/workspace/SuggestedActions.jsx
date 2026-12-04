import { ArrowRight, ListChecks, RotateCcw } from "lucide-react"
import "./suggestedActions.css"

export function SuggestedActions({ suggestions, canRetry, onSubmit, onReview, onRetry }) {
  const retryAvailable = canRetry && onRetry
  if (!suggestions.length && !retryAvailable) return null
  return (
    <div className="aw-prompts aw-suggested-actions" role="group" aria-label="Next actions">
      {retryAvailable && <button type="button" onClick={() => void onRetry()}>
        <RotateCcw size={14} aria-hidden="true" /> Retry failed steps
      </button>}
      {suggestions.map(action => (
        <button type="button" key={action.prompt ?? action.kind}
          onClick={() => action.kind === "inspect" ? onReview() : void onSubmit(action.prompt)}>
          {action.label}
          {action.approval_required && <span className="aw-action-approval">Approval required</span>}
          {action.kind === "inspect" ? <ListChecks size={14} aria-hidden="true" /> : <ArrowRight size={13} aria-hidden="true" />}
        </button>
      ))}
    </div>
  )
}
