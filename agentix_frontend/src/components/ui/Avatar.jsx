import { cn } from "@/lib/utils"

function Avatar({ firstName, lastName, username, className }) {
  // Double protection
  const fn = String(firstName || "")
  const ln = String(lastName || "")
  const un = String(username || "")

  let initials = "??"
  if (fn.length > 0 && ln.length > 0) {
    initials = `${fn.charAt(0)}${ln.charAt(0)}`.toUpperCase()
  } else if (fn.length > 0) {
    initials = fn.slice(0, 2).toUpperCase()
  } else if (un.length > 0) {
    initials = un.slice(0, 2).toUpperCase()
  }

  return (
    <div
      className={cn(
        "relative flex h-9 w-9 shrink-0 overflow-hidden rounded-full",
        "bg-indigo-100 text-indigo-700 dark:bg-indigo-900/40 dark:text-indigo-300",
        "items-center justify-center text-xs font-semibold",
        className
      )}
    >
      {initials}
    </div>
  )
}

export { Avatar }