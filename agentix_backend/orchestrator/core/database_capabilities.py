from hashlib import sha256
import json
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, F, OuterRef, Q

from agents.models import AIAgent
from agents.serializers import AIAgentSerializer
from orchestrator.models import DatabaseMutationReceipt
from projects.models import Project, ProjectMember
from projects.serializers import ProjectSerializer
from recommendations.models import Recommendation
from workforce.models import (
    Department,
    Employee,
    EmployeeAIProfile,
    EmployeeSkill,
    Skill,
)
from workforce.serializers import (
    DepartmentSerializer,
    EmployeeAIProfileSerializer,
    EmployeeSerializer,
    EmployeeSkillSerializer,
    SkillSerializer,
)

from .permissions import database_context


WORKFORCE_READ_CAPABILITIES = {
    'database.list_employees',
    'database.get_employee',
    'database.get_employee_profile',
    'database.list_employee_skills',
    'database.list_departments',
    'database.get_department',
    'database.list_skills',
    'database.get_skill',
}
PROJECT_READ_CAPABILITIES = {'database.get_project', 'database.list_projects'}
AGENT_READ_CAPABILITIES = {'database.list_ai_agents', 'database.get_ai_agent'}
WORKFORCE_WRITE_CAPABILITIES = {
    'database.create_employee',
    'database.update_employee',
    'database.delete_employee',
    'database.create_employee_profile',
    'database.update_employee_profile',
    'database.delete_employee_profile',
    'database.assign_employee_skill',
    'database.update_employee_skill',
    'database.remove_employee_skill',
    'database.create_department',
    'database.update_department',
    'database.delete_department',
    'database.create_skill',
    'database.update_skill',
    'database.delete_skill',
}
PROJECT_WRITE_CAPABILITIES = {
    'database.update_project',
    'database.delete_project',
}
AGENT_WRITE_CAPABILITIES = {
    'database.create_ai_agent',
    'database.update_ai_agent',
    'database.delete_ai_agent',
}
DATABASE_MUTATION_CAPABILITIES = (
    WORKFORCE_WRITE_CAPABILITIES | PROJECT_WRITE_CAPABILITIES | AGENT_WRITE_CAPABILITIES
)
DATABASE_ADAPTER_CAPABILITIES = (
    (WORKFORCE_READ_CAPABILITIES | PROJECT_READ_CAPABILITIES | AGENT_READ_CAPABILITIES)
    | DATABASE_MUTATION_CAPABILITIES
) - {'database.get_project'}


def _scope(context):
    user = get_user_model().objects.filter(pk=context.user_id, is_active=True).first()
    has_write_grant = bool(context.permissions & frozenset({
        'projects.write', 'workforce.write', 'agents.write',
    }))
    return database_context(user, context.company_id, read_only=not has_write_grant)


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


def _dispatch_failure(code, message):
    from .specialist_dispatch import DispatchFailure

    return DispatchFailure(code, message)


def _not_found(entity):
    raise _dispatch_failure('not_found', f'{entity} was not found in the authorized company.')


def _serializer_save(serializer, **save_kwargs):
    if not serializer.is_valid():
        errors = str(serializer.errors).lower()
        code = 'conflict' if 'unique' in errors or 'already exists' in errors else 'invalid_input'
        raise _dispatch_failure(code, 'The submitted database fields could not be saved.')
    return serializer.save(**save_kwargs)


def _serializer_context(scope):
    return {'request': SimpleNamespace(user=scope.user)}


def _date(value):
    return value.isoformat() if value else None


def _timestamp(value):
    return value.isoformat() if value else ''


def _decimal(value):
    return format(value, 'f') if value is not None else None


def _project_summary(project):
    return {
        'id': project.pk,
        'name': project.name,
        'description': project.description,
        'status': project.status,
        'priority': project.priority,
        'start_date': _date(project.start_date),
        'deadline': _date(project.deadline),
        'created_at': _timestamp(project.created_at),
        'requirement_count': (
            project.requirement_count if hasattr(project, 'requirement_count')
            else project.requirements.count()
        ),
        'member_count': (
            project.member_count if hasattr(project, 'member_count')
            else project.members.count()
        ),
    }


