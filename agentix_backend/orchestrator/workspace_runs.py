"""PostgreSQL-backed workspace jobs. Redis only notifies connected readers."""
import asyncio
import logging
import re
from uuid import UUID

from asgiref.sync import async_to_sync
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.crypto import salted_hmac
from redis.exceptions import RedisError

from companies.models import CompanyUser
from integrations.google_oauth import configured as google_configured

from .core.agent_registry import specialist_registry
from .core.database_capabilities import (
    AGENT_READ_CAPABILITIES,
    AGENT_WRITE_CAPABILITIES,
    PROJECT_READ_CAPABILITIES,
    PROJECT_WRITE_CAPABILITIES,
    WORKFORCE_READ_CAPABILITIES,
    WORKFORCE_WRITE_CAPABILITIES,
)
from .core.llm_factory import PROVIDER_KEYS
from .core.llm_budget import openrouter_budget
from .core.llm_usage import capture_usage, summarize_usage, workflow_metrics
from .core.supervisor_routing import PROVIDER_EXCEPTIONS, provider_failure
from .core.matching_capabilities import (
    MATCHING_MUTATION_CAPABILITIES,
    MATCHING_READ_CAPABILITIES,
)
from .core.permissions import WRITER_ROLES
from .core.project_capabilities import (
    PROJECT_MUTATION_CAPABILITIES as PROJECT_AGENT_MUTATION_CAPABILITIES,
    PROJECT_READ_CAPABILITIES as PROJECT_AGENT_READ_CAPABILITIES,
)
from .graph.checkpoints import open_postgres_checkpoints
from .graph.approvals import ApprovalRequest
from .graph.conversations import SupervisorConversations
from .graph.events import workspace_presentation, workspace_result
from .graph.recovery import RETRY_BUDGET, retryable_task_ids
from .graph.response_intent import STAFFING, SYNTHESIS, count_request
from .graph.synthesis import deterministic_synthesis, line, prioritize_findings
from .conversation_titles import title_pending
from .conversation_memory import HISTORICAL_REFERENCE, HISTORY_TURNS, select_evidence, select_history
from .general_conversation import (
    GENERAL_EVENT, RESULT_ANALYSIS, InvalidHandoff, WorkspaceHandoff, conversational_route, stream_answer,
)
from .graph.intent import FOLLOWUP, NEW_TOPIC, conversational_intent
from .models import WorkspaceConversation, WorkspaceMessage, WorkspaceRun, WorkspaceRunEvent
from .workspace_events import WorkspaceEvent, publish_workspace_event

logger = logging.getLogger(__name__)
READ_CAPABILITIES = frozenset(
    PROJECT_READ_CAPABILITIES
    | WORKFORCE_READ_CAPABILITIES
    | AGENT_READ_CAPABILITIES
    | PROJECT_AGENT_READ_CAPABILITIES
    | MATCHING_READ_CAPABILITIES
    | {'project.plan', 'matching.rank', 'research.search', 'rag.answer'}
)
READ_PERMISSIONS = frozenset({
    'projects.read', 'workforce.read', 'agents.read', 'documents.read',
})
WRITE_CAPABILITIES = frozenset(
    {'database.create_project'}
    | WORKFORCE_WRITE_CAPABILITIES
    | PROJECT_WRITE_CAPABILITIES
    | MATCHING_MUTATION_CAPABILITIES
    | PROJECT_AGENT_MUTATION_CAPABILITIES
    | AGENT_WRITE_CAPABILITIES
)
WRITE_PERMISSIONS = frozenset({
    'projects.write', 'workforce.write', 'agents.write', 'approvals.decide',
})
ACTIVE = (WorkspaceRun.Status.QUEUED, WorkspaceRun.Status.RUNNING, WorkspaceRun.Status.WAITING)


class RunConflict(Exception):
    pass


class RunCancelled(Exception):
    pass


def workspace_grants(scope):
    capabilities, permissions = READ_CAPABILITIES, READ_PERMISSIONS
    if google_configured():
        capabilities |= {'gmail.search', 'gmail.get_message', 'gmail.get_thread', 'gmail.summarize'}
        permissions |= {'gmail.read'}
    if scope.role in WRITER_ROLES:
        capabilities |= WRITE_CAPABILITIES
        permissions |= WRITE_PERMISSIONS
    return capabilities, permissions


