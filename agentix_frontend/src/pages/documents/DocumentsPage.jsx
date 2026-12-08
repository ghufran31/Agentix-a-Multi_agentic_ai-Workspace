import { useState } from "react"
import { useCreateEntry } from "@/lib/useCreateEntry"
import { FileText, Plus, Search } from "lucide-react"
import { toast } from "sonner"
import { useActiveCompany } from "@/api/companies"
import { useCreateDocument, useDeleteDocument, useDocuments, useIndexDocument } from "@/api/documents"
import { ConfirmDialog } from "@/components/ui/ConfirmDialog"
import { getApiErrorMessage } from "@/lib/apiError"
import { WRITER_ROLES } from "@/lib/constants"
import { formatDate } from "@/lib/utils"

const panel = "rounded-3xl border border-black/5 bg-white p-5 shadow-sm sm:p-7 dark:border-white/10 dark:bg-neutral-900"
const field = "block w-full rounded-xl border border-neutral-200 bg-white px-3 py-2.5 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 dark:border-neutral-700 dark:bg-neutral-950"
const primary = "inline-flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-blue-700 disabled:opacity-50"
const secondary = "inline-flex items-center justify-center rounded-xl px-3 py-2 text-sm font-medium text-blue-700 transition-colors hover:bg-blue-50 disabled:opacity-50 dark:text-blue-300 dark:hover:bg-blue-950"
const emptyForm = { title: "", document_type: "", description: "", file_path: "" }
const maxUploadMiB = 8

function validateFile(file) {
  if (!/\.(pdf|docx|txt)$/i.test(file.name)) return "Choose a PDF, DOCX, or TXT file."
  if (!file.size) return "Choose a file that contains data."
  if (file.size > maxUploadMiB * 1024 * 1024) return `Choose a file no larger than ${maxUploadMiB} MiB.`
  return ""
}

function errorMessage(error, fallback) {
  const message = getApiErrorMessage(error, fallback)
  if (typeof message !== "string" || /<\/?(?:html|body|head)\b/i.test(message)) return fallback
  return message
}

function IndexStatus({ document }) {
  const indexed = document.index_status === "indexed"
  const labels = { indexed: "Indexed", not_indexed: "Not indexed", stale: "Re-index required" }
  return (
    <span className={indexed
      ? "rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
      : "rounded-full bg-neutral-100 px-2.5 py-1 text-xs font-semibold text-neutral-600 dark:bg-neutral-800 dark:text-neutral-300"}>
      {labels[document.index_status] || "Status unavailable"}
      {indexed && Number.isInteger(document.indexed_chunks) && ` · ${document.indexed_chunks} ${document.indexed_chunks === 1 ? "chunk" : "chunks"}`}
    </span>
  )
}