def _project_query(company):
    return Project.objects.filter(company=company).annotate(
        requirement_count=Count('requirements', distinct=True),
        member_count=Count('members', distinct=True),
    )


def _employee_record(employee):
    return {
        'id': employee.pk,
        'department_id': employee.department_id,
        'department_name': employee.department.name,
        'employee_code': employee.employee_code,
        'first_name': employee.first_name,
        'last_name': employee.last_name,
        'email': employee.email,
        'phone': employee.phone,
        'address': employee.address,
        'date_of_birth': _date(employee.date_of_birth),
        'created_at': _timestamp(employee.created_at),
    }


def _employee_ranking_record(employee, rank):
    profile = getattr(employee, 'ai_profile', None)
    return {
        **_employee_record(employee),
        'employee_name': f'{employee.first_name} {employee.last_name}',
        'rank': rank,
        'job_title': profile.job_title if profile else None,
        'experience_years': _decimal(profile.experience_years) if profile else None,
        'performance_score': _decimal(profile.performance_score) if profile else None,
        'availability_status': profile.availability_status if profile else None,
        'current_workload': _decimal(profile.current_workload) if profile else None,
    }


def _profile_record(profile):
    return {
        'id': profile.pk,
        'employee_id': profile.employee_id,
        'job_title': profile.job_title,
        'education': profile.education,
        'experience_years': _decimal(profile.experience_years),
        'performance_score': _decimal(profile.performance_score),
        'availability_status': profile.availability_status,
        'current_workload': _decimal(profile.current_workload),
        'previous_project_score': _decimal(profile.previous_project_score),
        'completed_projects': profile.completed_projects,
        'employment_status': profile.employment_status,
        'updated_at': _timestamp(profile.updated_at),
    }


def _employee_skill_record(assignment):
    return {
        'id': assignment.pk,
        'employee_id': assignment.employee_id,
        'employee_name': f'{assignment.employee.first_name} {assignment.employee.last_name}',
        'skill_id': assignment.skill_id,
        'skill_name': assignment.skill.name,
        'proficiency': _decimal(assignment.proficiency),
        'years_experience': _decimal(assignment.years_experience),
    }


def _department_record(department):
    return {
        'id': department.pk,
        'name': department.name,
        'description': department.description,
        'created_at': _timestamp(department.created_at),
        'employee_count': (
            department.employee_count if hasattr(department, 'employee_count')
            else department.employees.count()
        ),
    }


def _skill_record(skill):
    return {
        'id': skill.pk,
        'name': skill.name,
        'category': skill.category,
        'description': skill.description,
        'created_at': _timestamp(skill.created_at),
        'assignment_count': (
            skill.assignment_count if hasattr(skill, 'assignment_count')
            else skill.employee_assignments.count()
        ),
    }


def _ai_agent_record(agent):
    return {
        'id': agent.pk,
        'name': agent.name,
        'agent_type': agent.agent_type,
        'description': agent.description,
        'capabilities': agent.capabilities,
        'status': agent.status,
        'created_at': _timestamp(agent.created_at),
        'project_member_count': (
            agent.project_member_count if hasattr(agent, 'project_member_count')
            else agent.project_memberships.count()
        ),
        'recommendation_count': (
            agent.recommendation_count if hasattr(agent, 'recommendation_count')
            else agent.recommendations.count()
        ),
    }


def _employee_scope(company):
    return Employee.objects.filter(
        department__company=company,
    ).select_related('department')


def _assignment_scope(company):
    return EmployeeSkill.objects.filter(
        employee__department__company=company,
        skill__company=company,
    ).select_related('employee', 'skill')


def _department_scope(company):
    return Department.objects.filter(company=company).annotate(
        employee_count=Count('employees', distinct=True),
    )


def _skill_scope(company):
    return Skill.objects.filter(company=company).annotate(
        assignment_count=Count('employee_assignments', distinct=True),
    )


