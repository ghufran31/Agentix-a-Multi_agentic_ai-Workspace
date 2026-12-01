export function getApiErrorMessage(error, fallback = "Something went wrong") {
  if (!error) return fallback
  const data = error.response?.data
  if (!data) return error.message || fallback
  if (typeof data === "string") return data
  if (data.detail) return data.detail
  if (data.non_field_errors && Array.isArray(data.non_field_errors)) {
    return data.non_field_errors[0]
  }
  const firstKey = Object.keys(data)[0]
  if (firstKey && Array.isArray(data[firstKey])) {
    return `${firstKey}: ${data[firstKey][0]}`
  }
  if (firstKey) return `${firstKey}: ${data[firstKey]}`
  return fallback
}