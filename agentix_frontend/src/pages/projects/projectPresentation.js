import { formatDate } from "@/lib/utils"

export function readable(value) {
  return value ? value.replaceAll("_", " ") : "Not set"
}

export function displayDate(value) {
  if (!value) return "Not set"
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return formatDate(value)
  // Render a date-only field as a calendar date in any browser time zone.
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeZone: "UTC" })
    .format(new Date(`${value}T00:00:00Z`))
}
