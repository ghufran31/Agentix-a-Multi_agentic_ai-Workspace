import { clsx } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs) {
  return twMerge(clsx(inputs))
}

export function formatDate(date) {
  if (!date) return "—"
  try {
    return new Date(date).toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
    })
  } catch {
    return "—"
  }
}

export function formatDateTime(date) {
  if (!date) return "—"
  try {
    return new Date(date).toLocaleString("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    })
  } catch {
    return "—"
  }
}

export function formatDecimal(value) {
  if (value === null || value === undefined) return "—"
  return String(value)
}

export function getInitials(firstName, lastName, username) {
  // Strict check taake crash na ho
  try {
    const fn = (typeof firstName === "string") ? firstName : ""
    const ln = (typeof lastName === "string") ? lastName : ""
    const un = (typeof username === "string") ? username : ""

    if (fn.length > 0 && ln.length > 0) {
      return `${fn.charAt(0)}${ln.charAt(0)}`.toUpperCase()
    }
    if (fn.length > 0) {
      return fn.slice(0, 2).toUpperCase()
    }
    if (un.length > 0) {
      return un.slice(0, 2).toUpperCase()
    }
    return "??"
  } catch (e) {
    return "??"
  }
}

export function formatName(firstName, lastName) {
  return [firstName, lastName].filter(Boolean).join(" ") || "Unnamed"
}

export function truncate(str, n = 60) {
  if (!str) return ""
  return str.length > n ? str.slice(0, n) + "..." : str
}