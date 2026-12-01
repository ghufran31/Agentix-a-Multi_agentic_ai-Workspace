export function WorkspaceCompanySelect({ companies, company, onChange, disabled = false }) {
  return (
    <label className="block w-full max-w-xs space-y-1.5 text-sm font-medium">
      <span>Active company</span>
      <select
        className="w-full rounded-xl border border-neutral-200 bg-white px-3 py-2.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-blue-500 disabled:opacity-60 dark:border-white/15 dark:bg-neutral-900"
        value={company?.id ?? ""}
        onChange={(event) => {
          const selected = companies.find(({ id }) => String(id) === event.target.value)
          if (selected) onChange(selected)
        }}
        disabled={disabled || !companies.length}
      >
        {!companies.length && <option value="">No companies available</option>}
        {companies.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
      </select>
    </label>
  )
}
