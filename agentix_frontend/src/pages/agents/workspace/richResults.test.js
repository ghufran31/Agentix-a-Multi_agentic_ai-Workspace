import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import test from "node:test"
import { applyLiveEvent } from "./liveExecution.js"
import { initialRun } from "./execution.js"
import { entityChoiceCommand, entityChoiceTask, matchingScoreText, responseView, resultKinds, safeSourceUrl, textOutsideResearchCards } from "./richResults.js"

test("entity choices survive terminal event replay and retain the selection token", () => {
  const run = applyLiveEvent(initialRun, { event_type: "run.queued", run_id: "entity-run" })
  const terminal = applyLiveEvent(run, { event_type: "run.completed", run_id: "entity-run", data: {
    message_id: "assistant", entity_choices: { token: "0000000000000011", kind: "employee",
      records: [{ id: 19, label: "Noor" }] },
  } })
  const task = entityChoiceTask(terminal.entityChoices)
  assert.equal(task.presentation.records[0].label, "Noor")
  assert.equal(responseView(task).kind, "entityChoices")
  assert.equal(responseView(task).rows[0].id, 19)
  assert.equal(entityChoiceCommand(19, task.presentation.token), "Select entity 19 0000000000000011")
  assert.equal(terminal.messageId, "assistant")
})

test("research replay presents the complete report without duplicating persisted chat text", () => {
  const markdown = "### Findings\n\nResearch statement [1](https://example.org/).\n\n### Sources"
  const task = { capability: "research.search", status: "completed", presentation: { research_markdown: markdown } }
  assert.equal(responseView(task).researchMarkdown, markdown)
  assert.equal(textOutsideResearchCards(`Project ready.\n\n${markdown}`, [task]), "Project ready.")
  assert.equal(textOutsideResearchCards(markdown, []), markdown)
})

test("every existing backend capability has an explicit chat renderer", () => {
  const registry = readFileSync(new URL("../../../../../agentix_backend/orchestrator/core/agent_registry.py", import.meta.url), "utf8")
  const capabilities = [...registry.matchAll(/Capability\(\s*'([^']+)'/g)].map(match => match[1]).sort()
  assert.equal(capabilities.length, 56)
  assert.deepEqual(Object.keys(resultKinds).sort(), capabilities)
})

test("employee pages preserve real counts and do not display private profile attributes", () => {
  const task = { capability: "database.get_employee", status: "completed",
    result: { employee: { first_name: "Noor", phone: "private", date_of_birth: "private" } } }
  assert.deepEqual(responseView(task).fields, [["first_name", "Noor"]])
  const page = responseView({ capability: "database.list_departments", status: "completed",
    result: { offset: 20, total: 35, departments: [{ id: 1, employee_count: 0 }] } })
  assert.equal(page.rows[0].employee_count, 0)
  assert.equal(page.total, 35)
  assert.equal(page.offset, 20)
})

test("the fallback renders safe scalar values and source links require HTTP(S)", () => {
  const view = responseView({ capability: "future.run", status: "completed",
    result: { completed: 0, changed: false, access_token: "private", nested: { secret: "private" } } })
  assert.deepEqual(view.fields, [["completed", 0], ["changed", false]])
  assert.equal(safeSourceUrl("javascript:alert(1)"), null)
  assert.equal(safeSourceUrl("https://user:pass@example.com"), null)
  assert.equal(safeSourceUrl("https://example.com/docs"), "https://example.com/docs")
})

test("count-only results suppress chat record rows and retain the exact total", () => {
  const view = responseView({ capability: "database.list_employees", status: "completed",
    result: { total: 1007, employees: [{ id: 1 }] }, presentation: { count_only: true } })
  assert.equal(view.kind, "count")
  assert.equal(view.total, 1007)
  assert.equal(view.rows, undefined)
})

test("matching display keeps the exact score in data and distinguishes close scores", () => {
  const candidate = { employee_name: "Noor", employee_code: "E001", department_name: "Engineering",
    job_title: "Developer", experience_years: "4.50", current_workload: "20.00", model_score: 0.8123411 }
  const view = responseView({ capability: "matching.rank", status: "completed", presentation: { candidates: [candidate] } })
  assert.deepEqual(view.rows, [candidate])
  assert.notEqual(matchingScoreText(0.81234), matchingScoreText(0.81231))
})

test("journal replay keeps rich results associated with the saved assistant message", () => {
  const event = (event_type, data = {}) => ({ event_type, run_id: "run", data })
  const run = [
    event("run.queued"),
    event("plan_summary", { tasks: [{ task_id: "a", capability: "matching.rank" },
      { task_id: "b", capability: "rag.answer" }] }),
    event("agent_completed", { task_id: "a" }),
    event("agent_result", { task_id: "a", result: { candidates: [{ employee_id: 1 }] },
      presentation: { candidates: [{ employee_id: 1, employee_name: "Noor", model_score: 0.81, rank: 1 }] } }),
    event("agent_completed", { task_id: "b" }),
    event("agent_result", { task_id: "b", presentation: { answer: "Synthetic evidence" } }),
    event("run.completed", { message_id: "response", text: "Complete" }),
  ].reduce(applyLiveEvent, initialRun)
  assert.equal(run.messageId, "response")
  assert.equal(responseView(run.tasks[0]).rows[0].model_score, 0.81)
  assert.equal(responseView(run.tasks[1]).text, "Synthetic evidence")
})
