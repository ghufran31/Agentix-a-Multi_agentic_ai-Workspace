from hashlib import sha256
import json
from decimal import Decimal, ROUND_HALF_UP

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q

from agents.models import AIAgent
from orchestrator.agents.matching.capability_schemas import (
    AssignProjectMemberOutput,
    RecommendationListOutput,
    RecommendationRecord,
    RemoveProjectMemberOutput,
    SaveRecommendationsOutput,
    UpdateRecommendationStatusOutput,
)
from orchestrator.ml_engine.eligibility import eligibility
from orchestrator.models import DatabaseMutationReceipt
from projects.models import Project, ProjectMember
from recommendations.models import Recommendation
from workforce.models import Employee

from .permissions import database_context


MATCHING_READ_CAPABILITIES = {'matching.list_recommendations'}
MATCHING_MUTATION_CAPABILITIES = {
    'matching.save_recommendations',
    'matching.update_recommendation_status',
    'matching.assign_project_member',
    'matching.remove_project_member',
}
MATCHING_CAPABILITIES = MATCHING_READ_CAPABILITIES | MATCHING_MUTATION_CAPABILITIES

_OUTPUT_SCHEMAS = {
    'matching.save_recommendations': SaveRecommendationsOutput,
    'matching.list_recommendations': RecommendationListOutput,
    'matching.update_recommendation_status': UpdateRecommendationStatusOutput,
    'matching.assign_project_member': AssignProjectMemberOutput,
    'matching.remove_project_member': RemoveProjectMemberOutput,
}


def _failure(code, message):
    from .specialist_dispatch import DispatchFailure

    return DispatchFailure(code, message)


def _scope(context):
    user = get_user_model().objects.filter(pk=context.user_id, is_active=True).first()
    if user is None:
        raise PermissionDenied('Active authentication is required.')
    return database_context(user, context.company_id, read_only=False)


def _project(scope, project_id, *, lock=False):
    query = Project.objects.filter(company=scope.company, pk=project_id)
    if lock:
        query = query.select_for_update()
    project = query.first()
    if project is None:
        raise _failure('not_found', 'Project was not found in the authorized company.')
    return project


def _recommendation(scope, project_id, recommendation_id, *, lock=False):
    query = Recommendation.objects.filter(
        project_id=project_id,
        project__company=scope.company,
    )
    if lock:
        query = query.select_for_update(of=('self',))
    recommendation = query.select_related(
        'project', 'employee__department', 'employee__ai_profile', 'ai_agent',
    ).filter(pk=recommendation_id).first()
    if recommendation is None:
        raise _failure(
            'not_found',
            'Recommendation was not found in the authorized project.',
        )
    return recommendation


def _recommendation_for_assignment(scope, project_id, inputs, *, lock=False):
    if inputs.recommendation_id is not None:
        return _recommendation(
            scope, project_id, inputs.recommendation_id, lock=lock,
        )
    query = Recommendation.objects.filter(
        project_id=project_id,
        project__company=scope.company,
        employee_id=inputs.employee_id,
        status__in=('pending', 'approved'),
    ).select_related(
        'project', 'employee__department', 'employee__ai_profile', 'ai_agent',
    ).order_by('rank', 'pk')
    if lock:
        query = query.select_for_update(of=('self',))
    records = list(query)
    recommendation = next(
        (item for item in records if item.status == 'approved'),
        records[0] if records else None,
    )
    if recommendation is None:
        raise _failure(
            'not_found',
            'No saved recommendation exists for this employee and project.',
        )
    return recommendation


def _member(scope, project_id, member_id, *, lock=False):
    query = ProjectMember.objects.filter(
        project_id=project_id,
        project__company=scope.company,
    )
    if lock:
        query = query.select_for_update(of=('self',))
    member = query.select_related(
        'project', 'employee__department', 'ai_agent',
    ).filter(pk=member_id).first()
    if member is None:
        raise _failure(
            'not_found',
            'Project member was not found in the authorized project.',
        )
    return member


def _record(recommendation):
    return RecommendationRecord(
        id=recommendation.pk,
        project_id=recommendation.project_id,
        employee_id=recommendation.employee_id,
        ai_agent_id=recommendation.ai_agent_id,
        recommended_role=recommendation.recommended_role,
        score=format(recommendation.score, 'f'),
        rank=recommendation.rank,
        reason=recommendation.reason,
        status=recommendation.status,
        created_at=recommendation.created_at.isoformat(),
    ).model_dump(mode='json')


