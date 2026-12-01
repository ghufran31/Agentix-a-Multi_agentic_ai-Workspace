import { useState } from "react"
import { Link } from "react-router-dom"

import { useActiveCompany } from "@/api/companies"
import { useCreateSkill, useDeleteSkill, useSkills, useUpdateSkill } from "@/api/workforce"
import { Button } from "@/components/ui/Button"
import { Input } from "@/components/ui/Input"
import { WRITER_ROLES } from "@/lib/constants"
import { WorkforceDeletion, WorkforceMessage, WorkforceRecordForm, workforceCard, workforceSelect } from "./WorkforceRecordForm"

const fields = [
  { name: "name", label: "Skill name", required: true, maxLength: 150 },
  { name: "category", label: "Category (optional)", maxLength: 100, nullable: true },
  { name: "description", label: "Description (optional)", multiline: true, nullable: true },
]

function SkillEditor({ skill, companyId, onClose }) {
  const create = useCreateSkill()
  const update = useUpdateSkill()
  return <WorkforceRecordForm title={skill ? "Edit skill" : "New skill"} fields={fields}
    initial={{ name: skill?.name ?? "", category: skill?.category ?? "", description: skill?.description ?? "" }}
    mutation={skill ? update : create} onClose={onClose} savedMessage={skill ? "Skill updated." : "Skill created."}
    onSave={(payload) => skill ? { ...payload, id: skill.id } : { ...payload, company: companyId }} />
}

function CompanySkills({ company, companies, setActiveCompany, canWrite }) {
  const query = useSkills()
  const remove = useDeleteSkill()
  const [search, setSearch] = useState("")
  const [editor, setEditor] = useState(null)
  const [removing, setRemoving] = useState(null)
  const skills = (query.data ?? []).filter((skill) => skill.company === company.id)
    .sort((left, right) => left.name.localeCompare(right.name))
  const term = search.trim().toLocaleLowerCase()
  const visible = skills.filter((skill) =>
    [skill.name, skill.category, skill.description].some((value) => value?.toLocaleLowerCase().includes(term))
  )

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <label className="w-full max-w-xs space-y-2 text-sm font-medium">
          <span>Active company</span>
          <select className={workforceSelect} value={company.id}
            onChange={(event) => setActiveCompany(companies.find((item) => String(item.id) === event.target.value))}>
            {companies.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </label>
        {canWrite && !editor && <Button onClick={() => setEditor({})}>New skill</Button>}
      </div>
      {editor && canWrite && <SkillEditor key={editor.id ?? "new"} skill={editor.id ? editor : null}
        companyId={company.id} onClose={() => setEditor(null)} />}
      <section className={workforceCard} aria-labelledby="skill-directory">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="skill-directory" className="text-xl font-semibold tracking-tight">Skill directory</h2>
          <Input type="search" aria-label="Search skills" placeholder="Search skills"
            value={search} onChange={(event) => setSearch(event.target.value)} className="w-full sm:w-64" />
        </div>
        {query.isPending && <p role="status" className="mt-5 text-sm text-muted-foreground">Loading skills…</p>}
        {query.isError && (
          <div role="alert" className="mt-5">
            <p className="text-sm text-destructive">The skill list could not be loaded.</p>
            <Button className="mt-2" variant="outline" onClick={() => query.refetch()}>Try again</Button>
          </div>
        )}
        {query.isSuccess && !visible.length && <p className="mt-5 text-sm text-muted-foreground">
          {term ? "No skills match your search." : "This company has no skills yet."}
        </p>}
        {query.isSuccess && Boolean(visible.length) && (
          <ul className="mt-3 divide-y divide-border">
            {visible.map((skill) => (
              <li key={skill.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
                <div className="min-w-0 break-words">
                  <h3 className="font-semibold">{skill.name}</h3>
                  {skill.category && <p className="text-sm text-muted-foreground">{skill.category}</p>}
                  {skill.description && <p className="mt-1 text-sm text-muted-foreground">{skill.description}</p>}
                </div>
                {canWrite && <div className="flex gap-2">
                  <Button variant="outline" aria-label={`Edit ${skill.name}`} onClick={() => setEditor(skill)}>Edit</Button>
                  <Button variant="ghost" aria-label={`Delete ${skill.name}`} onClick={() => { remove.reset(); setRemoving(skill) }}>Delete</Button>
                </div>}
              </li>
            ))}
          </ul>
        )}
      </section>
      {canWrite && removing && <WorkforceDeletion title={`Delete ${removing.name}?`}
        description="This removes the skill from the company and removes its employee skill assignments."
        mutation={remove} value={removing.id} onClose={() => setRemoving(null)} deletedMessage="Skill deleted." />}
    </div>
  )
}

export function SkillsPage() {
  const active = useActiveCompany()
  return (
    <div className="mx-auto max-w-6xl space-y-6 pb-8">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Skills</h1>
        <p className="mt-2 text-sm text-muted-foreground">Manage the skill directory for your company.</p>
      </header>
      {active.membershipQuery.isError && (
        <WorkforceMessage title="Company permissions could not be verified" error>
          <Button variant="outline" onClick={() => active.membershipQuery.refetch()}>Retry permissions</Button>
        </WorkforceMessage>
      )}
      {active.isPending ? <WorkforceMessage title="Loading companies…" /> : active.isError ? (
        <WorkforceMessage title="Companies could not be loaded" error>
          <Button variant="outline" onClick={() => active.refetch()}>Try again</Button>
        </WorkforceMessage>
      ) : active.company ? (
        <CompanySkills key={active.company.id} company={active.company} companies={active.companies}
          setActiveCompany={active.setActiveCompany} canWrite={WRITER_ROLES.includes(active.membership?.role)} />
      ) : (
        <WorkforceMessage title="No accessible company">
          <Link to="/company" className="text-blue-600 underline">Open Company Management</Link>
        </WorkforceMessage>
      )}
    </div>
  )
}