def envelope(row):
    return WorkspaceEvent(
        conversation_id=row.conversation_id, run_id=row.run_id, event_id=row.pk,
        event_type=row.event_type, timestamp=row.created_at, data=row.data,
    )


async def notify(event):
    await asyncio.wait_for(publish_workspace_event(event), timeout=0.75)


def notify_reader(event):
    try:
        async_to_sync(notify)(event)
    except (RedisError, OSError):
        logger.warning('Workspace event notification unavailable; event remains replayable.')


@transaction.atomic
def append_event(run, event_type, **data):
    # Serialize job and API events so a higher cursor cannot commit first.
    WorkspaceRun.objects.select_for_update().only('id').get(pk=run.pk)
    row = WorkspaceRunEvent.objects.create(run=run, conversation_id=run.conversation_id,
                                          event_type=event_type, data=data)
    transaction.on_commit(lambda: notify_reader(envelope(row)))
    return row


@transaction.atomic
def enqueue_run(conversation_id, request_id, prompt):
    conversation = WorkspaceConversation.objects.select_for_update().get(pk=conversation_id)
    existing = conversation.runs.filter(request_id=request_id).first()
    if existing:
        if existing.prompt != prompt:
            raise RunConflict('Request ID already exists with different content.')
        return existing, False
    if conversation.runs.filter(status__in=ACTIVE).exists():
        raise RunConflict('This conversation already has an active run.')
    run = conversation.runs.create(request_id=request_id, prompt=prompt)
    WorkspaceMessage.objects.create(conversation=conversation, client_id=message_id(run, 'user'),
                                    role='user', content=prompt)
    title_pending(conversation)
    append_event(run, 'run.queued')
    return run, True


def message_id(run, role):
    digest = salted_hmac('agentix.workspace.run.message', f'{run.id}.{role}', algorithm='sha256').hexdigest()
    return UUID(hex=digest[:32], version=4)


@transaction.atomic
def claim_next_run():
    run = WorkspaceRun.objects.select_for_update(skip_locked=True).filter(
        status=WorkspaceRun.Status.QUEUED,
    ).order_by('created_at', 'id').first()
    if run:
        run.status = WorkspaceRun.Status.RUNNING
        run.save(update_fields=['status'])
        append_event(run, 'run.resumed' if run.approval_decision is not None else 'run.started')
    return run


def execute_graph(run, record):
    conversation = run.conversation
    # An interrupted checkpoint is never resumed by a new run.
    abandoned = conversation.runs.filter(created_at__lt=run.created_at).filter(
        Q(status=WorkspaceRun.Status.CANCELLED)
        | Q(status=WorkspaceRun.Status.FAILED, events__event_type='run.failed',
            events__data__error_code='execution_interrupted')
    ).order_by('-created_at').values_list('pk', flat=True).first()
    identifier = 'workspace-' + conversation.pk.hex
    if abandoned:
        identifier += '-' + abandoned.hex

    def before_task():
        try:
            may_dispatch = WorkspaceRun.objects.filter(pk=run.pk, cancel_requested=False,
                                                      status=WorkspaceRun.Status.RUNNING).exists()
        finally:
            connection.close()
        if not may_dispatch:
            raise RunCancelled()

    with open_postgres_checkpoints() as store:
        service = SupervisorConversations(
            specialist_registry(), store, mode='real', grants=workspace_grants, before_task=before_task,
        )
        thread = service.create_thread(conversation.user, conversation.company_id, identifier=identifier)
        if run.approval_decision is not None:
            return service.resume(
                thread, conversation.user, conversation.company_id, approval_id=run.approval_id,
                execution_id=run.id.hex, approved=run.approval_decision,
                events=record, workspace_details=True,
            )
        newest = run.events.filter(event_type__in=('run.retry_queued', 'run.completed', 'run.failed')
                                   ).order_by('-id').values('event_type', 'data').first()
        if newest and newest['event_type'] == 'run.retry_queued':
            return service.retry(
                thread, conversation.user, conversation.company_id, execution_id=run.id.hex,
                task_ids=newest['data']['task_ids'], events=record, workspace_details=True,
            )
        return service.turn(
            thread, conversation.user, conversation.company_id, run.prompt,
            execution_id=run.id.hex, events=record, workspace_details=True,
        )