def _member_record(project_member, recommendation_id):
    return {
        'project_id': project_member.project_id,
        'project_member_id': project_member.pk,
        'recommendation_id': recommendation_id,
        'employee_id': project_member.employee_id,
        'ai_agent_id': project_member.ai_agent_id,
        'role': project_member.role,
        'member_type': project_member.member_type,
        'status': project_member.status,
        'duplicate_recovered': False,
    }


def _employee_for_project(scope, project, employee_id, *, lock=False):
    query = Employee.objects.filter(
        pk=employee_id,
        department__company=scope.company,
    ).select_related('department', 'ai_profile').prefetch_related(
        'skill_assignments__skill',
    )
    if lock:
        query = query.select_for_update(of=('self',))
    employee = query.first()
    if employee is None:
        raise _failure(
            'not_found',
            'Employee was not found in the authorized company.',
        )
    eligible, _, _ = eligibility(employee, project)
    if eligible is not True:
        raise _failure(
            'candidate_ineligible',
            'The employee is no longer eligible for this project.',
        )
    return employee


def _candidate_review(scope, project, ranking, *, lock=False):
    candidate_reviews = []
    for candidate in ranking.candidates:
        employee = _employee_for_project(
            scope, project, candidate.employee_id, lock=lock,
        )
        candidate_reviews.append({
            'employee_id': employee.pk,
            'rank': candidate.rank,
            'score': format(
                Decimal(str(candidate.model_score)).quantize(
                    Decimal('0.00001'), rounding=ROUND_HALF_UP,
                ),
                'f',
            ),
            'eligible': True,
        })
    return candidate_reviews


def _review_scope(scope, capability, inputs, *, lock=False):
    if capability == 'matching.save_recommendations':
        ranking = inputs.ranking
        if not ranking.success or ranking.metadata is None or not ranking.metadata.complete:
            raise _failure('invalid_ranking', 'A complete verified ranking is required.')
        project = _project(scope, ranking.metadata.project_id, lock=lock)
        candidates = _candidate_review(scope, project, ranking, lock=lock)
        existing = {}
        for item in Recommendation.objects.filter(
            project=project,
            employee_id__in=[candidate.employee_id for candidate in ranking.candidates],
        ).order_by('rank', 'pk'):
            existing.setdefault(item.employee_id, item)
        for candidate in candidates:
            recommendation = existing.get(candidate['employee_id'])
            candidate['existing_recommendation_id'] = (
                recommendation.pk if recommendation else None
            )
            candidate['existing_recommendation_status'] = (
                recommendation.status if recommendation else None
            )
        return {
            'operation': 'save ranked employee recommendations',
            'project_id': project.pk,
            'project_name': project.name,
            'ranked_count': len(candidates),
            'model_artifact': ranking.metadata.model_artifact,
            'score_semantics': ranking.metadata.score_semantics,
            'candidates': candidates,
            'confirmation_required': False,
        }

    if capability == 'matching.update_recommendation_status':
        _project(scope, inputs.project_id, lock=lock)
        recommendation = _recommendation(
            scope, inputs.project_id, inputs.recommendation_id, lock=lock,
        )
        return {
            'operation': 'update recommendation status',
            'project_id': recommendation.project_id,
            'recommendation_id': recommendation.pk,
            'candidate': {
                'employee_id': recommendation.employee_id,
                'ai_agent_id': recommendation.ai_agent_id,
            },
            'current_status': recommendation.status,
            'proposed_status': inputs.status,
            'confirmation_required': False,
        }

    if capability == 'matching.assign_project_member':
        _project(scope, inputs.project_id, lock=lock)
        recommendation = _recommendation_for_assignment(
            scope, inputs.project_id, inputs, lock=lock,
        )
        candidate_filter = (
            Q(employee_id=recommendation.employee_id)
            if recommendation.employee_id is not None
            else Q(ai_agent_id=recommendation.ai_agent_id)
        )
        return {
            'operation': 'assign approved recommendation to project',
            'project_id': recommendation.project_id,
            'project_name': recommendation.project.name,
            'recommendation_id': recommendation.pk,
            'recommendation_status': recommendation.status,
            'candidate': {
                'employee_id': recommendation.employee_id,
                'ai_agent_id': recommendation.ai_agent_id,
            },
            'role': inputs.role if inputs.role is not None else recommendation.recommended_role,
            'already_assigned': ProjectMember.objects.filter(
                project_id=recommendation.project_id,
            ).filter(candidate_filter).exists(),
            'confirmation_required': False,
        }

    if capability == 'matching.remove_project_member':
        _project(scope, inputs.project_id, lock=lock)
        member = _member(
            scope, inputs.project_id, inputs.project_member_id, lock=lock,
        )
        return {
            'operation': 'remove project member',
            'project_id': member.project_id,
            'project_member_id': member.pk,
            'candidate': {
                'employee_id': member.employee_id,
                'ai_agent_id': member.ai_agent_id,
            },
            'role': member.role,
            'member_type': member.member_type,
            'status': member.status,
            'warning': 'This permanently removes the project-member assignment.',
            'confirmation_required': True,
        }

    raise _failure('unknown_capability', 'The matching operation is not registered.')