function DocumentEditor({ document, busy, progress, error, onCancel, onSave }) {
  const [values, setValues] = useState(emptyForm)
  const [file, setFile] = useState(null)
  const [fileError, setFileError] = useState("")
  const replace = Boolean(document)

  function submit(event) {
    event.preventDefault()
    if (fileError || busy || (replace && !file)) return
    if (replace) onSave(null, file)
    else {
      const payload = Object.fromEntries(Object.entries(values).map(([key, value]) => [key, value.trim()]))
      if (payload.title) onSave(payload, file)
    }
  }

  return (
    <section className={panel} aria-labelledby="document-editor-title">
      <h2 id="document-editor-title" className="text-xl font-semibold tracking-tight">
        {replace ? `Index file for ${document.title}` : "Add a document"}
      </h2>
      <form onSubmit={submit} className="mt-5 space-y-4">
        {!replace && (
          <div className="grid gap-4 sm:grid-cols-2">
            {[
              ["title", "Title", 255],
              ["document_type", "Category (optional)", 100],
              ["description", "Description (optional)"],
              ["file_path", "File path reference (optional)"],
            ].map(([name, label, maxLength]) => (
              <label key={name} className="space-y-1.5 text-sm font-medium">
                <span>{label}</span>
                <input className={field} required={name === "title"} maxLength={maxLength}
                  value={values[name]} disabled={busy}
                  onChange={(event) => setValues({ ...values, [name]: event.target.value })} />
              </label>
            ))}
          </div>
        )}
        <label className="block space-y-1.5 text-sm font-medium">
          <span>{replace ? "Document file" : "Document file (optional)"}</span>
          <input className={field} type="file" accept=".pdf,.docx,.txt" required={replace} disabled={busy}
            aria-invalid={Boolean(fileError)}
            onChange={(event) => {
              const next = event.target.files?.[0] ?? null
              setFile(next)
              setFileError(next ? validateFile(next) : "")
            }} />
        </label>
        <p className="text-xs leading-relaxed text-neutral-500 dark:text-neutral-400">
          PDF, DOCX or UTF-8 TXT, up to {maxUploadMiB} MiB. Text is extracted for RAG indexing.
          {!replace && " You can save metadata first and add a file later."}
        </p>
        {(fileError || error) && <p role="alert" className="text-sm text-red-700 dark:text-red-300">{fileError || error}</p>}
        {busy && file && (
          <div role="status" className="space-y-2 text-sm text-neutral-600 dark:text-neutral-300">
            <p>{progress === 100 ? "Indexing extracted text…" : progress == null ? "Uploading file…" : `Uploading · ${progress}%`}</p>
            <progress className="w-full accent-blue-600" aria-label="Document upload progress" max="100" value={progress ?? undefined} />
          </div>
        )}
        <div className="flex flex-wrap gap-2">
          <button className={primary} type="submit" disabled={busy || Boolean(fileError) || (replace ? !file : !values.title.trim())}>
            {busy ? "Working…" : file ? "Upload and index" : "Save document"}
          </button>
          <button className={secondary} type="button" disabled={busy} onClick={onCancel}>Cancel</button>
        </div>
      </form>
    </section>
  )
}

