from datetime import date
from hashlib import sha256
import json

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q

from orchestrator.agents.project.capability_schemas import (
    ProjectSummary,
    ProjectTeamOutput,
    RequirementDeleteOutput,
    RequirementGetOutput,
    RequirementListOutput,
    RequirementMutationOutput,
)
from orchestrator.models import DatabaseMutationReceipt
from projects.models import Project, ProjectRequirement

from .permissions import database_context


PROJECT_READ_CAPABILITIES = {
    'project.list_requirements',
    'project.get_requirement',
    'project.list_team_members',
    'project.analyze_existing',
}
PROJECT_MUTATION_CAPABILITIES = {
    'project.create_requirement',
    'project.update_requirement',
    'project.delete_requirement',
}
PROJECT_CAPABILITIES = PROJECT_READ_CAPABILITIES | PROJECT_MUTATION_CAPABILITIES

_OUTPUT_SCHEMAS = {
    'project.list_requirements': RequirementListOutput,
    'project.get_requirement': RequirementGetOutput,
    'project.list_team_members': ProjectTeamOutput,
    'project.create_requirement': RequirementMutationOutput,
    'project.update_requirement': RequirementMutationOutput,
    'project.delete_requirement': RequirementDeleteOutput,
}
_ANALYSIS_CONTEXT_LIMIT = 20000


def _failure(code, message):
    from .specialist_dispatch import DispatchFailure

    return DispatchFailure(code, message)


def _scope(context, *, read_only):
    user = get_user_model().objects.filter(pk=context.user_id, is_active=True).first()
    if user is None:
        raise PermissionDenied('Active authentication is required.')
    return database_context(user, context.company_id, read_only=read_only)


def _project(scope, project_id, *, lock=False):
    query = Project.objects.filter(company=scope.company, pk=project_id)
    if lock:
        query = query.select_for_update()
    project = query.first()
    if project is None:
        raise _failure('not_found', 'Project was not found in the authorized company.')
    return project


def _requirement(scope, project_id, requirement_id, *, lock=False):
    query = ProjectRequirement.objects.filter(
        project_id=project_id,
        project__company=scope.company,
        pk=requirement_id,
    )
    if lock:
        query = query.select_for_update(of=('self',))
    requirement = query.first()
    if requirement is None:
        raise _failure(
            'not_found',
            'Requirement was not found in the authorized project.',
        )
    return requirement


def _requirement_record(requirement):
    return {
        'id': requirement.pk,
        'project_id': requirement.project_id,
        'requirement': requirement.requirement,
        'required_skills': requirement.required_skills,
        'required_roles': requirement.required_roles,
        'priority': requirement.priority,
        'deadline': requirement.deadline.isoformat() if requirement.deadline else None,
        'created_at': requirement.created_at.isoformat(),
    }


def _project_summary(project):
    return {
        'id': project.pk,
        'name': project.name,
        'description': project.description,
        'status': project.status,
        'priority': project.priority,
        'start_date': project.start_date.isoformat() if project.start_date else None,
        'deadline': project.deadline.isoformat() if project.deadline else None,
    }


def project_analysis_snapshot(inputs, context):
    scope = _scope(context, read_only=True)
    project = _project(scope, inputs.project_id)
    requirements = [
        _requirement_record(row)
        for row in project.requirements.order_by('id')
    ]
    snapshot = {
        'project': _project_summary(project),
        'requirements': requirements,
    }
    encoded = json.dumps(snapshot, ensure_ascii=True, separators=(',', ':'))
    if len(encoded) > _ANALYSIS_CONTEXT_LIMIT:
        raise _failure(
            'project_context_too_large',
            'Project details exceed the analysis limit; narrow the request or review requirements in pages.',
        )
    return (
        ProjectSummary.model_validate(snapshot['project'], strict=True),
        requirements,
        encoded,
    )