def public_secrets():
    for setting in (*PROVIDER_KEYS.values(), 'DJANGO_SECRET_KEY', 'SECRET_KEY', 'TAVILY_API_KEY'):
        secret = getattr(settings, setting, '')
        if isinstance(secret, str) and len(secret) >= 8:
            yield secret


def redact_text(value, secrets):
    value = re.sub(r'<think\b[^>]*>.*?(?:</think>|$)', '', value, flags=re.IGNORECASE | re.DOTALL)
    value = re.sub(r'\bbearer\s+[A-Za-z0-9_.-]{8,}', 'Bearer [redacted]', value, flags=re.IGNORECASE)
    for secret in secrets:
        value = value.replace(secret, '[redacted]')
    return value


def public_text(value, *, limit=8000):
    return redact_text(value, public_secrets()).strip()[:limit]


def short_finding(value):
    if not isinstance(value, str):
        return ''
    text = ' '.join(public_text(value).split())
    return text if len(text) <= 180 else text[:179].rstrip() + '…'


LIST_RESULTS = {
    'projects': 'projects', 'employees': 'employees', 'departments': 'departments',
    'skills': 'skills', 'agents': 'AI agents', 'assignments': 'employee skill assignments',
    'recommendations': 'saved recommendations', 'requirements': 'project requirements',
    'members': 'project team assignments',
}
RECORD_RESULTS = {
    'project': 'project', 'employee': 'employee', 'department': 'department',
    'skill': 'skill', 'ai_agent': 'AI agent', 'profile': 'employee profile',
    'assignment': 'employee skill assignment', 'recommendation': 'recommendation',
    'requirement': 'project requirement',
}
DELETED_RESULTS = {
    'project_id': 'project', 'employee_id': 'employee', 'department_id': 'department',
    'skill_id': 'skill', 'ai_agent_id': 'AI agent', 'employee_skill_id': 'employee skill assignment',
    'requirement_id': 'project requirement', 'project_member_id': 'project team assignment',
}
RECORD_ACTIONS = {'get': 'Retrieved', 'create': 'Created', 'update': 'Updated', 'assign': 'Created'}


def record_finding(capability, result, *, count_only=False):
    if type(result.get('total')) is int:
        for field, label in LIST_RESULTS.items():
            if isinstance(result.get(field), list):
                if count_only:
                    return f"Total {label}: {result['total']}."
                if field == 'employees' and result.get('order_by') in (
                    'performance_score', 'experience_years', 'completed_projects',
                ):
                    metric = result['order_by'].replace('_', ' ')
                    return f"Ranked {len(result[field])} of {result['total']} employees with recorded {metric}."
                return f"Retrieved {len(result[field])} of {result['total']} {label}."
    if result.get('deleted') is True or result.get('removed') is True:
        for field, label in reversed(DELETED_RESULTS.items()):
            if type(result.get(field)) is int:
                if capability == 'database.delete_employee_profile':
                    return f"Deleted the profile for employee #{result[field]}."
                return f"Removed {label} #{result[field]}."
    action = RECORD_ACTIONS.get(capability.partition('.')[2].partition('_')[0])
    if action:
        for field, label in RECORD_RESULTS.items():
            row = result.get(field)
            if isinstance(row, dict) and type(row.get('id')) is int:
                name = short_finding(row.get('name') or ' '.join(
                    row[key] for key in ('first_name', 'last_name') if isinstance(row.get(key), str)
                ))
                return f"{action} {label} #{row['id']}" + (f" ({name})." if name else '.')
    return None