def _agent_scope(company):
    return AIAgent.objects.filter(company=company).annotate(
        project_member_count=Count('project_memberships', distinct=True),
        recommendation_count=Count('recommendations', distinct=True),
    )


def _execute(capability, inputs, scope):
    company = scope.company
    request_context = _serializer_context(scope)

    if capability == 'database.list_projects':
        query = _project_query(company)
        if inputs.search:
            query = query.filter(Q(name__icontains=inputs.search) | Q(description__icontains=inputs.search))
        if inputs.status:
            status = inputs.status.strip()
            if status.casefold() in {'active', 'ongoing', 'in progress', 'in_progress', 'in-progress'}:
                query = query.filter(
                    Q(status__iexact='active') | Q(status__iexact='ongoing') | Q(status__iexact='in_progress')
                    | Q(status__iexact='in progress') | Q(status__iexact='in-progress')
                )
            else:
                query = query.filter(status__iexact=status)
        total = query.count()
        records = list(query.order_by('id')[inputs.offset:inputs.offset + inputs.limit])
        return {
            'projects': [_project_summary(item) for item in records],
            'total': total, 'limit': inputs.limit, 'offset': inputs.offset,
        }
    if capability == 'database.update_project':
        project = Project.objects.select_for_update().filter(
            company=company, pk=inputs.project_id,
        ).first()
        if not project:
            _not_found('Project')
        data = inputs.model_dump(exclude_unset=True, exclude={'project_id'})
        project = _serializer_save(ProjectSerializer(
            project, data=data, partial=True, context=request_context,
        ))
        return {'project': _project_summary(_project_query(company).get(pk=project.pk))}
    if capability == 'database.delete_project':
        project = Project.objects.select_for_update().filter(
            company=company, pk=inputs.project_id,
        ).first()
        if not project:
            _not_found('Project')
        project_id = project.pk
        project.delete()
        return {'project_id': project_id, 'deleted': True}

    if capability == 'database.list_employees':
        query = _employee_scope(company)
        if inputs.department_id:
            query = query.filter(department_id=inputs.department_id)
        if inputs.search:
            query = query.filter(
                Q(first_name__icontains=inputs.search)
                | Q(last_name__icontains=inputs.search)
                | Q(employee_code__icontains=inputs.search)
            )
        if inputs.skill:
            query = query.filter(Exists(EmployeeSkill.objects.filter(
                employee_id=OuterRef('pk'), skill__company=company, skill__name__icontains=inputs.skill,
            )))
        ordering = ['id']
        if inputs.order_by:
            metric = f'ai_profile__{inputs.order_by}'
            query = query.select_related('ai_profile')
            query = query.filter(**{f'{metric}__isnull': False})
            ordering.insert(0, F(metric).desc())
        total = query.count()
        records = list(query.order_by(*ordering)[inputs.offset:inputs.offset + inputs.limit])
        return {
            'employees': [
                _employee_ranking_record(item, inputs.offset + index + 1)
                if inputs.order_by else _employee_record(item)
                for index, item in enumerate(records)
            ],
            'total': total, 'limit': inputs.limit, 'offset': inputs.offset,
            'order_by': inputs.order_by,
        }
    if capability == 'database.get_employee':
        employee = _employee_scope(company).filter(pk=inputs.employee_id).first()
        if not employee:
            _not_found('Employee')
        return {'employee': _employee_record(employee)}
    if capability == 'database.create_employee':
        department = Department.objects.filter(
            company=company, pk=inputs.department_id,
        ).first()
        if not department:
            _not_found('Department')
        data = inputs.model_dump(exclude_unset=True, exclude={'department_id'})
        data['department'] = department.pk
        employee = _serializer_save(EmployeeSerializer(
            data=data, context=request_context,
        ))
        return {'employee': _employee_record(_employee_scope(company).get(pk=employee.pk))}
    if capability == 'database.update_employee':
        employee = _employee_scope(company).select_for_update().filter(
            pk=inputs.employee_id,
        ).first()
        if not employee:
            _not_found('Employee')
        data = inputs.model_dump(exclude_unset=True, exclude={'employee_id'})
        if 'department_id' in data:
            department = Department.objects.filter(
                company=company, pk=data.pop('department_id'),
            ).first()
            if not department:
                _not_found('Department')
            data['department'] = department.pk
        employee = _serializer_save(EmployeeSerializer(
            employee, data=data, partial=True, context=request_context,
        ))
        return {'employee': _employee_record(_employee_scope(company).get(pk=employee.pk))}
    if capability == 'database.delete_employee':
        employee = _employee_scope(company).select_for_update().filter(
            pk=inputs.employee_id,
        ).first()
        if not employee:
            _not_found('Employee')
        employee_id = employee.pk
        employee.delete()
        return {'employee_id': employee_id, 'deleted': True}

    if capability == 'database.get_employee_profile':
        profile = EmployeeAIProfile.objects.select_related(
            'employee', 'employee__department',
        ).filter(
            employee_id=inputs.employee_id,
            employee__department__company=company,
        ).first()
        if not profile:
            _not_found('Employee AI profile')
        return {'profile': _profile_record(profile)}
    if capability == 'database.create_employee_profile':
        employee = _employee_scope(company).filter(pk=inputs.employee_id).first()
        if not employee:
            _not_found('Employee')
        if EmployeeAIProfile.objects.filter(employee=employee).exists():
            raise _dispatch_failure('conflict', 'An AI profile already exists for this employee.')
        data = inputs.model_dump(exclude_unset=True, exclude={'employee_id'})
        profile = _serializer_save(EmployeeAIProfileSerializer(
            data=data, context=request_context,
        ), employee=employee)
        return {'profile': _profile_record(profile)}
    if capability == 'database.update_employee_profile':
        profile = EmployeeAIProfile.objects.select_for_update().filter(
            employee_id=inputs.employee_id,
            employee__department__company=company,
        ).first()
        if not profile:
            _not_found('Employee AI profile')
        data = inputs.model_dump(exclude_unset=True, exclude={'employee_id'})
        profile = _serializer_save(EmployeeAIProfileSerializer(
            profile, data=data, partial=True, context=request_context,
        ))
        return {'profile': _profile_record(profile)}
    if capability == 'database.delete_employee_profile':
        profile = EmployeeAIProfile.objects.select_for_update().filter(
            employee_id=inputs.employee_id,
            employee__department__company=company,
        ).first()
        if not profile:
            _not_found('Employee AI profile')
        employee_id = profile.employee_id
        profile.delete()
        return {'employee_id': employee_id, 'deleted': True}

    if capability == 'database.list_employee_skills':
        query = _assignment_scope(company)
        if inputs.employee_id:
            query = query.filter(employee_id=inputs.employee_id)
        if inputs.skill_id:
            query = query.filter(skill_id=inputs.skill_id)
        total = query.count()
        records = list(query.order_by('id')[inputs.offset:inputs.offset + inputs.limit])
        return {
            'assignments': [_employee_skill_record(item) for item in records],
            'total': total, 'limit': inputs.limit, 'offset': inputs.offset,
        }
    if capability == 'database.assign_employee_skill':
        employee = _employee_scope(company).filter(pk=inputs.employee_id).first()
        skill = Skill.objects.filter(company=company, pk=inputs.skill_id).first()
        if not employee:
            _not_found('Employee')
        if not skill:
            _not_found('Skill')
        data = inputs.model_dump(exclude_unset=True)
        data['employee'] = data.pop('employee_id')
        data['skill'] = data.pop('skill_id')
        assignment = _serializer_save(EmployeeSkillSerializer(
            data=data, context=request_context,
        ))
        return {'assignment': _employee_skill_record(_assignment_scope(company).get(pk=assignment.pk))}
    if capability == 'database.update_employee_skill':
        assignment = _assignment_scope(company).select_for_update().filter(
            pk=inputs.employee_skill_id,
        ).first()
        if not assignment:
            _not_found('Employee skill assignment')
        data = inputs.model_dump(exclude_unset=True, exclude={'employee_skill_id'})
        if 'employee_id' in data and not _employee_scope(company).filter(
            pk=data['employee_id'],
        ).exists():
            _not_found('Employee')
        if 'skill_id' in data and not Skill.objects.filter(
            company=company, pk=data['skill_id'],
        ).exists():
            _not_found('Skill')
        if 'employee_id' in data:
            data['employee'] = data.pop('employee_id')
        if 'skill_id' in data:
            data['skill'] = data.pop('skill_id')
        assignment = _serializer_save(EmployeeSkillSerializer(
            assignment, data=data, partial=True, context=request_context,
        ))
        return {'assignment': _employee_skill_record(_assignment_scope(company).get(pk=assignment.pk))}
    if capability == 'database.remove_employee_skill':
        assignment = _assignment_scope(company).select_for_update().filter(
            pk=inputs.employee_skill_id,
        ).first()
        if not assignment:
            _not_found('Employee skill assignment')
        assignment_id = assignment.pk
        assignment.delete()
        return {'employee_skill_id': assignment_id, 'removed': True}

    if capability == 'database.list_departments':
        query = _department_scope(company)
        if inputs.search:
            query = query.filter(name__icontains=inputs.search)
        total = query.count()
        records = list(query.order_by('id')[inputs.offset:inputs.offset + inputs.limit])
        return {
            'departments': [_department_record(item) for item in records],
            'total': total, 'limit': inputs.limit, 'offset': inputs.offset,
        }
    if capability == 'database.get_department':
        department = _department_scope(company).filter(pk=inputs.department_id).first()
        if not department:
            _not_found('Department')
        return {'department': _department_record(department)}
    if capability == 'database.create_department':
        data = inputs.model_dump(exclude_unset=True)
        data['company'] = company.pk
        department = _serializer_save(DepartmentSerializer(
            data=data, context=request_context,
        ))
        return {'department': _department_record(_department_scope(company).get(pk=department.pk))}
    if capability == 'database.update_department':
        department = Department.objects.select_for_update().filter(
            company=company, pk=inputs.department_id,
        ).first()
        if not department:
            _not_found('Department')
        data = inputs.model_dump(exclude_unset=True, exclude={'department_id'})
        department = _serializer_save(DepartmentSerializer(
            department, data=data, partial=True, context=request_context,
        ))
        return {'department': _department_record(_department_scope(company).get(pk=department.pk))}
    if capability == 'database.delete_department':
        department = Department.objects.select_for_update().filter(
            company=company, pk=inputs.department_id,
        ).first()
        if not department:
            _not_found('Department')
        department_id = department.pk
        department.delete()
        return {'department_id': department_id, 'deleted': True}

    if capability == 'database.list_skills':
        query = _skill_scope(company)
        if inputs.search:
            query = query.filter(name__icontains=inputs.search)
        if inputs.category:
            query = query.filter(category__iexact=inputs.category)
        total = query.count()
        records = list(query.order_by('id')[inputs.offset:inputs.offset + inputs.limit])
        return {
            'skills': [_skill_record(item) for item in records],
            'total': total, 'limit': inputs.limit, 'offset': inputs.offset,
        }
    if capability == 'database.get_skill':
        skill = _skill_scope(company).filter(pk=inputs.skill_id).first()
        if not skill:
            _not_found('Skill')
        return {'skill': _skill_record(skill)}
    if capability == 'database.create_skill':
        data = inputs.model_dump(exclude_unset=True)
        data['company'] = company.pk
        skill = _serializer_save(SkillSerializer(data=data, context=request_context))
        return {'skill': _skill_record(_skill_scope(company).get(pk=skill.pk))}
    if capability == 'database.update_skill':
        skill = Skill.objects.select_for_update().filter(
            company=company, pk=inputs.skill_id,
        ).first()
        if not skill:
            _not_found('Skill')
        data = inputs.model_dump(exclude_unset=True, exclude={'skill_id'})
        skill = _serializer_save(SkillSerializer(
            skill, data=data, partial=True, context=request_context,
        ))
        return {'skill': _skill_record(_skill_scope(company).get(pk=skill.pk))}
    if capability == 'database.delete_skill':
        skill = Skill.objects.select_for_update().filter(
            company=company, pk=inputs.skill_id,
        ).first()
        if not skill:
            _not_found('Skill')
        if EmployeeSkill.objects.filter(skill=skill).exists():
            raise _dispatch_failure(
                'conflict',
                'A skill cannot be deleted while employee assignments reference it.',
            )
        skill_id = skill.pk
        skill.delete()
        return {'skill_id': skill_id, 'deleted': True}

    if capability == 'database.list_ai_agents':
        query = _agent_scope(company)
        if inputs.search:
            query = query.filter(
                Q(name__icontains=inputs.search)
                | Q(agent_type__icontains=inputs.search)
                | Q(description__icontains=inputs.search)
            )
        if inputs.status:
            query = query.filter(status__iexact=inputs.status)
        total = query.count()
        records = list(query.order_by('id')[inputs.offset:inputs.offset + inputs.limit])
        return {
            'agents': [_ai_agent_record(item) for item in records],
            'total': total, 'limit': inputs.limit, 'offset': inputs.offset,
        }
    if capability == 'database.get_ai_agent':
        agent = _agent_scope(company).filter(pk=inputs.ai_agent_id).first()
        if not agent:
            _not_found('AI agent')
        return {'ai_agent': _ai_agent_record(agent)}
    if capability == 'database.create_ai_agent':
        data = inputs.model_dump(exclude_unset=True)
        data['company'] = company.pk
        agent = _serializer_save(AIAgentSerializer(data=data, context=request_context))
        return {'ai_agent': _ai_agent_record(_agent_scope(company).get(pk=agent.pk))}
    if capability == 'database.update_ai_agent':
        agent = AIAgent.objects.select_for_update().filter(
            company=company, pk=inputs.ai_agent_id,
        ).first()
        if not agent:
            _not_found('AI agent')
        data = inputs.model_dump(exclude_unset=True, exclude={'ai_agent_id'})
        agent = _serializer_save(AIAgentSerializer(
            agent, data=data, partial=True, context=request_context,
        ))
        return {'ai_agent': _ai_agent_record(_agent_scope(company).get(pk=agent.pk))}
    if capability == 'database.delete_ai_agent':
        agent = AIAgent.objects.select_for_update().filter(
            company=company, pk=inputs.ai_agent_id,
        ).first()
        if not agent:
            _not_found('AI agent')
        agent_id = agent.pk
        agent.delete()
        return {'ai_agent_id': agent_id, 'deleted': True}

    raise _dispatch_failure('unknown_capability', 'The database operation is not registered.')


