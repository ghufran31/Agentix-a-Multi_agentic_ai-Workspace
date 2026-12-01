import { demoPrompt } from "./execution.js"

const plan = [
  { id: "research", agentId: "research", title: "Review Flutter architecture", dependencies: [], parallelGroup: "discovery", result: "Example finding: Separate UI and data layers, with a repository boundary for the product catalog." },
  { id: "database", agentId: "database", title: "Review synthetic workforce inventory", dependencies: [], parallelGroup: "discovery", result: "Example inventory: Two fictional employee profiles include Flutter and REST API experience." },
  { id: "project", agentId: "project", title: "Draft an e-commerce specification", dependencies: ["research"], result: "Example scope: Sign-in, product catalog, basket, checkout and order history." },
  { id: "matching", agentId: "matching", title: "Review fictional candidate matches", dependencies: ["database", "project"], result: "Example candidates: Noor (Flutter and Dart), Sam (REST and PostgreSQL). No scoring model was run." },
]

export function startMockRun(prompt, onEvent, interval = 1100) {
  let timer
  let pendingApproval = false
  let ended = false
  const send = (type, fields = {}) => onEvent({ type, at: new Date().toISOString(), ...fields })
  const schedule = (next) => { timer = setTimeout(next, interval) }
  const complete = (taskId, result) => {
    send("agent_result", { taskId, result, tools: [{ name: "Simulation fixture", status: "completed" }] })
    send("agent_completed", { taskId })
  }
  const begin = (taskId, activity) => {
    send("task_queued", { taskId })
    send("agent_started", { taskId })
    send("agent_activity", { taskId, activity })
  }
  const finish = (response) => {
    send("agent_response_delta", { delta: response })
    send("run_completed")
    ended = true
  }
  send("run_started")
  if (/\b(approve|approval|send|delete|save|assign)\b/i.test(prompt)) {
    send("plan_created", { tasks: [{ id: "review", agentId: "supervisor", title: "Review a sample action", dependencies: [], status: "queued" }] })
    schedule(() => {
      begin("review", "Preparing an approval preview")
      pendingApproval = true
      send("approval_requested", { approval: {
        id: "demo-approval", taskId: "review", status: "pending", title: "Review a simulated project creation",
        details: { Action: "Create project", Record: "Example commerce project", Effect: "Preview only" },
      } })
    })
  } else if (prompt === demoPrompt || /flutter.*(find|employee)/i.test(prompt)) {
    send("plan_created", { tasks: plan.map(({ result: _result, ...task }) => ({
      ...task, status: task.dependencies.length ? "waiting_dependency" : "queued",
    })) })
    schedule(() => {
      begin("research", "Reviewing example architecture notes")
      begin("database", "Reading synthetic employee profiles")
      schedule(() => {
        complete("research", plan[0].result)
        complete("database", plan[1].result)
        begin("project", "Drafting the sample specification")
        schedule(() => {
          complete("project", plan[2].result)
          begin("matching", "Comparing fictional profiles with the sample requirements")
          schedule(() => {
            complete("matching", plan[3].result)
            finish("## Demonstration result\n\nThe sample plan covers sign-in, catalog, cart, checkout and order history. The two fictional profiles illustrate frontend and backend staffing. See Agent Activity for each result.")
          })
        })
      })
    })
  } else {
    const showFailure = /\b(simulate|demo|preview)\b.*\b(failure|error)\b/i.test(prompt)
    const agentId = /employee|staff|candidate/i.test(prompt) ? "matching"
      : /research|trend/i.test(prompt) ? "research"
      : /document/i.test(prompt) ? "rag"
      : /email|unread/i.test(prompt) ? "gmail" : "project"
    send("plan_created", { tasks: [{ id: "preview", agentId, title: "Preview specialist execution", dependencies: [], status: "queued" }] })
    schedule(() => {
      begin("preview", "Preparing an example response")
      schedule(() => {
        if (showFailure) {
          send("agent_failed", { taskId: "preview", error: "Simulated specialist timeout. Start a new preview to try again." })
          finish("The demonstration specialist timed out. No external service was contacted.")
          return
        }
        complete("preview", "Demonstration only. No live specialist was called and no company data was read.")
        finish("This preview demonstrates how the Supervisor dispatches a specialist. Try the Flutter workflow demo to see parallel tasks, dependencies and sample results.")
      })
    })
  }
  return {
    stop() {
      clearTimeout(timer)
      if (!ended) send("run_cancelled")
      ended = true
    },
    resolve(id, decision) {
      if (id !== "demo-approval" || !pendingApproval || !["approved", "rejected"].includes(decision)) return
      pendingApproval = false
      send("approval_resolved", { approvalId: id, decision })
      if (decision === "approved") complete("review", "Simulated approval recorded. No project was created.")
      finish(decision === "approved" ? "Demo approval accepted. Nothing was saved." : "Demo approval rejected. Nothing was saved.")
    },
  }
}