def matching_approval_review(capability, inputs, context, *, lock=False):
    scope = _scope(context)
    scope.require_write()
    return _review_scope(scope, capability, inputs, lock=lock)


def _execute(capability, inputs, scope):
    if capability == 'matching.save_recommendations':
        ranking = inputs.ranking
        if not ranking.success or ranking.metadata is None or not ranking.metadata.complete:
            raise _failure('invalid_ranking', 'A complete verified ranking is required.')
        project = _project(scope, ranking.metadata.project_id, lock=True)
        employees = {
            item.pk: item for item in Employee.objects.filter(
                pk__in=[candidate.employee_id for candidate in ranking.candidates],
                department__company=scope.company,
            ).select_related('department', 'ai_profile').prefetch_related(
                'skill_assignments__skill',
            ).order_by('pk').select_for_update(of=('self',))
        }
        existing = {}
        for item in Recommendation.objects.filter(
            project=project,
            employee_id__in=[candidate.employee_id for candidate in ranking.candidates],
        ).select_for_update(of=('self',)).order_by('rank', 'pk'):
            existing.setdefault(item.employee_id, item)
        recommendation_ids = []
        saved_count = 0
        reused_count = 0
        for candidate in ranking.candidates:
            employee = employees.get(candidate.employee_id)
            if employee is None:
                raise _failure(
                    'not_found',
                    'A ranked employee was not found in the authorized company.',
                )
            eligible, _, _ = eligibility(employee, project)
            if eligible is not True:
                raise _failure(
                    'candidate_ineligible',
                    'A ranked employee is no longer eligible for this project.',
                )
            recommendation = existing.get(candidate.employee_id)
            if recommendation is None:
                score = Decimal(str(candidate.model_score)).quantize(
                    Decimal('0.00001'), rounding=ROUND_HALF_UP,
                )
                recommendation = Recommendation.objects.create(
                    project=project,
                    employee=employee,
                    recommended_role=employee.ai_profile.job_title,
                    score=score,
                    rank=candidate.rank,
                    reason=candidate.explanation,
                )
                existing[candidate.employee_id] = recommendation
                saved_count += 1
            else:
                reused_count += 1
            recommendation_ids.append(recommendation.pk)
        return SaveRecommendationsOutput(
            project_id=project.pk,
            recommendation_ids=recommendation_ids,
            saved_count=saved_count,
            reused_count=reused_count,
        ).model_dump(mode='json')

    if capability == 'matching.list_recommendations':
        project = _project(scope, inputs.project_id)
        query = Recommendation.objects.filter(project=project).select_related(
            'employee', 'ai_agent',
        )
        if inputs.status is not None:
            query = query.filter(status__iexact=inputs.status)
        total = query.count()
        records = [
            _record(item) for item in
            query.order_by('rank', 'id')[inputs.offset:inputs.offset + inputs.limit]
        ]
        return RecommendationListOutput(
            project_id=project.pk,
            recommendations=records,
            total=total,
            offset=inputs.offset,
            limit=inputs.limit,
        ).model_dump(mode='json')

    if capability == 'matching.update_recommendation_status':
        _project(scope, inputs.project_id, lock=True)
        recommendation = _recommendation(
            scope, inputs.project_id, inputs.recommendation_id, lock=True,
        )
        recommendation.status = inputs.status
        recommendation.save(update_fields=('status',))
        return UpdateRecommendationStatusOutput(
            recommendation=_record(recommendation),
        ).model_dump(mode='json')

    if capability == 'matching.assign_project_member':
        project = _project(scope, inputs.project_id, lock=True)
        recommendation = _recommendation_for_assignment(
            scope, project.pk, inputs, lock=True,
        )
        if recommendation.status != 'approved':
            raise _failure(
                'recommendation_not_approved',
                'Only an approved recommendation can be assigned.',
            )
        if recommendation.employee_id is not None:
            employee = _employee_for_project(
                scope, project, recommendation.employee_id, lock=True,
            )
            ai_agent = None
            member_type = 'employee'
        else:
            ai_agent = AIAgent.objects.select_for_update().filter(
                pk=recommendation.ai_agent_id,
                company=scope.company,
                status__iexact='active',
            ).first()
            if ai_agent is None:
                raise _failure(
                    'candidate_ineligible',
                    'The AI agent is not active in the authorized company.',
                )
            employee = None
            member_type = 'ai_agent'
        duplicate = ProjectMember.objects.filter(project=project)
        duplicate = duplicate.filter(
            employee=employee,
        ) if employee is not None else duplicate.filter(ai_agent=ai_agent)
        if duplicate.exists():
            raise _failure(
                'already_assigned',
                'The approved candidate is already assigned to this project.',
            )
        member = ProjectMember.objects.create(
            project=project,
            employee=employee,
            ai_agent=ai_agent,
            role=inputs.role if inputs.role is not None else recommendation.recommended_role,
            member_type=member_type,
        )
        return AssignProjectMemberOutput.model_validate(
            _member_record(member, recommendation.pk), strict=True,
        ).model_dump(mode='json')

    if capability == 'matching.remove_project_member':
        _project(scope, inputs.project_id, lock=True)
        member = _member(
            scope, inputs.project_id, inputs.project_member_id, lock=True,
        )
        member_id = member.pk
        project_id = member.project_id
        member.delete()
        return RemoveProjectMemberOutput(
            project_id=project_id,
            project_member_id=member_id,
            removed=True,
        ).model_dump(mode='json')

    raise _failure('unknown_capability', 'The matching operation is not registered.')


