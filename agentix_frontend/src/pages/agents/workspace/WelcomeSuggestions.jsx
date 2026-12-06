import { ArrowUpRight, FileSearch, FolderKanban, Globe2, Mail, MessageCircle, UsersRound } from "lucide-react"
import "./welcomeSuggestions.css"

const suggestions = [
  { title: "Match employees", description: "Find the right people for a project.", icon: UsersRound,
    prompt: "Find the top five employee matches for [project name] and explain the strongest matches." },
  { title: "Explore projects", description: "Review priorities and upcoming deadlines.", icon: FolderKanban,
    prompt: "List active projects with their priorities and deadlines." },
  { title: "Research the web", description: "Get a brief backed by public sources.", icon: Globe2,
    prompt: "Research accessibility best practices for web dashboards and summarize the findings with links to official sources." },
  { title: "Ask company documents", description: "Find answers in indexed files.", icon: FileSearch,
    prompt: "What do our indexed company documents say about [topic]? Cite the relevant documents and pages." },
  { title: "Review Gmail", description: "Catch up on unread messages.", icon: Mail,
    prompt: "Find the five most recent unread emails in my connected Gmail account." },
  { title: "Ask Agentix", description: "Get help thinking, writing or coding.", icon: MessageCircle,
    prompt: "Give me three practical ways to explain a technical idea to a non-technical audience." },
]

export function WelcomeSuggestions({ onSelect }) {
  return (
    <section className="aw-welcome" aria-label="New Chat welcome">
      <div className="aw-welcome-brand" role="img" aria-label="Agentix">
        <span aria-hidden="true">AGENTI</span><span className="aw-welcome-brand-x" aria-hidden="true" />
      </div>
      <h3>What would you like to do?</h3>
      <p>Ask a question or choose a prompt to edit before sending.</p>
      <div className="aw-welcome-grid" role="group" aria-label="Recommended prompts">
        {suggestions.map(({ title, description, icon: Icon, prompt }) => (
          <button className="aw-suggestion" type="button" key={title} onClick={() => onSelect(prompt)}>
            <span className="aw-suggestion-icon"><Icon size={17} strokeWidth={1.7} aria-hidden="true" /></span>
            <ArrowUpRight className="aw-suggestion-arrow" size={14} aria-hidden="true" />
            <span className="aw-suggestion-title">{title}</span>
            <span className="aw-suggestion-description">{description}</span>
          </button>
        ))}
      </div>
    </section>
  )
}