function CompanyDocuments({ company, companies, canWrite, selectCompany }) {
  const query = useDocuments({ includeIndexStatus: true })
  const create = useCreateDocument()
  const index = useIndexDocument()
  const remove = useDeleteDocument()
  const [search, setSearch] = useState("")
  const [manualEditor, setEditor] = useState(null)
  const entry = useCreateEntry(company.id)
  const editor = manualEditor ?? (entry.requested ? { document: null } : null)
  const [confirm, setConfirm] = useState(null)
  const [error, setError] = useState("")
  const [progress, setProgress] = useState(null)
  const busy = create.isPending || index.isPending || remove.isPending
  const documents = (query.data ?? []).filter((item) => item.company === company.id)
  const keyword = search.trim().toLowerCase()
  const filtered = documents.filter((item) =>
    [item.title, item.document_type, item.description, item.file_path]
      .some((value) => value?.toLowerCase().includes(keyword)),
  )

  async function save(payload, file) {
    setError("")
    setProgress(null)
    let document = editor.document
    try {
      if (payload) document = await create.mutateAsync({ ...payload, company: company.id })
      if (file) await index.mutateAsync({ id: document.id, file, reportProgress: setProgress })
      setEditor(null)
      entry.dismiss()
      toast.success(file ? "Document indexed" : "Document added")
    } catch (failure) {
      const message = errorMessage(failure, "The document could not be saved.")
      if (payload && document) {
        setEditor({ document })
        setError(`Document metadata was saved. ${message} Choose the file again to retry indexing.`)
      } else setError(message)
    }
  }

  async function reindex(document) {
    try {
      await index.mutateAsync({ id: document.id })
      toast.success("Document re-indexed")
    } catch (failure) {
      toast.error(errorMessage(failure, "The document could not be re-indexed."))
    }
  }

  async function deleteDocument() {
    try {
      await remove.mutateAsync(confirm.id)
      setConfirm(null)
      toast.success("Document deleted")
    } catch (failure) {
      toast.error(errorMessage(failure, "The document could not be deleted."))
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <label className="w-full max-w-xs space-y-1.5 text-sm font-medium">
          <span>Active company</span>
          <select className={field} disabled={busy} value={company.id}
            onChange={(event) => selectCompany(companies.find((item) => String(item.id) === event.target.value))}>
            {companies.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </label>
        {canWrite && (
          <button className={primary} type="button" disabled={busy}
            onClick={() => { setError(""); setEditor({ document: null }) }}>
            <Plus className="h-4 w-4" aria-hidden="true" /> Add document
          </button>
        )}
      </div>

      {editor && canWrite && (
        <DocumentEditor key={editor.document?.id ?? "new"} document={editor.document}
          busy={busy} progress={progress} error={error} onCancel={() => { setEditor(null); entry.dismiss() }} onSave={save} />
      )}

      <section className={panel} aria-labelledby="document-list-title">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="document-list-title" className="text-lg font-semibold">Company documents</h2>
          <label className="relative w-full sm:max-w-xs">
            <span className="sr-only">Search documents</span>
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-neutral-400" aria-hidden="true" />
            <input type="search" className={`${field} pl-9`} placeholder="Search documents"
              value={search} onChange={(event) => setSearch(event.target.value)} />
          </label>
        </div>
        {query.isPending && <p role="status" className="mt-5 text-sm text-neutral-500">Loading documents…</p>}
        {query.isError && (
          <div className="mt-5">
            <p role="alert" className="text-sm text-red-700 dark:text-red-300">
              {errorMessage(query.error, "Documents could not be loaded.")}
            </p>
            <button type="button" className={secondary} onClick={() => query.refetch()}>Try again</button>
          </div>
        )}
        {query.isSuccess && !filtered.length && (
          <p className="mt-5 text-sm text-neutral-500">
            {keyword ? "No documents match your search." : "This company has no documents yet."}
          </p>
        )}
        {query.isSuccess && filtered.length > 0 && (
          <ul className="mt-4 divide-y divide-neutral-100 dark:divide-neutral-800">
            {filtered.map((document) => (
              <li key={document.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
                <div className="flex min-w-0 items-start gap-3">
                  <span className="rounded-xl bg-blue-50 p-2.5 text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                    <FileText className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <div className="min-w-0">
                    <h3 className="break-words font-semibold">{document.title}</h3>
                    <p className="text-xs text-neutral-500">
                      {document.document_type ? `${document.document_type} · ` : ""}{formatDate(document.uploaded_at)}
                    </p>
                    {document.description && <p className="mt-1 break-words text-sm text-neutral-600 dark:text-neutral-400">{document.description}</p>}
                    {document.file_path && <p className="mt-1 break-all text-xs text-neutral-500">{document.file_path}</p>}
                    <div className="mt-2"><IndexStatus document={document} /></div>
                  </div>
                </div>
                {canWrite && (
                  <div className="flex flex-wrap gap-1">
                    <button className={secondary} type="button" disabled={busy}
                      onClick={() => { setError(""); setEditor({ document }) }}>Index file</button>
                    {["indexed", "stale"].includes(document.index_status) && (
                      <button className={secondary} type="button" disabled={busy}
                        onClick={() => reindex(document)}>Re-index</button>
                    )}
                    <button className={`${secondary} text-red-700 dark:text-red-300`} type="button" disabled={busy}
                      onClick={() => setConfirm(document)}>Delete</button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
      {index.isPending && !editor && <p role="status" className="text-sm text-neutral-500">Re-indexing document…</p>}
      <ConfirmDialog open={Boolean(confirm) && canWrite} loading={remove.isPending}
        title="Delete document?" description={`Delete ${confirm?.title ?? "this document"} and its search index?`}
        confirmText="Delete document" onConfirm={deleteDocument}
        onClose={() => { if (!remove.isPending) setConfirm(null) }} />
    </div>
  )
}

function DocumentsPage() {
  const context = useActiveCompany()
  const { company, companies, setActiveCompany, membership } = context

  return (
    <div className="mx-auto max-w-6xl space-y-6 text-neutral-900 dark:text-neutral-100">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Documents</h1>
        <p className="mt-2 text-sm text-neutral-500 dark:text-neutral-400">Manage company files and their RAG search index.</p>
      </header>
      {context.isPending && <div className={panel} role="status">Loading companies…</div>}
      {context.isError && (
        <div className={panel}>
          <p role="alert">Companies could not be loaded.</p>
          <button className={secondary} type="button" onClick={() => context.refetch()}>Try again</button>
        </div>
      )}
      {context.isSuccess && (company ? (
        <CompanyDocuments key={company.id} company={company} companies={companies}
          canWrite={Boolean(membership && WRITER_ROLES.includes(membership.role))}
          selectCompany={setActiveCompany} />
      ) : <p className={panel}>Create or join a company before adding documents.</p>)}
    </div>
  )
}

export { DocumentsPage }