def completed_finding(task, *, count_only=False):
    output = task.output
    result = workspace_result(task)
    if task.capability == 'database.get_project' and 'project_id' in result:
        details = [f"status {result['status']}"] if result.get('status') else []
        if result.get('deadline'):
            details.append(f"deadline {result['deadline']}")
        suffix = f" ({', '.join(details)})" if details else ''
        return f"Found project #{result['project_id']}{suffix}."
    if task.capability == 'database.create_project' and 'project_id' in result:
        return f"Project #{result['project_id']} was saved."
    if task.capability == 'project.plan':
        name = short_finding((output.get('structured_output', {}).get('specification') or {}).get('name'))
        subject = f' for {name}' if name else ''
        return f"Prepared a project specification{subject} with {result['milestone_count']} milestones."
    if task.capability == 'project.analyze_existing':
        name = short_finding(output.get('project', {}).get('name'))
        subject = f' for {name}' if name else ''
        proposal = output.get('proposal', {})
        if proposal.get('outcome') == 'specification':
            return f'Prepared an updated project plan{subject}; no project data was changed.'
        return f'Project analysis{subject} needs clarification; no project data was changed.'
    if task.capability == 'matching.rank':
        ranking = output.get('structured_output', {})
        ranked = ranking.get('candidates', [])
        if not ranked:
            return 'Employee matching returned no ranked candidates.'
        first = ranked[0]
        lead = short_finding(first.get('employee_name')) or f"Employee #{first['employee_id']}"
        return f"Ranked {len(ranked)} employees. {lead} ranked first."
    if task.capability == 'research.search':
        return workspace_presentation(task)['research_markdown'] or 'Research found no displayable evidence.'
    if task.capability == 'rag.answer':
        if output.get('status') == 'no_evidence':
            return 'Document search found no supporting evidence.'
        answer = short_finding(output.get('answer'))
        return f"Document search returned {result['citation_count']} citations." + (f' Finding: {answer}' if answer else '')
    if task.capability == 'gmail.search':
        count = result['message_count']
        suffix = ' More results are available.' if result['has_more'] else ''
        return f'Gmail search returned {count} matching messages.{suffix}'
    if task.capability == 'gmail.get_message':
        return 'Retrieved one Gmail message.'
    if task.capability == 'gmail.get_thread':
        suffix = ' The view is limited to recent messages.' if result['truncated'] else ''
        return f"Gmail retrieved {result['message_count']} messages in the thread.{suffix}"
    if task.capability == 'gmail.summarize':
        excerpt = short_finding(output.get('summary'))
        return f'Gmail message summary: {excerpt}' if excerpt else 'The Gmail message contained no text to summarize.'
    if task.capability == 'gmail.compose':
        return 'Prepared a Gmail draft.'
    if task.capability == 'gmail.resolve_employees':
        return f"Resolved {len(output.get('addresses', []))} employee email addresses."
    if task.capability == 'gmail.send' and output.get('message_id'):
        return ('Confirmed the previously recorded Gmail delivery.' if output.get('recovered')
                else 'Gmail reported that the message was sent.')
    if task.capability == 'matching.save_recommendations' and type(result.get('saved_count')) is int:
        reused = result.get('reused_count', 0)
        if reused and result['saved_count']:
            return (f"Saved {result['saved_count']} new and reused {reused} existing "
                    f"recommendations for project #{result['project_id']}.")
        if reused:
            return (f"Reused {reused} existing recommendations for project "
                    f"#{result['project_id']}; no new records were written.")
        return f"Saved {result['saved_count']} recommendations for project #{result['project_id']}."
    if task.capability == 'matching.assign_project_member' and 'project_member_id' in result:
        return f"Created team assignment #{result['project_member_id']} for project #{result['project_id']}."
    if task.capability == 'matching.update_recommendation_status':
        recommendation = result['recommendation']
        return f"Updated recommendation #{recommendation['id']} to {recommendation['status']}."
    finding = record_finding(task.capability, result, count_only=count_only)
    return finding or f"{task.capability} returned no displayable result."


def final_analysis(summary, *, allow_model=False):
    if not (SYNTHESIS.search(summary.request) or STAFFING.search(summary.request)):
        return []
    sections = deterministic_synthesis(summary)
    facts = []
    for task in summary.completed:
        if task.capability == 'research.search':
            facts.extend(short_finding(item['claim']) for item in
                         (task.output.get('summary') or {}).get('findings', [])[:2])
        elif task.capability == 'project.plan':
            spec = (task.output.get('structured_output') or {}).get('specification') or {}
            if description := short_finding(spec.get('description')):
                facts.append(f'Project proposal: {description}')
            for risk in spec.get('risks', [])[:1]:
                facts.append(f"Proposed risk ({risk['impact']} impact): {short_finding(risk['description'])}")
        elif task.capability == 'project.analyze_existing':
            proposal = task.output.get('proposal') or {}
            for risk in (proposal.get('specification') or {}).get('risks', [])[:2]:
                facts.append(f"Proposed risk ({risk['impact']} impact): {short_finding(risk['description'])}")
        elif task.capability == 'rag.answer' and task.output.get('status') != 'no_evidence':
            facts.append(short_finding(task.output.get('answer')))
    facts = list(dict.fromkeys(filter(None, map(line, facts))))[:6]
    if not facts:
        return sections
    if allow_model and summary.status == 'done' and len(facts) >= 3 and len({task.agent for task in summary.completed}) > 1:
        facts = prioritize_findings(public_text(summary.request, limit=400), facts)
    return [*sections, '### Key findings\n\n' + '\n'.join(f'- {fact}' for fact in facts[:3])]


