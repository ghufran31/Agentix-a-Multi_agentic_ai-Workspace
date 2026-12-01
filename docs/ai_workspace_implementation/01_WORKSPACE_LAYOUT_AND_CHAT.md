# Workspace layout and Supervisor chat

The protected `/agents` route opens the Living AI Workspace. Its header links
back to `/dashboard` and uses the existing active company, theme, account,
profile and sign-out controls. The Manual Workspace keeps its own layout.

| Component | Responsibility |
| --- | --- |
| `Workspace.jsx` | Navigation, history, Supervisor Chat, office and activity panel, and composer |
| `WorkspaceMarkdown.jsx` | React-rendered headings, lists, links, emphasis, inline code, fenced code and tables |
| `workspace.css` | Responsive layout, light and dark surfaces, and keyboard focus styling |

The desktop workspace has a compact conversation sidebar, full-height chat,
and a right column with the office above the activity timeline. Resize the
right column by dragging its divider or using Left, Right, Home, and End.
Both side panels can collapse. On narrow screens, history opens as a drawer
and the right column stacks below chat. The composer stays at the bottom of
its panel while messages scroll independently. Enter sends and Shift+Enter
adds a line. The office camera fits the full scene when its viewport changes,
including in fullscreen. Selecting an agent in the timeline highlights the
corresponding character.

The workspace saves demo transcripts for the current user and active company.
Reloading, switching companies, or leaving the workspace stops the active
demo. Saved messages remain available in [conversation history](07_CONVERSATION_PERSISTENCE.md).
The demo badge and Supervisor message label identify simulated results.
Attachments and voice input are visibly disabled. The Markdown renderer
does not inject raw HTML and makes only HTTP(S) links clickable. It supports the
formatting used by the demonstration and is not a full CommonMark parser.

See [frontend verification](04_FRONTEND_VERIFICATION.md) for check results.