def project_approval_review(capability, inputs, context):
    scope = _scope(context, read_only=False)
    scope.require_write()
    project = _project(scope, inputs.project_id)
    payload = inputs.model_dump(mode='json')
    if capability == 'project.create_requirement':
        return {
            'operation': 'create project requirement',
            'project': {'project_id': project.pk, 'name': project.name},
            'changes': {
                key: value for key, value in payload.items() if key != 'project_id'
            },
            'confirmation_required': False,
        }
    if capability in {'project.update_requirement', 'project.delete_requirement'}:
        requirement = _requirement(
            scope, project.pk, inputs.requirement_id,
        )
        review = {
            'operation': (
                'update project requirement'
                if capability == 'project.update_requirement'
                else 'delete project requirement'
            ),
            'project': {'project_id': project.pk, 'name': project.name},
            'target': _requirement_record(requirement),
        }
        if capability == 'project.update_requirement':
            changes = inputs.model_dump(
                mode='json',
                exclude_unset=True,
                exclude={'project_id', 'requirement_id'},
            )
            review['changes'] = changes
            review['confirmation_required'] = False
        else:
            review['warning'] = 'This permanently deletes the selected project requirement.'
            review['confirmation_required'] = True
        return review
    raise _failure('unknown_capability', 'The project operation is not registered.')


def _execute(capability, inputs, scope):
    if capability == 'project.list_requirements':
        project = _project(scope, inputs.project_id)
        query = project.requirements.order_by('id')
        total = query.count()
        rows = query[inputs.offset:inputs.offset + inputs.limit]
        return {
            'project_id': project.pk,
            'requirements': [_requirement_record(row) for row in rows],
            'total': total,
            'limit': inputs.limit,
            'offset': inputs.offset,
        }
    if capability == 'project.get_requirement':
        _project(scope, inputs.project_id)
        requirement = _requirement(
            scope, inputs.project_id, inputs.requirement_id,
        )
        return {'requirement': _requirement_record(requirement)}
    if capability == 'project.list_team_members':
        project = _project(scope, inputs.project_id)
        query = project.members.filter(
            Q(employee__isnull=False, employee__department__company=scope.company)
            | Q(ai_agent__isnull=False, ai_agent__company=scope.company)
        ).select_related('employee__department', 'ai_agent').order_by('id')
        total = query.count()
        rows = query[inputs.offset:inputs.offset + inputs.limit]
        members = []
        for row in rows:
            if row.employee_id is not None:
                candidate_type = 'employee'
                candidate_name = f'{row.employee.first_name} {row.employee.last_name}'
            else:
                candidate_type = 'ai_agent'
                candidate_name = row.ai_agent.name
            members.append({
                'project_member_id': row.pk,
                'employee_id': row.employee_id,
                'ai_agent_id': row.ai_agent_id,
                'candidate_type': candidate_type,
                'candidate_name': candidate_name,
                'role': row.role,
                'member_type': row.member_type,
                'status': row.status,
                'assigned_at': row.assigned_at.isoformat(),
            })
        return {
            'project_id': project.pk,
            'members': members,
            'total': total,
            'limit': inputs.limit,
            'offset': inputs.offset,
        }
    if capability == 'project.create_requirement':
        project = _project(scope, inputs.project_id, lock=True)
        values = inputs.model_dump(exclude={'project_id'})
        if values.get('deadline') is not None:
            values['deadline'] = date.fromisoformat(values['deadline'])
        requirement = ProjectRequirement.objects.create(project=project, **values)
        return {
            'requirement': _requirement_record(requirement),
            'duplicate_recovered': False,
        }
    if capability == 'project.update_requirement':
        _project(scope, inputs.project_id, lock=True)
        requirement = _requirement(
            scope, inputs.project_id, inputs.requirement_id, lock=True,
        )
        values = inputs.model_dump(
            exclude_unset=True,
            exclude={'project_id', 'requirement_id'},
        )
        if values.get('deadline') is not None:
            values['deadline'] = date.fromisoformat(values['deadline'])
        for field, value in values.items():
            setattr(requirement, field, value)
        requirement.save(update_fields=tuple(values))
        return {
            'requirement': _requirement_record(requirement),
            'duplicate_recovered': False,
        }
    if capability == 'project.delete_requirement':
        _project(scope, inputs.project_id, lock=True)
        requirement = _requirement(
            scope, inputs.project_id, inputs.requirement_id, lock=True,
        )
        requirement_id = requirement.pk
        requirement.delete()
        return {
            'project_id': inputs.project_id,
            'requirement_id': requirement_id,
            'deleted': True,
            'duplicate_recovered': False,
        }
    raise _failure('unknown_capability', 'The project operation is not registered.')