def summary_sections(summary, *, allow_model=False):
    count_only = len(summary.plan.tasks) == 1 and count_request(summary.request)
    assignments = {}
    assigned_recommendations = set()
    for task in summary.completed:
        if task.capability != 'matching.assign_project_member':
            continue
        result = task.output or {}
        project_id = result.get('project_id')
        if type(project_id) is not int:
            continue
        assignments[project_id] = assignments.get(project_id, 0) + 1
        if type(result.get('recommendation_id')) is int:
            assigned_recommendations.add(result['recommendation_id'])
    completed = [
        task for task in summary.completed
        if task.capability != 'matching.assign_project_member'
        and not (
            task.capability == 'matching.update_recommendation_status'
            and ((task.output or {}).get('recommendation') or {}).get('id') in assigned_recommendations
        )
    ]
    displayed = [task for index, task in enumerate(completed)
                 if index < 4 or task.capability == 'research.search']
    sections = final_analysis(summary, allow_model=allow_model)
    active_lookups = {task.task_id for task in summary.plan.tasks
                      if task.capability == 'database.list_projects' and task.inputs.get('status') == 'active'}
    sections.extend(
        f"Total active projects: {task.output['total']}."
        if count_only and task.task_id in active_lookups else completed_finding(task, count_only=count_only)
        for task in displayed
    )
    for project_id, count in sorted(assignments.items()):
        sections.append(f"Assigned {count} employee{'s' if count != 1 else ''} to project #{project_id}.")
    if len(completed) > len(displayed):
        sections.append(f"{len(completed) - len(displayed)} other tasks completed.")
    for tasks, label in ((summary.failed, 'Failed'), (summary.blocked, 'Blocked')):
        if tasks:
            reasons = [f"{task.capability} ({task.error.code.replace('_', ' ')})" for task in tasks[:3]]
            extra = f", plus {len(tasks) - 3} more" if len(tasks) > 3 else ''
            sections.append(f"{label}: {', '.join(reasons)}{extra}.")
    if summary.failed or summary.blocked:
        retryable = retryable_task_ids({'results': {task.task_id: task for task in summary.failed}})
        sections.append('A temporary provider failure interrupted part of this workflow.'
                        if retryable else 'Review Agent Activity for the failed or blocked steps.')
    elif any(task.capability == 'project.plan' for task in summary.completed) and not any(
        task.capability == 'database.create_project' for task in summary.completed
    ):
        sections.append('Review the specification in Agent Activity before deciding whether to save it.')
    return sections or ['The workflow ended without any task results.']


def stream_summary(run, summary):
    sections = [public_text(section, limit=32000) for section in summary_sections(summary, allow_model=True)]
    response = '\n\n'.join(section for section in sections if section) or 'No task results were available.'
    for chunk in re.findall(r'\S+(?:\s+\S+){0,23}\s*', response):
        if WorkspaceRun.objects.filter(pk=run.pk, cancel_requested=True).exists():
            raise RunCancelled()
        append_event(run, 'response.delta', text=chunk)
    return response

@transaction.atomic
def finish(run, status, text, *, code=None, entity_choices=None, retry_task_ids=(), suggested_actions=None, metrics=None):
    run = WorkspaceRun.objects.select_for_update().get(pk=run.pk)
    if run.status not in ACTIVE:
        return
    if run.cancel_requested:
        status, text, code = (WorkspaceRun.Status.CANCELLED,
                              'The run was cancelled. Actions already started may have completed.', None)
        retry_task_ids, suggested_actions = (), None
    if retry_task_ids and run.events.filter(event_type='run.retry_queued').count() >= RETRY_BUDGET:
        retry_task_ids = ()
    run.status = status
    run.finished_at = timezone.now()
    run.save(update_fields=['status', 'finished_at'])
    message, _ = WorkspaceMessage.objects.update_or_create(
        conversation_id=run.conversation_id, client_id=message_id(run, 'assistant'),
        defaults={'role': 'assistant', 'content': text},
    )
    append_event(run, f'run.{status}',
                 message_id=str(message.client_id), text=text, error_code=code,
                 **({'retry_task_ids': retry_task_ids} if retry_task_ids else {}),
                 **({'suggested_actions': suggested_actions} if suggested_actions else {}),
                 **({'metrics': metrics} if metrics else {}),
                 **({'entity_choices': entity_choices}
                    if entity_choices and status == WorkspaceRun.Status.COMPLETED else {}))


