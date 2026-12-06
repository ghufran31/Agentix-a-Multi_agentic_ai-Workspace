import { ArrowUpRight, BookOpen, ChevronDown, FileText, Mail } from "lucide-react"
import { readable, safeSourceUrl } from "./richResults.js"
import { WorkspaceMarkdown } from "./WorkspaceMarkdown"
import "./evidenceShowcase.css"

const sourceHeading = /\r?\n### Sources\s*\r?\n/g
const numberedLink = /^\s*(\d+)\.\s+\[([^\]\n]+)\]\(([^\s)]+)\)\s*$/

function researchSections(markdown) {
  // The backend ends verified research reports with this numbered source block.
  const heading = [...markdown.matchAll(sourceHeading)].at(-1)
  if (!heading) return { report: markdown, sources: [] }
  const lines = markdown.slice(heading.index + heading[0].length).trim().split(/\r?\n/)
  const links = lines.map(line => line.match(numberedLink))
  if (links.some(link => !link)) return { report: markdown, sources: [] }
  return {
    report: markdown.slice(0, heading.index),
    sources: links.map(([, index, title, url]) => ({ index, title, url })),
  }
}

function SourceCards({ sources }) {
  if (!sources.length) return null
  return <section className="aw-evidence-sources" aria-label="Web sources">
    <h5><BookOpen size={15} aria-hidden="true" /> Sources</h5>
    <ol>{sources.map((source, position) => {
      const url = safeSourceUrl(source.url)
      const hostname = url ? new URL(url).hostname : ""
      return <li key={`${source.index ?? position}-${source.title ?? ""}`}>
        {url ? <a className="aw-evidence-source" href={url} target="_blank" rel="noreferrer">
          <span className="aw-evidence-index">{source.index ?? position + 1}</span>
          <span className="aw-evidence-label"><strong>{source.title || hostname}</strong><small>{hostname}</small></span>
          <ArrowUpRight size={15} aria-hidden="true" />
        </a> : source.title ? <div className="aw-evidence-source"><strong>{source.title}</strong></div> : null}
      </li>
    })}</ol>
  </section>
}

function DocumentCitations({ citations }) {
  if (!citations.length) return null
  return <section className="aw-evidence-sources" aria-label="Document citations">
    <h5><FileText size={15} aria-hidden="true" /> Document citations</h5>
    <ul>{citations.map((reference, index) => <li className="aw-evidence-document" key={index}>
      {reference.quote ? <details>
        <summary><CitationHeading reference={reference} /><ChevronDown size={15} aria-hidden="true" /></summary>
        <blockquote>{reference.quote}</blockquote>
      </details> : <CitationHeading reference={reference} />}
    </li>)}</ul>
  </section>
}

function CitationHeading({ reference }) {
  return <span className="aw-evidence-label">
    <strong>{reference.title || "Cited document"}</strong>
    {reference.page != null && <small>Page {reference.page}</small>}
  </span>
}

function MailPreview({ view }) {
  const { rows = [], fields = [], text } = view
  const facts = rows.length ? fields.filter(([key]) => key !== "subject") : fields
  if (!rows.length && !facts.length && !text) return <p>Open Agent Activity for details.</p>
  return <>
    {rows.length > 0 && <ol className="aw-evidence-mail" aria-label="Email previews">
      {rows.map((mail, index) => <li key={index}>
        <span className="aw-evidence-mail-icon"><Mail size={16} aria-hidden="true" /></span>
        <span className="aw-evidence-label"><strong>{mail.subject || "No subject"}</strong>
          {mail.sender && <small>{mail.sender}</small>}
        </span>
      </li>)}
    </ol>}
    {text && <details className="aw-evidence-draft" open>
      <summary><Mail size={15} aria-hidden="true" /> Draft body <ChevronDown size={14} aria-hidden="true" /></summary>
      <p>{text}</p>
    </details>}
    {facts.length > 0 && <dl className="aw-result-facts">{facts.map(([key, value]) =>
      <div key={key}><dt>{readable(key)}</dt><dd>{typeof value === "boolean" ? (value ? "Yes" : "No") : value}</dd></div>
    )}</dl>}
  </>
}

export function EvidenceShowcase({ view }) {
  if (view.kind === "mail") return <MailPreview view={view} />
  const { report, sources } = view.researchMarkdown
    ? researchSections(view.researchMarkdown)
    : { report: view.text, sources: view.sources ?? [] }
  const findings = view.findings ?? []
  const citations = view.citations ?? []
  return <div className="aw-evidence-showcase">
    {report && <div className="aw-evidence-report">
      {view.researchMarkdown ? <WorkspaceMarkdown content={report} /> : <p>{report}</p>}
    </div>}
    {!view.researchMarkdown && findings.length > 0 && <ul className="aw-result-bullets">{findings.map((item, index) =>
      <li key={index}>{item}</li>
    )}</ul>}
    <SourceCards sources={sources} />
    <DocumentCitations citations={citations} />
    {!report && !findings.length && !sources.length && !citations.length && <p>Open Agent Activity for details.</p>}
  </div>
}