def _receipt_key(context, capability):
    encoded = json.dumps([
        context.company_id,
        context.thread_id,
        context.execution_id,
        context.task_id,
        capability,
    ], separators=(',', ':'), ensure_ascii=True)
    return sha256(encoded.encode('utf-8')).hexdigest()


def _validate_result(capability, result):
    return _OUTPUT_SCHEMAS[capability].model_validate(
        result, strict=True,
    ).model_dump(mode='json')


def execute_project_capability(capability, inputs, context, *, approval=None):
    if capability not in _OUTPUT_SCHEMAS:
        raise _failure('unknown_capability', 'The project operation is not registered.')
    mutation = capability in PROJECT_MUTATION_CAPABILITIES
    scope = _scope(context, read_only=not mutation)
    if not mutation:
        result = _validate_result(capability, _execute(capability, inputs, scope))
        return result, {'provider_used': False}

    scope.require_write()
    if 'approvals.decide' not in context.permissions:
        raise PermissionDenied('Approval authority is required for project changes.')
    if not context.thread_id or not context.execution_id or not context.task_id:
        raise _failure(
            'idempotency_context_missing',
            'The project mutation execution identity is missing.',
        )
    expected = {
        'status': 'approved',
        'capability': capability,
        'thread_id': context.thread_id,
        'execution_id': context.execution_id,
        'task_id': context.task_id,
        'user_id': context.user_id,
        'company_id': context.company_id,
        'inputs': inputs.model_dump(mode='json'),
    }
    if not approval or any(approval.get(key) != value for key, value in expected.items()):
        raise _failure(
            'approval_required',
            'The operation requires a matching authenticated approval.',
        )
    payload = {'capability': capability, 'inputs': inputs.model_dump(mode='json')}
    key = _receipt_key(context, capability)
    try:
        with transaction.atomic():
            receipt, created = DatabaseMutationReceipt.objects.select_for_update().get_or_create(
                company=scope.company,
                operation_key=key,
                defaults={
                    'thread_id': context.thread_id,
                    'execution_id': context.execution_id,
                    'task_id': context.task_id,
                    'capability': capability,
                    'canonical_payload': payload,
                },
            )
            if not created:
                if receipt.canonical_payload != payload:
                    raise _failure(
                        'idempotency_conflict',
                        'The retry conflicts with the original project operation.',
                    )
                if (
                    receipt.status != DatabaseMutationReceipt.Status.COMMITTED
                    or receipt.result_payload is None
                ):
                    raise _failure(
                        'idempotency_pending',
                        'The original project operation has not committed.',
                    )
                recovered = dict(receipt.result_payload)
                recovered['duplicate_recovered'] = True
                result = _validate_result(capability, recovered)
                return result, {
                    'provider_used': False,
                    'duplicate_recovered': True,
                    'operation_key': key,
                }

            current_review = project_approval_review(capability, inputs, context)
            if approval.get('review') != current_review:
                raise _failure(
                    'approval_stale',
                    'The project requirement changed after human review.',
                )
            result = _validate_result(
                capability, _execute(capability, inputs, scope),
            )
            receipt.result_payload = result
            receipt.status = DatabaseMutationReceipt.Status.COMMITTED
            receipt.save(update_fields=('result_payload', 'status', 'updated_at'))
    except IntegrityError:
        raise _failure(
            'conflict',
            'The project requirement conflicts with an existing record.',
        ) from None
    return result, {
        'provider_used': False,
        'duplicate_recovered': False,
        'operation_key': key,
    }
