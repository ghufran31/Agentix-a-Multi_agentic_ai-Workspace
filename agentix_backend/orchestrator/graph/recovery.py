"""Retry only confirmed temporary failures in capabilities without external writes."""
from langgraph.types import Overwrite

RETRY_BUDGET = 2
SAFE_READS = frozenset({
    'project.plan', 'project.analyze_existing', 'research.search', 'rag.answer',
    'gmail.search', 'gmail.get_message', 'gmail.get_thread', 'gmail.summarize', 'gmail.compose',
})
TEMPORARY_STATUS = {408, 429, 500, 502, 503, 504}
PROVIDER_FAILURES = {'specialist_provider_error', 'project_planning_failed', 'research_failed'}


def retryable_task_ids(state):
    return [
        result.task_id for result in state.get('results', {}).values()
        if result.status == 'failed' and result.capability in SAFE_READS and (
            result.error.code in {'rate_limited', 'specialist_timeout'}
            or result.error.code in PROVIDER_FAILURES and result.metadata.get('provider_status') in TEMPORARY_STATUS
        )
    ]


def retry_update(state, retry_ids):
    results = state['results']
    retry = set(retry_ids)
    tasks = {task.task_id: task for task in state['plan'].tasks}
    for task_id in state['order']:
        if (results[task_id].status == 'blocked' and results[task_id].error.code == 'prerequisite_failed'
                and retry.intersection(tasks[task_id].depends_on)):
            retry.add(task_id)
    metadata = dict(state.get('metadata', {}))
    metadata['prior_attempt_metrics'] = [
        *metadata.get('prior_attempt_metrics', []),
        *(results[task_id].metadata for task_id in retry_ids),
    ]
    messages = state.get('messages', [])
    if messages and messages[-1].type == 'ai' and messages[-1].content == state['final_response']:
        messages = messages[:-1]
    return {
        'results': Overwrite({key: result for key, result in results.items() if key not in retry}),
        'task_statuses': {key: 'pending' if key in retry else value
                          for key, value in state['task_statuses'].items()},
        'messages': Overwrite(messages),
        'metadata': metadata, 'execution_summary': None, 'errors': [], 'final_response': '',
        'ready': [], 'pending_approvals': [],
    }