@transaction.atomic
def change_run(conversation_id, run_id, action, *, approval_id=None, can_decide=False):
    if action == 'retry':
        WorkspaceConversation.objects.select_for_update().only('id').get(pk=conversation_id)
    run = WorkspaceRun.objects.select_for_update().get(conversation_id=conversation_id, pk=run_id)
    if action == 'retry':
        if run.conversation.runs.exclude(pk=run.pk).filter(created_at__gte=run.created_at).exists():
            raise RunConflict('Only the latest workflow in this conversation can be retried.')
        latest = run.events.order_by('-id').first()
        if run.status == WorkspaceRun.Status.QUEUED and latest and latest.event_type == 'run.retry_queued':
            return run
        task_ids = latest.data.get('retry_task_ids') if latest else None
        if (run.status not in {WorkspaceRun.Status.COMPLETED, WorkspaceRun.Status.FAILED}
                or run.cancel_requested or not task_ids):
            raise RunConflict('This workflow has no retryable failures.')
        run.status = WorkspaceRun.Status.QUEUED
        run.finished_at = None
        run.approval_decision = None
        run.save(update_fields=['status', 'finished_at', 'approval_decision'])
        append_event(run, 'run.retry_queued', task_ids=task_ids)
        return run
    if action == 'cancel':
        if run.cancel_requested:
            return run
        if run.status not in ACTIVE:
            raise RunConflict('This run has already finished.')
        run.cancel_requested = True
        run.save(update_fields=['cancel_requested'])
        append_event(run, 'run.cancel_requested')
        if run.status != WorkspaceRun.Status.RUNNING:
            finish(run, WorkspaceRun.Status.CANCELLED, '')
            run.refresh_from_db()
        return run
    if not can_decide:
        raise PermissionError('The current role cannot decide approvals.')
    approved = action == 'approve'
    if run.cancel_requested or run.approval_id != approval_id:
        raise RunConflict('No matching approval is pending.')
    if run.approval_decision is approved:
        return run
    if run.status != WorkspaceRun.Status.WAITING:
        raise RunConflict('No matching approval is pending.')
    run.approval_decision = approved
    run.status = WorkspaceRun.Status.QUEUED
    run.save(update_fields=['approval_decision', 'status'])
    append_event(run, 'approval.decision_queued', approval_id=approval_id, approved=approved)
    return run


@transaction.atomic
def pause_for_approval(run, pending):
    proposal = ApprovalRequest.model_validate(pending)
    run = WorkspaceRun.objects.select_for_update().get(pk=run.pk)
    if run.cancel_requested:
        raise RunCancelled()
    if (proposal.execution_id, proposal.user_id, proposal.company_id) != (
        run.id.hex, run.conversation.user_id, run.conversation.company_id,
    ):
        raise RunConflict('Approval is outside the active run.')
    run.status = WorkspaceRun.Status.WAITING
    run.approval_id = proposal.approval_id
    run.approval_decision = None
    run.save(update_fields=['status', 'approval_id', 'approval_decision'])
    append_event(run, 'approval_requested', approval_id=proposal.approval_id, status='pending',
                 task_id=proposal.task_id, capability=proposal.capability, summary=proposal.summary,
                 review=proposal.review, expires_at=proposal.expires_at)