def _validate_result(capability, result):
    from .agent_registry import specialist_registry

    output_schema = specialist_registry().lookup(capability)[1].output_schema
    return output_schema.model_validate(result, strict=True).model_dump(mode='json')


def execute_database_capability(capability, inputs, context):
    scope = _scope(context)
    if capability in DATABASE_MUTATION_CAPABILITIES:
        scope.require_write()
        if not context.thread_id or not context.execution_id or not context.task_id:
            raise _dispatch_failure(
                'idempotency_context_missing',
                'The database mutation execution identity is missing.',
            )
        payload = {
            'capability': capability,
            'inputs': inputs.model_dump(mode='json'),
        }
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
                        raise _dispatch_failure(
                            'idempotency_conflict',
                            'The retry conflicts with the original database operation.',
                        )
                    if receipt.status != DatabaseMutationReceipt.Status.COMMITTED or receipt.result_payload is None:
                        raise _dispatch_failure(
                            'idempotency_pending',
                            'The original database operation has not committed.',
                        )
                    recovered = dict(receipt.result_payload)
                    recovered['duplicate_recovered'] = True
                    result = _validate_result(capability, recovered)
                    return result, {
                        'provider_used': False,
                        'duplicate_recovered': True,
                        'operation_key': key,
                    }

                result = _validate_result(capability, _execute(capability, inputs, scope))
                receipt.result_payload = result
                receipt.status = DatabaseMutationReceipt.Status.COMMITTED
                receipt.save(update_fields=('result_payload', 'status', 'updated_at'))
        except IntegrityError:
            raise _dispatch_failure(
                'conflict',
                'The database operation conflicts with an existing company record.',
            ) from None
        return result, {
            'provider_used': False,
            'duplicate_recovered': False,
            'operation_key': key,
        }

    result = _validate_result(capability, _execute(capability, inputs, scope))
    return result, {'provider_used': False}


