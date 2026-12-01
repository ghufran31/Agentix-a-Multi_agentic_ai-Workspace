export const muted = "text-sm text-neutral-600 dark:text-neutral-400"
export const surface = "min-w-0 rounded-3xl border border-neutral-200/80 bg-white p-5 shadow-sm dark:border-white/10 dark:bg-neutral-900 sm:p-6"

export function humanize(key) {
  return key ? key.replace(/[_-]/g, " ").replace(/^./, (letter) => letter.toUpperCase()) : "Unknown"
}
