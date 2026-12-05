import { useLayoutEffect, useRef } from "react"
import { ArrowDown, ArrowUp, Sparkles, Square } from "lucide-react"
import { isComposerSendKey, submitComposerDraft } from "./composerSubmission.js"
import "./chatComposer.css"

export function ChatComposer({
  draft, onDraftChange, onSend, onAccepted, onStop, cancelLabel,
  enabled, running, busy, onLatest, copyStatus,
}) {
  const editor = useRef(null)
  const sizingText = useRef(null)
  const sending = useRef(false)

  useLayoutEffect(() => {
    const input = editor.current
    const measure = sizingText.current
    const adjust = () => input.style.setProperty("height", `${measure.offsetHeight}px`)
    adjust()
    const observer = new ResizeObserver(adjust)
    observer.observe(measure)
    return () => observer.disconnect()
  }, [])

  const canSend = enabled && !busy && !running
  return (
    <div className="aw-composer-area">
      <form className="aw-composer" aria-label="Message composer" onSubmit={(event) => {
        event.preventDefault()
        void submitComposerDraft(sending, { draft, enabled: canSend, onSend, onAccepted })
      }}>
        <div className="aw-composer-main">
          <span className="aw-composer-mark" aria-hidden="true"><Sparkles size={17} strokeWidth={1.65} /></span>
          <div className="aw-composer-field">
            <div ref={sizingText} className="aw-composer-measure" aria-hidden="true">{draft}{"\u200b"}</div>
            <textarea ref={editor} aria-label="Message the Supervisor" placeholder="Message the Supervisor…"
              rows={1} maxLength={4000} value={draft} onChange={(event) => onDraftChange(event.target.value)}
              onKeyDown={(event) => {
                if (!isComposerSendKey(event)) return
                event.preventDefault()
                if (!event.repeat) event.currentTarget.form?.requestSubmit()
              }} />
          </div>
          {onStop ? <button key="cancel" className="aw-composer-submit" data-action="cancel" type="button"
            disabled={busy || !enabled} onClick={(event) => {
              event.preventDefault()
              onStop()
            }} aria-label={cancelLabel} title={cancelLabel}>
            <Square size={13} fill="currentColor" aria-hidden="true" />
          </button> : !running && <button key="send" className="aw-composer-submit" type="submit"
            disabled={!canSend || !draft.trim()} aria-label="Send message" title="Send message">
            <ArrowUp size={21} strokeWidth={2.35} aria-hidden="true" />
          </button>}
        </div>
        <div className="aw-composer-footer">
          <div className="aw-composer-hint"><kbd>Enter</kbd> to send <span aria-hidden="true">·</span> <kbd>Shift + Enter</kbd> for a new line</div>
          {onLatest && <button className="aw-composer-latest" type="button" onClick={onLatest}
            aria-label="Scroll to latest message" title="Scroll to latest message">
            <ArrowDown size={14} aria-hidden="true" />
          </button>}
        </div>
      </form>
      <p className="aw-copy-status" role="status">{copyStatus}</p>
    </div>
  )
}