def database_approval_review(capability, inputs, context):
    scope = _scope(context)
    payload = inputs.model_dump(mode='json')
    provided = inputs.model_dump(mode='json', exclude_unset=True)
    review = {'operation': capability.removeprefix('database.').replace('_', ' ')}
    company = scope.company

    if capability == 'database.create_employee':
        department = Department.objects.filter(
            company=company, pk=inputs.department_id,
        ).only('name').first()
        review.update(
            target={'department_id': inputs.department_id, 'department_name': department.name if department else None},
            changes={key: value for key, value in payload.items() if key != 'department_id'},
        )
    elif capability in {'database.update_employee', 'database.delete_employee'}:
        employee = _employee_scope(company).filter(pk=inputs.employee_id).first()
        if employee:
            review['target'] = {
                'employee_id': employee.pk,
                'employee_code': employee.employee_code,
                'name': f'{employee.first_name} {employee.last_name}',
            }
            if capability.endswith('delete_employee'):
                review['affected_records'] = {
                    'employee_profiles': int(EmployeeAIProfile.objects.filter(employee=employee).exists()),
                    'skill_assignments': employee.skill_assignments.count(),
                    'project_assignments': employee.project_memberships.count(),
                    'recommendations': employee.recommendations.count(),
                }
                review['warning'] = 'Deleting the employee also removes the listed profiles, skill links, project assignments, and recommendations.'
            else:
                review['changes'] = {key: value for key, value in provided.items() if key != 'employee_id'}
    elif capability in {'database.create_employee_profile', 'database.update_employee_profile', 'database.delete_employee_profile'}:
        employee = _employee_scope(company).filter(pk=inputs.employee_id).first()
        review['target'] = {
            'employee_id': inputs.employee_id,
            'name': f'{employee.first_name} {employee.last_name}' if employee else None,
        }
        if capability == 'database.delete_employee_profile':
            review['warning'] = 'This deletes the employee AI profile only; the employee record remains.'
        elif capability == 'database.create_employee_profile':
            defaults = {
                'experience_years': 0,
                'performance_score': None,
                'availability_status': 'available',
                'current_workload': 0,
                'previous_project_score': None,
                'completed_projects': 0,
                'employment_status': 'active',
            }
            changes = {key: value for key, value in provided.items() if key != 'employee_id'}
            review['changes'] = {**defaults, **changes}
        else:
            review['changes'] = {key: value for key, value in provided.items() if key != 'employee_id'}
    elif capability in {'database.assign_employee_skill', 'database.update_employee_skill', 'database.remove_employee_skill'}:
        if capability == 'database.assign_employee_skill':
            employee = _employee_scope(company).filter(pk=inputs.employee_id).first()
            skill = Skill.objects.filter(company=company, pk=inputs.skill_id).first()
            review['target'] = {
                'employee_id': inputs.employee_id,
                'employee_name': f'{employee.first_name} {employee.last_name}' if employee else None,
                'skill_id': inputs.skill_id,
                'skill_name': skill.name if skill else None,
            }
            review['changes'] = {
                key: value for key, value in payload.items()
                if key not in {'employee_id', 'skill_id'}
            }
        else:
            assignment = _assignment_scope(company).filter(pk=inputs.employee_skill_id).first()
            review['target'] = {
                'employee_skill_id': inputs.employee_skill_id,
                'employee_name': (
                    f'{assignment.employee.first_name} {assignment.employee.last_name}'
                    if assignment else None
                ),
                'skill_name': assignment.skill.name if assignment else None,
            }
            if capability == 'database.remove_employee_skill':
                review['warning'] = 'This permanently removes the employee-to-skill assignment.'
            else:
                review['changes'] = {
                    key: value for key, value in provided.items()
                    if key != 'employee_skill_id'
                }
    elif capability in {'database.create_department', 'database.update_department', 'database.delete_department'}:
        if capability == 'database.create_department':
            review['changes'] = payload
        else:
            department = Department.objects.filter(
                company=company, pk=inputs.department_id,
            ).first()
            if department:
                review['target'] = {'department_id': department.pk, 'name': department.name}
                if capability == 'database.delete_department':
                    employees = Employee.objects.filter(department=department)
                    review['affected_records'] = {
                        'employees': employees.count(),
                        'profiles': EmployeeAIProfile.objects.filter(employee__in=employees).count(),
                        'skill_assignments': EmployeeSkill.objects.filter(employee__in=employees).count(),
                        'project_assignments': ProjectMember.objects.filter(employee__in=employees).count(),
                        'recommendations': Recommendation.objects.filter(employee__in=employees).count(),
                    }
                    review['warning'] = 'Deleting the department also deletes its employees and their related workforce, project, and recommendation records.'
                else:
                    review['changes'] = {key: value for key, value in provided.items() if key != 'department_id'}
    elif capability in {'database.create_skill', 'database.update_skill', 'database.delete_skill'}:
        if capability == 'database.create_skill':
            review['changes'] = payload
        else:
            skill = Skill.objects.filter(company=company, pk=inputs.skill_id).first()
            if skill:
                review['target'] = {'skill_id': skill.pk, 'name': skill.name}
                if capability == 'database.delete_skill':
                    review['affected_records'] = {
                        'employee_skill_assignments': skill.employee_assignments.count(),
                    }
                    review['warning'] = 'The operation is blocked while employee assignments reference this skill.'
                else:
                    review['changes'] = {key: value for key, value in provided.items() if key != 'skill_id'}
    elif capability in {'database.create_ai_agent', 'database.update_ai_agent', 'database.delete_ai_agent'}:
        if capability == 'database.create_ai_agent':
            review['changes'] = payload
        else:
            agent = AIAgent.objects.filter(company=company, pk=inputs.ai_agent_id).first()
            if agent:
                review['target'] = {'ai_agent_id': agent.pk, 'name': agent.name}
                if capability == 'database.delete_ai_agent':
                    review['affected_records'] = {
                        'project_assignments': agent.project_memberships.count(),
                        'recommendations': agent.recommendations.count(),
                    }
                    review['warning'] = 'Deleting the AI agent also removes its project assignments and recommendation records. It does not execute or stop an AI workflow.'
                else:
                    review['changes'] = {key: value for key, value in provided.items() if key != 'ai_agent_id'}
    elif capability in {'database.update_project', 'database.delete_project'}:
        project = Project.objects.filter(company=company, pk=inputs.project_id).first()
        if project:
            review['target'] = {'project_id': project.pk, 'name': project.name}
            if capability == 'database.delete_project':
                review['affected_records'] = {
                    'requirements': project.requirements.count(),
                    'team_assignments': project.members.count(),
                    'recommendations': project.recommendations.count(),
                }
                review['warning'] = 'Deleting the project permanently removes its requirements, team assignments, and recommendations.'
            else:
                review['changes'] = {key: value for key, value in provided.items() if key != 'project_id'}
    review['confirmation_required'] = capability in {
        'database.delete_project',
        'database.delete_employee',
        'database.delete_employee_profile',
        'database.remove_employee_skill',
        'database.delete_department',
        'database.delete_skill',
        'database.delete_ai_agent',
    }
    return review