def general_history(run):
    turns = list(run.conversation.runs.filter(
        created_at__lt=run.created_at, status=WorkspaceRun.Status.COMPLETED,
    ).order_by('-created_at', '-pk')[:HISTORY_TURNS])
    general_ids = set(WorkspaceRunEvent.objects.filter(
        run__in=turns, event_type=GENERAL_EVENT,
    ).values_list('run_id', flat=True))
    pairs = [(message_id(turn, 'user'), message_id(turn, 'assistant'))
             for turn in turns if turn.pk in general_ids]
    messages = {row.client_id: (row.role, public_text(row.content, limit=1100))
                for row in run.conversation.messages.filter(client_id__in=[key for pair in pairs for key in pair])}
    return select_history(run.prompt, [[messages[key] for key in pair]
                                       for pair in pairs if all(key in messages for key in pair)])


def historical_evidence(run, membership, *, immediate):
    capabilities, _ = workspace_grants(membership)
    turns = run.conversation.runs.filter(created_at__lt=run.created_at,
                                         status=WorkspaceRun.Status.COMPLETED)
    turns = turns.order_by('-created_at', '-pk').values('pk')[:HISTORY_TURNS]
    events = WorkspaceRunEvent.objects.filter(
        conversation_id=run.conversation_id, run_id__in=turns, event_type='agent_result', data__status='done',
        data__capability__in=capabilities & READ_CAPABILITIES,
    ).select_related('run').order_by('-id')[:48]
    return select_evidence(run.prompt, events, public_text, immediate=immediate)


def execute_general_turn(run):
    if run.approval_decision is not None or run.events.filter(event_type='run.retry_queued').exists():
        return False, {}
    previous = run.conversation.runs.filter(created_at__lt=run.created_at).order_by('-created_at').first()
    prior_general = bool(previous and previous.events.filter(
        Q(data__historical_evidence=False) | Q(data__historical_evidence__isnull=True),
        event_type=GENERAL_EVENT,
    ).exists())
    pending = WorkspaceRunEvent.objects.filter(
        conversation_id=run.conversation_id, event_type='planner_decision', run__created_at__lt=run.created_at,
    ).order_by('-id').values_list('data__status', flat=True).first() == 'clarification'
    prior_workspace = bool(previous and not prior_general)
    route = conversational_route(run.prompt, prior_general=prior_general,
                                 prior_workspace=prior_workspace, pending=pending)
    if route == 'workspace':
        return False, {}
    membership = CompanyUser.objects.filter(company_id=run.conversation.company_id,
                                            user_id=run.conversation.user_id,
                                            user__is_active=True).only('role').first()
    if membership is None:
        finish(run, WorkspaceRun.Status.FAILED, 'Access to this workspace is unavailable.', code='workspace_unavailable')
        return True, {}

    def ensure_running():
        if not WorkspaceRun.objects.filter(pk=run.pk, cancel_requested=False, status='running').exists():
            raise RunCancelled()

    ensure_running()
    if route == 'general':
        append_event(run, GENERAL_EVENT)
    secrets = tuple(public_secrets())
    tail = max(map(len, secrets), default=0) + 24
    raw = ''
    sent = ''
    error = None
    handoff = False
    text = run.prompt.strip()
    new_topic = NEW_TOPIC.match(text)
    history = general_history(run) if previous and route == 'semantic' and not new_topic else []
    evidence = []
    references_history = FOLLOWUP.search(text) or HISTORICAL_REFERENCE.search(text)
    if (previous and route == 'semantic' and not pending and not new_topic and not conversational_intent(text)
            and not (previous.status == WorkspaceRun.Status.FAILED and references_history)):
        evidence = historical_evidence(
            run, membership,
            immediate=bool(references_history or RESULT_ANALYSIS.search(text)
                           or (prior_workspace and len(text.split()) <= 8)),
        )
    with capture_usage() as usage, openrouter_budget():
        try:
            answer = stream_answer(
                public_text(run.prompt, limit=4000), history,
                semantic=route == 'semantic', prior_workspace=prior_workspace, pending=pending,
                evidence=evidence,
            )
            for chunk in answer:
                ensure_running()
                if route == 'semantic' and not raw:
                    append_event(run, GENERAL_EVENT, historical_evidence=bool(evidence))
                raw += chunk
                safe = redact_text(raw, secrets)[:32000]
                stable = safe[:-tail]
                if stable.startswith(sent) and len(stable) - len(sent) >= 24:
                    append_event(run, 'response.delta', text=stable[len(sent):])
                    sent = stable
                if len(raw) >= 32000:
                    break
        except PROVIDER_EXCEPTIONS as exc:
            _, error, _ = provider_failure(exc)
        except ImproperlyConfigured:
            error = 'provider_configuration'
        except InvalidHandoff:
            error = 'invalid_conversation_route'
        except WorkspaceHandoff:
            handoff = True
    ensure_running()
    if handoff:
        append_event(run, 'conversation.workspace_handoff')
        return False, summarize_usage(usage, {}, default_zero=True)
    final = redact_text(raw, secrets)[:32000]
    if final.startswith(sent) and final[len(sent):]:
        append_event(run, 'response.delta', text=final[len(sent):])
    metrics = summarize_usage(usage, {})
    metrics['duration_ms'] = (timezone.now() - run.created_at).total_seconds() * 1000
    if error or not final.strip():
        notice = 'The conversation service could not finish the response. Please try again.'
        finish(run, WorkspaceRun.Status.FAILED, f'{final.rstrip()}\n\n{notice}'.strip(),
               code=error or 'empty_response', metrics=metrics)
    else:
        finish(run, WorkspaceRun.Status.COMPLETED, final, metrics=metrics)
    return True, {}


