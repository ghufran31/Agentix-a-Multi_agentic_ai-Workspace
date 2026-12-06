import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import test from "node:test"
import { applyLiveEvent } from "./liveExecution.js"
import { initialRun } from "./execution.js"
import { conciseMutationTasks, entityChoiceCommand, entityChoiceTask, matchingScoreText, responseView, resultKinds, safeSourceUrl, textOutsideResearchCards, verifiedEmployeeSkills } from "./richResults.js"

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
  const markdown = "### Findings\n\nResearch statement [1](https://example.org/).\n\n### Sources\n\n1. [Official guide](https://example.org/)"
  const run = [
    ["run.queued", {}],
    ["plan_summary", { tasks: [{ task_id: "report", capability: "research.search" }] }],
    ["agent_completed", { task_id: "report" }],
    ["agent_result", { task_id: "report", presentation: { research_markdown: markdown } }],
    ["run.completed", { message_id: "report-message", text: markdown }],
  ].map(([event_type, data]) => ({ event_type, data, run_id: "research-run" })).reduce(applyLiveEvent, initialRun)
  const [task] = run.tasks
  assert.equal(run.messageId, "report-message")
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

test("showcase records preserve verified project facts and omit private employee fields", () => {
  const project = responseView({ capability: "database.get_project", status: "completed",
    presentation: { project: { name: "Atlas", priority: "high", member_count: 0 } } })
  assert.deepEqual(project.record, { name: "Atlas", priority: "high", member_count: 0 })

  const employee = responseView({ capability: "database.get_employee", status: "completed",
    result: { employee: { first_name: "Noor", employee_code: "E-17", email: "private", phone: "private" } } })
  assert.deepEqual(employee.record, { first_name: "Noor", employee_code: "E-17" })
})

test("mail previews retain public journal fields and never include read-message bodies", () => {
  const view = responseView({ capability: "gmail.get_thread", status: "completed",
    presentation: { messages: [{ subject: "Review", sender: "Synthetic sender", body: "Private" }], body: "Private" } })
  assert.deepEqual(view.rows, [{ subject: "Review", sender: "Synthetic sender" }])
  assert.equal(view.text, undefined)
})

test("employee cards may use only verified skills from completed assignments for that employee", () => {
  const tasks = [
    { capability: "database.list_employee_skills", status: "completed", result: { assignments: [
      { employee_id: 3, skill_name: "Python" },
      { employee_id: 3, skill_name: "Python" },
      { employee_id: 9, skill_name: "TypeScript" },
    ] } },
    { capability: "database.list_employee_skills", status: "failed",
      result: { assignments: [{ employee_id: 3, skill_name: "Unverified" }] } },
  ]
  assert.deepEqual([...verifiedEmployeeSkills(tasks)], [[3, new Set(["Python"])], [9, new Set(["TypeScript"])]])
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

test("general employee rankings render verified profile values as a ranked table", () => {
  const view = responseView({ capability: "database.list_employees", status: "completed",
    result: { order_by: "performance_score", offset: 2, total: 4, employees: [{
      id: 17, first_name: "Noor", last_name: "Saleh", department_name: "Engineering",
      job_title: "Developer", experience_years: "4.50", performance_score: "92.00",
      availability_status: "available", current_workload: "20.00",
    }] } })
  assert.equal(view.kind, "employeeRanking")
  assert.equal(view.title, "Employees ranked by Performance score")
  assert.equal(view.rows[0].rank, 3)
  assert.equal(view.rows[0].employee_name, "Noor Saleh")
  assert.deepEqual(view.keys, ["rank", "employee_name", "department_name", "job_title",
    "performance_score", "experience_years", "availability_status", "current_workload"])
  assert.equal(view.preserveColumns, true)
  assert.equal(view.rows[0].performance_score, "92.00")
})

test("saved recommendation results show reused counts without candidate cards", () => {
  const view = responseView({ capability: "matching.save_recommendations", status: "completed",
    result: { project_id: 7, saved_count: 0, reused_count: 3, recommendation_ids: [11, 12, 13] } })
  assert.equal(view.kind, "mutation")
  assert.deepEqual(view.fields, [["project_id", 7], ["saved_count", 0], ["reused_count", 3]])
  assert.equal(view.rows, undefined)
})

test("replaying a save or repeat assignment does not attach ranking cards", () => {
  const replay = (run_id, events) => events.map(([event_type, data]) => ({
    run_id, event_type, data,
  })).reduce(applyLiveEvent, initialRun)
  const saved = replay("save", [
    ["run.queued", {}],
    ["plan_summary", { tasks: [{ task_id: "save", capability: "matching.save_recommendations" }] }],
    ["agent_completed", { task_id: "save" }],
    ["agent_result", { task_id: "save", result: { project_id: 1, saved_count: 5, reused_count: 0 } }],
    ["run.completed", { message_id: "save-response", text: "Saved five recommendations." }],
  ])
  assert.equal(saved.messageId, "save-response")
  assert.equal(saved.tasks.length, 1)
  assert.equal(responseView(saved.tasks[0]).kind, "mutation")
  assert.equal(responseView(saved.tasks[0]).rows, undefined)

  const repeated = replay("again", [
    ["run.queued", {}],
    ["run.completed", { message_id: "again-response", text: "All 3 employees are already assigned." }],
  ])
  assert.equal(repeated.messageId, "again-response")
  assert.equal(repeated.tasks.length, 0)
})

test("completed team assignments collapse status and assignment cards into one confirmation", () => {
  const tasks = [
    { capability: "matching.update_recommendation_status", status: "completed",
      result: { recommendation: { id: 11, status: "approved" } } },
    { capability: "matching.assign_project_member", status: "completed",
      result: { project_id: 7, recommendation_id: 11, employee_id: 21, project_member_id: 31 } },
    { capability: "matching.update_recommendation_status", status: "completed",
      result: { recommendation: { id: 12, status: "approved" } } },
    { capability: "matching.assign_project_member", status: "completed",
      result: { project_id: 7, recommendation_id: 12, employee_id: 22, project_member_id: 32 } },
  ]
  const concise = conciseMutationTasks(tasks)
  assert.equal(concise.length, 1)
  assert.equal(responseView(concise[0]).kind, "mutationConfirmation")
  assert.equal(responseView(concise[0]).text, "Assigned 2 employees to project #7.")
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
