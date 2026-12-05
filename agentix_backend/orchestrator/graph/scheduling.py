from django.conf import settings
from langgraph.types import Send

from orchestrator.core.plan_schemas import ExecutionError, TaskResult
from .approvals import new_request
from .nodes import resolve_inputs
from .research_followups import latest_research


def schedule_tasks(state, runtime, registry, *, approvals, approval_ttl):
    statuses = state['task_statuses'].copy()
    results = state.get('results', {})
    for task_id, result in results.items():
        statuses[task_id] = result.status
    ready, blocked, gated = [], {}, []
    limit = settings.AGENTIX_WORKFLOW_PARALLELISM
    writing = False
    if state['order']:
        tasks = {task.task_id: task for task in state['plan'].tasks}
        for task_id in state['order']:
            if statuses[task_id] != 'pending':
                continue
            task = tasks[task_id]
            prerequisites = [statuses[dep] for dep in task.depends_on]
            if any(status in {'failed', 'blocked'} for status in prerequisites):
                agent, _ = registry.lookup(task.capability)
                statuses[task_id] = 'blocked'
                blocked[task_id] = TaskResult(
                    task_id=task_id, capability=task.capability, agent=agent.identifier,
                    status='blocked', error=ExecutionError(
                        code='prerequisite_failed', message='A prerequisite did not complete.',
                    ),
                )
            elif all(status == 'done' for status in prerequisites):
                agent, capability = registry.lookup(task.capability)
                if approvals:
                    if capability.approval_required and task_id not in state['approval_records']:
                        if gated:
                            continue
                        try:
                            inputs = resolve_inputs(task, capability, results)
                        except (KeyError, TypeError, ValueError):
                            statuses[task_id] = 'failed'
                            blocked[task_id] = TaskResult(
                                task_id=task_id, capability=capability.name,
                                agent=agent.identifier, status='failed',
                                error=ExecutionError(
                                    code='invalid_resolved_inputs',
                                    message='Resolved task inputs failed validation.',
                                ),
                            )
                        else:
                            payload = inputs.model_dump(mode='json')
                            duplicate = any(
                                results[other_id].status == 'done'
                                and record.get('status') == 'approved'
                                and record.get('capability') == task.capability
                                and record.get('inputs') == payload
                                for other_id, record in state['approval_records'].items()
                                if other_id in results
                            )
                            if duplicate:
                                statuses[task_id] = 'blocked'
                                blocked[task_id] = TaskResult(
                                    task_id=task_id, capability=capability.name, agent=agent.identifier,
                                    status='blocked', error=ExecutionError(
                                        code='duplicate_mutation',
                                        message='This operation already completed in the current workflow.',
                                    ),
                                )
                            else:
                                gated.append((task, inputs))
                        continue
                if len(ready) >= limit or writing or capability.approval_required and ready:
                    continue
                statuses[task_id] = 'running'
                ready.append(task_id)
                writing = capability.approval_required
    update = {'task_statuses': statuses, 'ready': ready, 'results': blocked}
    if approvals:
        update['pending_approvals'] = (
            [new_request(state, runtime.context, *gated[0], approval_ttl)]
            if gated and not ready else []
        )
    return update


def route_tasks(state, *, references_only=False):
    if not state['ready']:
        return 'approval_gate' if state['pending_approvals'] else 'finish'
    tasks = {task.task_id: task for task in state['plan'].tasks}
    research = latest_research(state) if state.get('metadata', {}).get('checkpoint_research_followup') else None

    def prerequisite_outputs(task):
        if not references_only:
            return {key: state['results'][key] for key in task.depends_on}
        outputs = {}
        for ref in task.references.values():
            result = state['results'][ref.task_id]
            output = outputs.setdefault(ref.task_id, {})
            if ref.field in result.output:
                output[ref.field] = result.output[ref.field]
        return {key: state['results'][key].model_copy(update={'output': output, 'metadata': {}})
                for key, output in outputs.items()}

    return [
        Send('execute', {
            'task': tasks[task_id],
            'approval': state.get('approval_records', {}).get(task_id, {}),
            'thread_id': state.get('thread_id'),
            'execution_id': state.get('execution_id'),
            'research_context': research if tasks[task_id].capability == 'research.search' else None,
            'prerequisites': prerequisite_outputs(tasks[task_id]),
        })
        for task_id in state['ready']
    ]
