import assert from "node:assert/strict"
import test from "node:test"
import { approvalLabel, approvalPresentation } from "./approvalPresentation.js"

test("approval reviews preserve exact email content and attachment metadata", () => {
  const details = { to: ["demo@example.invalid"], cc: [], bcc: ["audit@example.invalid"],
    subject: "Test message", body: "First line\nSecond line", attachments: [{ filename: "brief.pdf", size: 42 }] }
  const view = approvalPresentation({ capability: "gmail.send", details })
  assert.equal(view.title, "Send email")
  assert.equal(view.agent, "Gmail Agent")
  assert.deepEqual(Object.fromEntries(view.fields), details)
  assert.equal(approvalLabel("bcc"), "BCC")
})

test("mutation reviews keep scope, changes and destructive warnings", () => {
  const details = { operation: "delete project requirement", confirmation_required: true,
    warning: "This permanently deletes the requirement.", project: { project_id: 2, name: "Portal" },
    target: { requirement_id: 3 }, affected_records: { requirements: 1 } }
  const view = approvalPresentation({ capability: "project.delete_requirement", details })
  assert.equal(view.title, "Delete project requirement")
  assert.equal(view.agent, "Project Agent")
  assert.equal(view.warning, details.warning)
  assert.equal(view.destructive, true)
  assert.deepEqual(Object.fromEntries(view.fields), {
    project: details.project, target: details.target, affected_records: details.affected_records,
  })
  assert.equal(approvalLabel("project_id"), "Project ID")
})

test("the shared renderer supports matching and demo payloads", () => {
  const view = approvalPresentation({ capability: "matching.save_recommendations", details: {
    operation: "save recommendations", project_name: "Portal", candidates: [{ employee_id: 5, name: "Noor" }],
  } })
  assert.equal(view.title, "Save recommendations")
  assert.equal(view.agent, "Employee Matching Agent")
  assert.equal(view.fields[1][1][0].name, "Noor")
  assert.equal(approvalPresentation({ title: "Review", details: "Demo record" }, "database").agent, "Database Agent")
})
