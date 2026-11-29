const box = "h-full w-full"

function GmailLogo() {
  return (
    <svg viewBox="0 0 40 40" className={box} aria-label="Gmail" role="img">
      <rect x="4" y="8" width="32" height="24" rx="3" fill="#fff" />
      <path d="M8 10h24v20H8z" fill="#fff" />
      <path d="M8 13v17h6V18l6 5 6-5v12h6V13l-6 5-6-5-6 5z" fill="#EA4335" />
      <path d="M8 13l12 10L32 13v17h-6V18l-6 5-6-5v12H8z" fill="#C5221F" opacity=".28" />
      <path d="M8 30V13l6 5v12zm24 0V13l-6 5v12z" fill="#4285F4" />
      <path d="M8 13l6 5 6-5 6 5 6-5v17H8z" fill="none" stroke="#F2F2F2" strokeWidth="1" />
    </svg>
  )
}

function CalendarLogo() {
  return (
    <svg viewBox="0 0 40 40" className={box} role="img" aria-label="Google Calendar">
      <rect x="8" y="7" width="24" height="26" rx="3" fill="#fff" />
      <path d="M8 7h24v7H8z" fill="#4285F4" />
      <rect x="12" y="4" width="3" height="8" rx="1.5" fill="#34A853" />
      <rect x="25" y="4" width="3" height="8" rx="1.5" fill="#EA4335" />
      <path d="M12 18h16v11H12z" fill="#FBBC04" />
      <path d="M20 18h8v11h-8z" fill="#34A853" />
    </svg>
  )
}

function DriveLogo() {
  return (
    <svg viewBox="0 0 40 40" className={box} role="img" aria-label="Google Drive">
      <path d="M15 6h10l10 17H25z" fill="#FFC107" />
      <path d="M15 6 5 23l5 9 15-26z" fill="#1EA362" />
      <path d="M5 23h30l-5 9H10z" fill="#4285F4" />
    </svg>
  )
}

function DocsLogo() {
  return (
    <svg viewBox="0 0 40 40" className={box} role="img" aria-label="Google Docs">
      <path d="M10 5h14l7 7v23H10z" fill="#fff" />
      <path d="M24 5v8h7z" fill="#93C5FD" />
      <path d="M14 19h13M14 23h13M14 27h10M14 31h8" stroke="#4285F4" strokeWidth="2" strokeLinecap="round" />
    </svg>
  )
}

function SheetsLogo() {
  return (
    <svg viewBox="0 0 40 40" className={box} role="img" aria-label="Google Sheets">
      <path d="M10 5h14l7 7v23H10z" fill="#34A853" />
      <path d="M24 5v8h7z" fill="#81C995" />
      <path d="M14 18h13v13H14z" fill="#fff" />
      <path d="M14 22h13M14 27h13M18 18v13M23 18v13" stroke="#34A853" strokeWidth="1.2" />
    </svg>
  )
}

function TrelloLogo() {
  return (
    <svg viewBox="0 0 40 40" className={box} role="img" aria-label="Trello">
      <rect x="5" y="5" width="30" height="30" rx="5" fill="#0079BF" />
      <rect x="9" y="10" width="9" height="20" rx="2" fill="#fff" />
      <rect x="22" y="10" width="9" height="13" rx="2" fill="#fff" />
    </svg>
  )
}

function GitHubLogo() {
  return (
    <svg viewBox="0 0 40 40" className={box} role="img" aria-label="GitHub">
      <circle cx="20" cy="20" r="16" fill="#181717" />
      <path d="M20 9c-7 0-12 5.3-12 11.8 0 5.2 3.4 9.6 8.1 11.2.6.1.8-.3.8-.6v-2.3c-3.3.7-4-1.4-4-1.4-.5-1.3-1.3-1.7-1.3-1.7-1.1-.7.1-.7.1-.7 1.2.1 1.8 1.2 1.8 1.2 1.1 1.8 2.8 1.3 3.5 1 .1-.8.4-1.3.8-1.6-2.6-.3-5.4-1.3-5.4-5.8 0-1.3.5-2.3 1.2-3.1-.1-.3-.5-1.6.1-3.1 0 0 1-.3 3.3 1.2a11.3 11.3 0 0 1 6 0c2.3-1.5 3.3-1.2 3.3-1.2.6 1.5.2 2.8.1 3.1.8.8 1.2 1.8 1.2 3.1 0 4.5-2.8 5.5-5.4 5.8.4.4.8 1.1.8 2.2v3.2c0 .3.2.7.8.6A12 12 0 0 0 32 20.8C32 14.3 27 9 20 9z" fill="#fff" />
    </svg>
  )
}

function NotionLogo() {
  return (
    <svg viewBox="0 0 40 40" className={box} role="img" aria-label="Notion">
      <rect x="6" y="5" width="28" height="30" rx="2" fill="#fff" stroke="#111" strokeWidth="2" />
      <path d="M12 11h16v18H12z" fill="#fff" stroke="#111" strokeWidth="1.5" />
      <path d="M15 27V15l2-.4 7 9V15h2v12h-2l-7-9v9z" fill="#111" />
    </svg>
  )
}

function DiscordLogo() {
  return (
    <svg viewBox="0 0 40 40" className={box} role="img" aria-label="Discord">
      <rect x="4" y="7" width="32" height="26" rx="9" fill="#5865F2" />
      <path d="M14 16c1.8-1 3.8-1.5 6-1.5s4.2.5 6 1.5M14 24c1.8 1.2 3.8 1.8 6 1.8s4.2-.6 6-1.8" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" />
      <circle cx="16" cy="21" r="1.8" fill="#fff" />
      <circle cx="24" cy="21" r="1.8" fill="#fff" />
    </svg>
  )
}

const logos = {
  gmail: GmailLogo,
  google_calendar: CalendarLogo,
  google_drive: DriveLogo,
  google_docs: DocsLogo,
  google_sheets: SheetsLogo,
  trello: TrelloLogo,
  github: GitHubLogo,
  notion: NotionLogo,
  discord: DiscordLogo,
}

export function ProviderLogo({ providerId, size = "md" }) {
  const Logo = logos[providerId] || GmailLogo
  const sizeClass = size === "lg" ? "h-14 w-14 rounded-2xl" : "h-11 w-11 rounded-xl"
  return (
    <div className={`${sizeClass} shrink-0 overflow-hidden bg-white p-1.5 shadow-sm ring-1 ring-black/5 dark:ring-white/10`}>
      <Logo />
    </div>
  )
}
