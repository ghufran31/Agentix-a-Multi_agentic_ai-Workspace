import { useSearchParams } from "react-router-dom"

export function useCreateEntry(companyId) {
  const [params, setParams] = useSearchParams()
  const requested = companyId != null && params.get("create") === "1" &&
    params.get("company") === String(companyId)

  function dismiss() {
    if (!params.has("create")) return
    const next = new URLSearchParams(params)
    next.delete("create")
    next.delete("company")
    setParams(next, { replace: true })
  }

  return { requested, dismiss }
}