def execute_claimed_run(run):
    def public_presentation(value):
        if isinstance(value, dict):
            return {key: public_text(item, limit=32000) if key == 'research_markdown' and isinstance(item, str)
                    else public_presentation(item) for key, item in value.items()}
        if isinstance(value, list):
            return [public_presentation(item) for item in value]
        return public_text(value) if isinstance(value, str) else value

    def record(event):
        # Emit terminal state only after the transcript write is durable.
        if event['type'] not in {'execution_failed', 'execution_completed', 'approval_requested'}:
            data = event['data']
            if event['type'] == 'agent_result' and data.get('presentation'):
                data = {**data, 'presentation': public_presentation(data['presentation'])}
            append_event(run, event['type'], task_id=event['task_id'], status=event['status'], **data)

    try:
        handled, routing_usage = execute_general_turn(run)
        if handled:
            return
        state = execute_graph(run, record)
        if WorkspaceRun.objects.filter(pk=run.pk, cancel_requested=True).exists():
            raise RunCancelled()
        if state.get('pending_approvals'):
            pause_for_approval(run, state['pending_approvals'][0])
            return
        decision = state['decision']
        summary = state.get('execution_summary')
        metrics = workflow_metrics(state, duration_ms=(timezone.now() - run.created_at).total_seconds() * 1000,
                                   additional_usage=routing_usage)
        if decision.outcome == 'planning_error':
            finish(run, WorkspaceRun.Status.FAILED,
                   public_text(decision.response) or 'The Supervisor could not complete this run.',
                   code='execution_failed', metrics=metrics)
            return
        if not summary:
            choices = (state.get('pending_request') or {}).get('entity_choices')
            finish(run, WorkspaceRun.Status.COMPLETED, public_text(state['final_response']) or 'No response was available.',
                   entity_choices=public_presentation(choices) if choices else None, metrics=metrics,
                   suggested_actions=state.get('suggested_actions'))
            return
        with capture_usage() as synthesis_usage:
            text = stream_summary(run, summary)
        if synthesis_usage:
            metadata = state.get('metadata', {})
            prior = metadata.get('prior_attempt_metrics', [])
            if routing_usage:
                state = {**state, 'metadata': {**metadata, 'prior_attempt_metrics': [
                    *prior, {'usage_metrics': routing_usage},
                ]}}
            metrics = workflow_metrics(
                state, duration_ms=(timezone.now() - run.created_at).total_seconds() * 1000,
                additional_usage=summarize_usage(synthesis_usage, {}),
            )
        retry = retryable_task_ids(state)
        if summary.status == 'failed':
            finish(run, WorkspaceRun.Status.FAILED, text, code='execution_failed', retry_task_ids=retry,
                   metrics=metrics)
        else:
            finish(run, WorkspaceRun.Status.COMPLETED, text, retry_task_ids=retry,
                   suggested_actions=state.get('suggested_actions'), metrics=metrics)
    except RunCancelled:
        finish(run, WorkspaceRun.Status.CANCELLED, '')
    except WorkspaceRun.DoesNotExist:
        return
    except Exception as exc:
        logger.error('Workspace run failed (%s)', type(exc).__name__)
        finish(run, WorkspaceRun.Status.FAILED, 'The Supervisor could not complete this run.', code='execution_interrupted')
