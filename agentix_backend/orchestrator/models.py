from uuid import uuid4

from django.conf import settings
from django.db import models

from companies.models import Company
from projects.models import Project


class ProjectCreationReceipt(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        COMMITTED = 'committed', 'Committed'

    id = models.BigAutoField(primary_key=True)
    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name='project_creation_receipts',
    )
    project = models.OneToOneField(
        Project,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='creation_receipt',
    )
    thread_id = models.CharField(max_length=255)
    execution_id = models.CharField(max_length=255)
    task_id = models.CharField(max_length=80)
    operation_key = models.CharField(max_length=64)
    canonical_payload = models.JSONField()
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'project_creation_receipts'
        constraints = [
            models.UniqueConstraint(
                fields=('company', 'operation_key'),
                name='unique_company_project_creation_operation',
            )
        ]


class DatabaseMutationReceipt(models.Model):
    """Durable idempotency receipts for Supervisor database mutations."""

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        COMMITTED = 'committed', 'Committed'

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name='database_mutation_receipts',
    )
    thread_id = models.CharField(max_length=255)
    execution_id = models.CharField(max_length=255)
    task_id = models.CharField(max_length=80)
    capability = models.CharField(max_length=80)
    operation_key = models.CharField(max_length=64)
    canonical_payload = models.JSONField()
    result_payload = models.JSONField(null=True, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'database_mutation_receipts'
        constraints = [
            models.UniqueConstraint(
                fields=('company', 'operation_key'),
                name='unique_company_database_mutation_operation',
            )
        ]


class WorkspaceConversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    company = models.ForeignKey(Company, on_delete=models.CASCADE)
    title = models.CharField(max_length=160)
    title_is_manual = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['user', 'company', '-created_at', '-id'], name='workspace_conversation_scope')]


class WorkspaceMessage(models.Model):
    class Role(models.TextChoices):
        USER = 'user', 'User'
        ASSISTANT = 'assistant', 'Demo assistant'

    conversation = models.ForeignKey(WorkspaceConversation, on_delete=models.CASCADE, related_name='messages')
    client_id = models.UUIDField()
    role = models.CharField(max_length=9, choices=Role.choices)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['conversation', '-id'], name='workspace_message_history')]
        constraints = [models.UniqueConstraint(fields=['conversation', 'client_id'], name='workspace_message_client_id')]


class WorkspaceRun(models.Model):
    class Status(models.TextChoices):
        QUEUED = 'queued', 'Queued'
        RUNNING = 'running', 'Running'
        WAITING = 'waiting', 'Waiting for approval'
        CANCELLED = 'cancelled', 'Cancelled'
        COMPLETED = 'completed', 'Completed'
        FAILED = 'failed', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    conversation = models.ForeignKey(WorkspaceConversation, on_delete=models.CASCADE, related_name='runs')
    request_id = models.UUIDField()
    prompt = models.CharField(max_length=4000)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.QUEUED)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True)
    approval_id = models.CharField(max_length=64, blank=True)
    approval_decision = models.BooleanField(null=True)
    cancel_requested = models.BooleanField(default=False)

    class Meta:
        indexes = [models.Index(fields=['status', 'created_at'], name='workspace_run_queue')]
        constraints = [
            models.UniqueConstraint(fields=['conversation', 'request_id'], name='workspace_run_request'),
            models.UniqueConstraint(fields=['conversation'], condition=models.Q(status__in=['queued', 'running', 'waiting']),
                                    name='workspace_one_active_run'),
        ]


class WorkspaceRunEvent(models.Model):
    run = models.ForeignKey(WorkspaceRun, on_delete=models.CASCADE, related_name='events')
    conversation = models.ForeignKey(WorkspaceConversation, on_delete=models.CASCADE)
    event_type = models.CharField(max_length=80)
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['conversation', 'id'], name='workspace_event_replay')]
