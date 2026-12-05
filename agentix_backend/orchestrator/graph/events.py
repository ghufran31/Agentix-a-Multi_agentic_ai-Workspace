"""Translate LangGraph runtime updates into a browser-safe event contract."""
from datetime import datetime, timezone
from re import fullmatch

from langgraph.types import Command

from .console_contract import safe_task_error
from .response_intent import count_request
from .suggested_actions import suggested_actions
from orchestrator.core.database_capabilities import DATABASE_ADAPTER_CAPABILITIES
from orchestrator.core.matching_capabilities import MATCHING_CAPABILITIES
from orchestrator.core.project_capabilities import PROJECT_CAPABILITIES
from orchestrator.core.llm_usage import public_metrics
from orchestrator.tools.research.source_tools import research_markdown


def workspace_result(result):
    output = result.output or {}
    if result.capability == 'database.create_project':
        return {'project_id': output['project_id']} if 'project_id' in output else {}
    if result.capability == 'database.get_project':
        records = output.get('execution_results', [])
        project = records[0].get('data', {}).get('project') if records else None
        if not project:
            return {}
        return {'project_id': project['id'], **{key: project[key] for key in ('status', 'deadline') if key in project}}
    if result.capability in DATABASE_ADAPTER_CAPABILITIES:
        return output
    if result.capability == 'matching.rank':
        ranking = output.get('structured_output', {})
        return {'candidates': [{key: candidate[key] for key in ('employee_id', 'rank', 'model_score')
                                if key in candidate} for candidate in ranking.get('candidates', [])[:5]]}
    if result.capability in MATCHING_CAPABILITIES:
        return {
            key: output[key] for key in (
                'project_id', 'recommendation_ids', 'saved_count', 'reused_count', 'recommendations',
                'recommendation', 'project_member_id', 'recommendation_id',
                'employee_id', 'ai_agent_id', 'role', 'member_type', 'status',
                'removed', 'total', 'offset', 'limit',
            ) if key in output
        }
    if result.capability in PROJECT_CAPABILITIES:
        return output
    if result.capability == 'research.search':
        sources = output.get('sources', [])
        cited = {url for finding in (output.get('summary') or {}).get('findings', [])
                 for url in finding.get('urls', [])}
        return {'source_count': len(sources), 'cited_sources': [
            {'title': source['title'][:160], 'url': source['url']}
            for source in sources if source['url'] in cited
        ]}
    if result.capability == 'rag.answer':
        return {'citation_count': len(output.get('citations', []))}
    if result.capability == 'gmail.search':
        return {'message_count': len(output.get('message_ids', [])),
                'has_more': bool(output.get('next_page_token'))}
    if result.capability == 'gmail.get_message':
        return {'message_count': int(bool(output.get('message_id')))}
    if result.capability == 'gmail.get_thread':
        return {'message_count': len(output.get('messages', [])),
                'truncated': bool(output.get('truncated'))}
    if result.capability == 'gmail.summarize':
        return {'has_summary': bool(output.get('summary'))}
    if result.capability == 'project.plan':
        specification = output.get('structured_output', {}).get('specification') or {}
        return {'milestone_count': len(specification.get('milestones', []))}
    return {}


def workspace_tools(result):
    output = result.output or {}
    if result.capability == 'research.search':
        return list(dict.fromkeys(entry.get('name') for entry in output.get('tool_results', [])
                                  if entry.get('name') in ('search_web', 'read_webpage')))
    names = output.get('tool_names', [])
    return list(dict.fromkeys(
        name for name in names if isinstance(name, str) and fullmatch(r'[a-zA-Z0-9_.-]{1,80}', name)
    ))[:8]


def workspace_presentation(result):
    """Additional display fields from validated adapter outputs."""
    output = result.output or {}
    capability = result.capability
    if capability == 'database.get_project':
        records = output.get('execution_results') or []
        project = records[0].get('data', {}).get('project') if records else None
        return {'project': {key: project[key] for key in
                            ('id', 'name', 'description', 'status', 'priority', 'start_date', 'deadline')
                            if key in project}} if project else {}
    if capability == 'database.create_project':
        return {key: output[key] for key in ('name', 'deadline', 'requirements_created', 'duplicate_recovered')
                if key in output}
    if capability == 'matching.rank':
        ranking = output.get('structured_output') or {}
        fields = ('employee_id', 'employee_name', 'employee_code', 'department_name', 'job_title',
                  'experience_years', 'current_workload', 'rank', 'model_score', 'matched_skills',
                  'missing_skills', 'availability_status', 'explanation')
        return {'candidates': [{key: row[key] for key in fields if key in row}
                               for row in ranking.get('candidates', [])[:25]]}
    if capability == 'project.plan':
        return {'specification': (output.get('structured_output') or {}).get('specification')}
    if capability == 'research.search':
        summary = output.get('summary') or {}
        return {'research_markdown': research_markdown(summary, output.get('sources', []))}
    if capability == 'rag.answer':
        return {'answer': output.get('answer'), 'citations': [
            {key: row[key] for key in ('title', 'page', 'quote') if key in row}
            for row in output.get('citations', [])[:6]
        ]}
    if capability in {'gmail.get_thread', 'gmail.get_message'}:
        # Keep message bodies, mailbox identifiers and attachments out of the journal.
        messages = output.get('messages', []) if capability == 'gmail.get_thread' else [output]
        return {'messages': [{key: row[key][:500] for key in ('subject', 'sender')
                              if isinstance(row.get(key), str)} for row in messages[:5]]}
    if capability == 'gmail.summarize':
        # The current extractive summary contains verbatim mailbox text.
        return {}
    if capability == 'gmail.compose':
        return {key: output[key] for key in ('subject', 'body') if key in output}
    if capability == 'gmail.resolve_employees':
        return {'address_count': len(output.get('addresses', []))}
    if capability == 'gmail.send':
        return {'delivered': bool(output.get('message_id')), 'duplicate_recovered': output.get('recovered', False)}
    return {}