def _receipt_key(context, capability):
    encoded = json.dumps(
        [
            context.company_id,
            context.thread_id,
            context.execution_id,
            context.task_id,
            capability,
        ],
        separators=(',', ':'),
        ensure_ascii=True,
    )
    return sha256(encoded.encode('utf-8')).hexdigest()


def execute_matching_capability(capability, inputs, context, *, approval=None):
    scope = _scope(context)
    if capability in MATCHING_MUTATION_CAPABILITIES:
        scope.require_write()
        if 'approvals.decide' not in context.permissions:
            raise PermissionDenied('Approval authority is required for matching writes.')
        if not context.thread_id or not context.execution_id or not context.task_id:
            raise _failure(
                'idempotency_context_missing',
                'The matching mutation execution identity is missing.',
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
                            'The retry conflicts with the original matching operation.',
                        )
                    if (
                        receipt.status != DatabaseMutationReceipt.Status.COMMITTED
                        or receipt.result_payload is None
                    ):
                        raise _failure(
                            'idempotency_pending',
                            'The original matching operation has not committed.',
                        )
                    recovered = dict(receipt.result_payload)
                    recovered['duplicate_recovered'] = True
                    output = _OUTPUT_SCHEMAS[capability].model_validate(
                        recovered, strict=True,
                    ).model_dump(mode='json')
                    return output, {
                        'provider_used': False,
                        'duplicate_recovered': True,
                        'operation_key': key,
                    }

                current_review = matching_approval_review(
                    capability, inputs, context, lock=True,
                )
                if approval.get('review') != current_review:
                    raise _failure(
                        'approval_stale',
                        'The matching records changed after human review.',
                    )
                result = _OUTPUT_SCHEMAS[capability].model_validate(
                    _execute(capability, inputs, scope), strict=True,
                ).model_dump(mode='json')
                receipt.result_payload = result
                receipt.status = DatabaseMutationReceipt.Status.COMMITTED
                receipt.save(update_fields=('result_payload', 'status', 'updated_at'))
        except IntegrityError:
            raise _failure(
                'conflict',
                'The matching operation conflicts with an existing company record.',
            ) from None
        return result, {
            'provider_used': False,
            'duplicate_recovered': False,
            'operation_key': key,
        }

    result = _OUTPUT_SCHEMAS[capability].model_validate(
        _execute(capability, inputs, scope), strict=True,
    ).model_dump(mode='json')
    return result, {'provider_used': False}
