"""PostgreSQL-backed workspace jobs. Redis only notifies connected readers."""
import asyncio
import logging
import re
from uuid import UUID

from asgiref.sync import async_to_sync
from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from redis.exceptions import RedisError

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
from .graph.events import workspace_result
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
    abandoned = conversation.runs.filter(
        status__in=(WorkspaceRun.Status.CANCELLED, WorkspaceRun.Status.FAILED),
        created_at__lt=run.created_at,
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


def public_text(value):
    return redact_text(value, public_secrets()).strip()[:8000]


def short_finding(value):
    if not isinstance(value, str):
        return ''
    text = ' '.join(public_text(value).split())
    return text if len(text) <= 180 else text[:179].rstrip() + '…'


def completed_finding(task):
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
    if task.capability == 'project.list_requirements':
        return f"Retrieved {len(result.get('requirements', []))} of {result.get('total', 0)} project requirements."
    if task.capability == 'project.get_requirement':
        return f"Retrieved project requirement #{result['requirement']['id']}."
    if task.capability == 'project.list_team_members':
        return f"Retrieved {len(result.get('members', []))} of {result.get('total', 0)} project team assignments."
    if task.capability == 'project.create_requirement':
        return f"Project requirement #{result['requirement']['id']} was created."
    if task.capability == 'project.update_requirement':
        return f"Project requirement #{result['requirement']['id']} was updated."
    if task.capability == 'project.delete_requirement':
        return f"Project requirement #{result['requirement_id']} was deleted."
    if task.capability == 'matching.rank':
        ranking = output.get('structured_output', {})
        ranked = ranking.get('candidates', [])
        if not ranked:
            return 'Employee matching returned no ranked candidates.'
        first = ranked[0]
        return f"Ranked {len(ranked)} employees. Employee #{first['employee_id']} ranked first."
    if task.capability == 'research.search':
        findings = (output.get('summary') or {}).get('findings', [])
        claim = short_finding(findings[0].get('claim')) if findings else ''
        source_count = result['source_count']
        source_label = 'source' if source_count == 1 else 'sources'
        return f'Research returned {source_count} {source_label}.' + (f' Key finding: {claim}' if claim else '')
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
    return f"Completed {task.capability}."


def summary_sections(summary):
    sections = [completed_finding(task) for task in summary.completed[:4]]
    if len(summary.completed) > 4:
        sections.append(f"{len(summary.completed) - 4} other tasks completed.")
    for tasks, label in ((summary.failed, 'Failed'), (summary.blocked, 'Blocked')):
        if tasks:
            reasons = [f"{task.capability} ({task.error.code.replace('_', ' ')})" for task in tasks[:3]]
            extra = f", plus {len(tasks) - 3} more" if len(tasks) > 3 else ''
            sections.append(f"{label}: {', '.join(reasons)}{extra}.")
    if summary.failed or summary.blocked:
        sections.append('Review Agent Activity before retrying any incomplete work.')
    elif any(task.capability == 'project.plan' for task in summary.completed) and not any(
        task.capability == 'database.create_project' for task in summary.completed
    ):
        sections.append('Review the specification in Agent Activity before deciding whether to save it.')
    return sections or ['The workflow ended without any task results.']


def stream_summary(run, summary):
    sections = [public_text(section) for section in summary_sections(summary)]
    response = '\n\n'.join(section for section in sections if section) or 'No task results were available.'
    for chunk in re.findall(r'\S+(?:\s+\S+){0,7}\s*', response):
        if WorkspaceRun.objects.filter(pk=run.pk, cancel_requested=True).exists():
            raise RunCancelled()
        append_event(run, 'response.delta', text=chunk)
    return response

@transaction.atomic
def finish(run, status, text, *, code=None):
    run = WorkspaceRun.objects.select_for_update().get(pk=run.pk)
    if run.status not in ACTIVE:
        return
    if run.cancel_requested:
        status, text, code = (WorkspaceRun.Status.CANCELLED,
                              'The run was cancelled. Actions already started may have completed.', None)
    run.status = status
    run.finished_at = timezone.now()
    run.save(update_fields=['status', 'finished_at'])
    message = WorkspaceMessage.objects.create(
        conversation_id=run.conversation_id, client_id=message_id(run, 'assistant'),
        role='assistant', content=text,
    )
    append_event(run, f'run.{status}',
                 message_id=str(message.client_id), text=text, error_code=code)


@transaction.atomic
def change_run(conversation_id, run_id, action, *, approval_id=None, can_decide=False):
    run = WorkspaceRun.objects.select_for_update().get(conversation_id=conversation_id, pk=run_id)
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


def execute_claimed_run(run):
    def public_presentation(value):
        if isinstance(value, dict):
            return {key: public_presentation(item) for key, item in value.items()}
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
        state = execute_graph(run, record)
        if WorkspaceRun.objects.filter(pk=run.pk, cancel_requested=True).exists():
            raise RunCancelled()
        if state.get('pending_approvals'):
            pause_for_approval(run, state['pending_approvals'][0])
            return
        decision = state['decision']
        summary = state.get('execution_summary')
        if decision.outcome == 'planning_error':
            finish(run, WorkspaceRun.Status.FAILED, 'The Supervisor could not complete this run.', code='execution_failed')
            return
        if not summary:
            finish(run, WorkspaceRun.Status.COMPLETED, public_text(state['final_response']) or 'No response was available.')
            return
        text = stream_summary(run, summary)
        if summary.status == 'failed':
            finish(run, WorkspaceRun.Status.FAILED, text, code='execution_failed')
        else:
            finish(run, WorkspaceRun.Status.COMPLETED, text)
    except RunCancelled:
        finish(run, WorkspaceRun.Status.CANCELLED, '')
    except WorkspaceRun.DoesNotExist:
        return
    except Exception as exc:
        logger.error('Workspace run failed (%s)', type(exc).__name__)
        finish(run, WorkspaceRun.Status.FAILED, 'The Supervisor could not complete this run.', code='execution_interrupted')