def stream_execution(graph, data, config, context, execution_id, publish, *, workspace_details=False, registry=None):
    def emit(event_type, status, task_id=None, **details):
        publish({
            'type': event_type, 'execution_id': execution_id, 'task_id': task_id,
            'timestamp': datetime.now(timezone.utc).isoformat(), 'status': status,
            'data': details,
        })

    paused = False
    count_only = False
    try:
        for mode, update in graph.stream(
            data, config, context=context, durability='sync', stream_mode=['updates', 'custom'],
        ):
            if mode == 'custom':
                emit(update['type'], update['status'], update['task_id'], **update['data'])
                if workspace_details and update['type'] == 'agent_started':
                    emit('tool_activity', 'dispatching', update['task_id'],
                         capability=update['data']['capability'])
                continue
            for node, change in update.items():
                if node == 'begin_turn' and not isinstance(data, Command):
                    emit('conversation_started', 'running')
                elif node == 'plan_turn':
                    issues = change['errors']
                    metadata = change['metadata']
                    detail = {'metrics': public_metrics(metadata)} if workspace_details else {}
                    if workspace_details and metadata.get('planner_diagnostic'):
                        detail['planner_diagnostic'] = metadata['planner_diagnostic']
                    if workspace_details and metadata.get('project_binding_repaired') is True:
                        detail['project_binding_repaired'] = True
                    emit('planner_decision', change['decision'].outcome,
                         error_code=issues[0].code if issues else None, **detail)
                elif node == 'validate' and not change['errors']:
                    emit('plan_validated', 'running', task_count=len(change['order']))
                    count_only = (isinstance(data, dict) and len(change['order']) == 1
                                  and count_request(data.get('request', '')))
                    if workspace_details and change.get('plan'):
                        emit('plan_summary', 'running', tasks=[
                            {'task_id': task.task_id, 'capability': task.capability,
                             'depends_on': task.depends_on} for task in change['plan'].tasks
                        ])
                elif node == 'schedule':
                    for task_id in change['ready']:
                        emit('task_scheduled', 'running', task_id)
                elif node == '__interrupt__':
                    for item in change:
                        emit('approval_requested', 'pending', item.value['task_id'],
                             approval_id=item.value['approval_id'])
                    paused = True
                elif node == 'approval_gate':
                    for record in change['approval_records'].values():
                        if record['approval_id'] == _resumed_approval(data):
                            emit('approval_resolved', record['status'], record['task_id'],
                                 approval_id=record['approval_id'])
                if node in {'schedule', 'execute', 'approval_gate'}:
                    for result in change.get('results', {}).values():
                        kind = {'done': 'agent_completed', 'failed': 'agent_failed',
                                'blocked': 'task_blocked'}[result.status]
                        error = safe_task_error(result)
                        diagnostics = {key: value for key, value in (error or {}).items() if key != 'code'}
                        emit(kind, result.status, result.task_id, agent=result.agent,
                             capability=result.capability,
                             error_code=error['code'] if error else None,
                             **({'metrics': public_metrics(result.metadata)} if workspace_details else {}),
                             **diagnostics)
                        if workspace_details and result.status == 'done':
                            payload = workspace_result(result)
                            presentation = workspace_presentation(result)
                            if count_only and type(payload.get('total')) is int:
                                presentation['count_only'] = True
                            emit('agent_result', 'done', result.task_id, capability=result.capability,
                                 result=payload, presentation=presentation,
                                 tools=workspace_tools(result))
        snapshot = graph.get_state(config)
        state = snapshot.values
        if not paused and not snapshot.next:
            summary = state.get('execution_summary')
            status = summary.status if summary else state['decision'].outcome
            failed = status in {'failed', 'planning_error'}
            issues = state.get('errors', [])
            emit('execution_failed' if failed else 'execution_completed', status,
                 error_code=issues[0].code if issues else None)
            if workspace_details and summary and registry is not None:
                state = {**state, 'suggested_actions': suggested_actions(state, registry, context)}
        return state
    except Exception:
        emit('execution_failed', 'failed', error_code='execution_interrupted')
        raise


def _resumed_approval(command):
    if isinstance(command, Command):
        return next(iter(command.resume.values()))['approval_id']
    return None
