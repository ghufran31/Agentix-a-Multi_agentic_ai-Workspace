import { useState } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/Button"
import { Dialog, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/Dialog"
import { Input } from "@/components/ui/Input"
import { Label } from "@/components/ui/Label"
import { Textarea } from "@/components/ui/Textarea"
import { getApiErrorMessage } from "@/lib/apiError"

export const workforceCard = "rounded-3xl border border-black/5 bg-white p-5 shadow-sm dark:border-white/10 dark:bg-neutral-900 sm:p-7"
export const workforceSelect = "h-10 w-full rounded-xl border border-input bg-background px-3 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"

export function WorkforceMessage({ title, children, error = false }) {
  return (
    <section className={workforceCard} role={error ? "alert" : "status"}>
      <h2 className="font-semibold tracking-tight">{title}</h2>
      {children && <div className="mt-2 text-sm text-muted-foreground">{children}</div>}
    </section>
  )
}

export function WorkforceRecordForm({ title, fields, initial, mutation, onSave, onClose, savedMessage }) {
  const [values, setValues] = useState(initial)

  function submit(event) {
    event.preventDefault()
    if (mutation.isPending) return
    const payload = Object.fromEntries(fields.map(({ name, nullable }) => [
      name,
      nullable && values[name] === "" ? null : values[name],
    ]))
    mutation.mutate(onSave(payload), {
      onSuccess: () => {
        toast.success(savedMessage)
        onClose()
      },
    })
  }

  return (
    <section className={workforceCard}>
      <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
      <form onSubmit={submit} className="mt-5 grid gap-4 sm:grid-cols-2">
        {fields.map(({ name, label, options, multiline, ...field }) => {
          const id = `workforce-${name}`
          const input = {
            id,
            value: values[name] ?? "",
            onChange: (event) => setValues((state) => ({ ...state, [name]: event.target.value })),
            disabled: mutation.isPending,
            required: field.required,
          }
          return (
            <div key={name} className={multiline ? "space-y-2 sm:col-span-2" : "space-y-2"}>
              <Label htmlFor={id}>{label}</Label>
              {options ? (
                <select {...input} className={workforceSelect}>
                  <option value="" disabled>Select an option</option>
                  {options.map(({ value, label: optionLabel }) =>
                    <option key={value} value={value}>{optionLabel}</option>
                  )}
                </select>
              ) : multiline ? (
                <Textarea {...input} rows={3} className="rounded-xl" />
              ) : (
                <Input {...input} className="rounded-xl" type={field.type ?? "text"}
                  maxLength={field.maxLength} step={field.step} min={field.min} max={field.max} />
              )}
            </div>
          )
        })}
        {mutation.isError && (
          <p role="alert" className="text-sm text-destructive sm:col-span-2">
            {getApiErrorMessage(mutation.error, "The changes could not be saved.")}
          </p>
        )}
        <div className="flex flex-wrap gap-2 sm:col-span-2">
          <Button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? "Saving…" : "Save changes"}
          </Button>
          <Button type="button" variant="outline" onClick={onClose} disabled={mutation.isPending}>
            Cancel
          </Button>
        </div>
      </form>
    </section>
  )
}

export function WorkforceDeletion({ title, description, mutation, value, onClose, deletedMessage }) {
  const close = () => { if (!mutation.isPending) onClose() }
  return (
    <Dialog open onClose={close}>
      <DialogHeader>
        <DialogTitle>{title}</DialogTitle>
        <DialogDescription>{description}</DialogDescription>
      </DialogHeader>
      {mutation.isError && (
        <p role="alert" className="text-sm text-destructive">
          {getApiErrorMessage(mutation.error, "The record could not be removed.")}
        </p>
      )}
      <DialogFooter>
        <Button variant="outline" disabled={mutation.isPending} onClick={close}>Cancel</Button>
        <Button variant="destructive" disabled={mutation.isPending} onClick={() => {
          mutation.mutate(value, { onSuccess: () => { toast.success(deletedMessage); onClose() } })
        }}>{mutation.isPending ? "Deleting…" : "Confirm deletion"}</Button>
      </DialogFooter>
    </Dialog>
  )
}
