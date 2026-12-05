from dataclasses import replace
from datetime import date
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import SimpleTestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from agents.models import AIAgent
from companies.models import Company, CompanyUser
from orchestrator.agents.database.capability_schemas import (
    EmployeeGetInput,
    EmployeeProfileCreateInput,
    EmployeeSkillAssignInput,
    ProjectListInput,
)
from orchestrator.core.agent_registry import specialist_registry
from orchestrator.core.database_capabilities import (
    DATABASE_ADAPTER_CAPABILITIES,
    DATABASE_MUTATION_CAPABILITIES,
    database_approval_review,
)
from orchestrator.core.execution_context import ExecutionContext
from orchestrator.core.specialist_dispatch import DispatchFailure, dispatch_real
from orchestrator.graph.checkpoints import memory_checkpoints
from orchestrator.graph.conversations import SupervisorConversations
from orchestrator.models import DatabaseMutationReceipt, ProjectCreationReceipt
from projects.models import Project, ProjectMember, ProjectRequirement
from recommendations.models import Recommendation
from workforce.models import (
    Department,
    Employee,
    EmployeeAIProfile,
    EmployeeSkill,
    Skill,
)


class DatabaseCapabilityRegistryTests(SimpleTestCase):
    def test_registered_catalog_has_strict_schemas_and_approval_gates(self):
        registry = specialist_registry()

        self.assertEqual(len(registry._capabilities), 56)
        self.assertEqual(len(DATABASE_ADAPTER_CAPABILITIES), 31)
        self.assertEqual(len(DATABASE_MUTATION_CAPABILITIES), 20)
        for name, capability in registry._capabilities.items():
            if not name.startswith('database.'):
                continue
            _, registered = capability
            self.assertTrue(registered.input_schema.model_config.get('strict'))
            self.assertTrue(registered.input_schema.model_config.get('extra') == 'forbid')
            self.assertTrue(registered.output_schema.model_config.get('strict'))
            self.assertTrue(registered.output_schema.model_config.get('extra') == 'forbid')

        for name in DATABASE_MUTATION_CAPABILITIES | {'database.create_project'}:
            self.assertTrue(registry.lookup(name)[1].approval_required, name)

    def test_database_inputs_reject_coercion_and_unbounded_pages(self):
        with self.assertRaises(ValidationError):
            EmployeeGetInput.model_validate({'employee_id': '4'}, strict=True)
        with self.assertRaises(ValidationError):
            ProjectListInput.model_validate({'limit': 100}, strict=True)
        with self.assertRaises(ValidationError):
            ProjectListInput.model_validate({'limit': 5, 'company_id': 9}, strict=True)
        with self.assertRaises(ValidationError):
            EmployeeProfileCreateInput.model_validate(
                {'employee_id': 4, 'experience_years': float('inf')}, strict=True,
            )
        with self.assertRaises(ValidationError):
            EmployeeSkillAssignInput.model_validate(
                {'employee_id': 4, 'skill_id': 3, 'years_experience': float('nan')},
                strict=True,
            )


class DatabaseCapabilityFixtures(TransactionTestCase):
    def setUp(self):
        users = get_user_model()
        self.owner = users.objects.create_user(username='db-capability-owner')
        self.member = users.objects.create_user(username='db-capability-member')
        self.company = Company.objects.create(
            name='Capability test company',
            created_by_user=self.owner,
        )
        CompanyUser.objects.create(
            company=self.company, user=self.owner, role=CompanyUser.Role.OWNER,
        )
        CompanyUser.objects.create(
            company=self.company, user=self.member, role=CompanyUser.Role.MEMBER,
        )
        self.department = Department.objects.create(
            company=self.company, name='Research',
        )
        self.employee = Employee.objects.create(
            department=self.department,
            employee_code='EMP-001',
            first_name='Aisha',
            last_name='Khan',
        )
        self.skill = Skill.objects.create(company=self.company, name='Python')
        self.registry = specialist_registry()
        self.all_capabilities = frozenset(self.registry._capabilities)
        self.all_permissions = frozenset({
            'projects.read', 'projects.write',
            'workforce.read', 'workforce.write',
            'agents.read', 'agents.write', 'approvals.decide',
        })

    def dispatch(self, capability, values, *, user=None, execution_id=None,
                 task_id='db-operation', context=None):
        user = user or self.owner
        schema = self.registry.lookup(capability)[1].input_schema
        inputs = schema.model_validate(values, strict=True)
        context = context or ExecutionContext(
            user_id=user.pk,
            company_id=self.company.pk,
            allowed_capabilities=self.all_capabilities,
            permissions=self.all_permissions,
            thread_id='agentix:test:database-capabilities',
            execution_id=execution_id or uuid4().hex,
            task_id=task_id,
        )
        approval = None
        if self.registry.lookup(capability)[1].approval_required:
            approval = {
                'status': 'approved',
                'capability': capability,
                'thread_id': context.thread_id,
                'execution_id': context.execution_id,
                'task_id': context.task_id,
                'user_id': context.user_id,
                'company_id': context.company_id,
                'inputs': inputs.model_dump(mode='json'),
                'review': database_approval_review(capability, inputs, context),
            }
        output, metadata = dispatch_real(
            self.registry, capability, inputs, context, approval=approval,
        )
        return inputs, output, metadata, context, approval


class DatabaseCapabilityCrudTests(DatabaseCapabilityFixtures):
    def test_employee_skill_search_preserves_ranked_counts_with_multiple_matches(self):
        other_skill = Skill.objects.create(company=self.company, name='Python tooling')
        for skill in (self.skill, other_skill):
            EmployeeSkill.objects.create(employee=self.employee, skill=skill, proficiency=4)
        EmployeeAIProfile.objects.create(employee=self.employee, performance_score=Decimal('80'))
        for order_by in (None, 'performance_score'):
            with self.subTest(order_by=order_by), CaptureQueriesContext(connection) as queries:
                _, result, _, _, _ = self.dispatch(
                    'database.list_employees', {'skill': 'Python', 'order_by': order_by},
                )
            self.assertEqual((result['total'], len(result['employees'])), (1, 1))
            self.assertTrue(any('EXISTS' in query['sql'].upper() for query in queries.captured_queries))

    def test_project_list_retrieve_update_delete_preserves_receipt(self):
        project = Project.objects.create(
            company=self.company, name='Atlas', description='Synthetic project description.',
            status='active', priority='high', start_date=date(2027, 1, 15),
            deadline=date(2027, 3, 30),
        )
        requirement = ProjectRequirement.objects.create(
            project=project, requirement='Build the research dashboard.',
        )
        member = ProjectMember.objects.create(
            project=project, employee=self.employee, member_type='employee',
        )
        recommendation = Recommendation.objects.create(
            project=project, employee=self.employee, score=Decimal('0.90000'),
            rank=1, reason='Fixture',
        )
        receipt = ProjectCreationReceipt.objects.create(
            company=self.company,
            project=project,
            thread_id='thread',
            execution_id='execution',
            task_id='create',
            operation_key='p' * 64,
            canonical_payload={'project': project.pk},
            status=ProjectCreationReceipt.Status.COMMITTED,
        )

        _, listed, _, _, _ = self.dispatch('database.list_projects', {'search': 'Atlas'})
        self.assertEqual(listed['total'], 1)
        self.assertEqual(listed['projects'][0]['requirement_count'], 1)
        self.assertEqual(listed['projects'][0]['member_count'], 1)
        project_summary = listed['projects'][0]
        self.assertEqual(project_summary['description'], 'Synthetic project description.')
        self.assertEqual(project_summary['status'], 'active')
        self.assertEqual(project_summary['priority'], 'high')
        self.assertEqual(project_summary['start_date'], '2027-01-15')
        self.assertEqual(project_summary['deadline'], '2027-03-30')

        _, retrieved, _, _, _ = self.dispatch(
            'database.get_project', {'project_id': project.pk},
        )
        project_data = retrieved.execution_results[0].data['project']
        self.assertEqual(project_data['requirements'][0]['id'], requirement.pk)

        self.dispatch('database.update_project', {
            'project_id': project.pk,
            'name': 'Atlas Research',
            'deadline': '2027-03-30',
        })
        project.refresh_from_db()
        self.assertEqual(project.name, 'Atlas Research')
        self.assertEqual(str(project.deadline), '2027-03-30')

        self.dispatch('database.delete_project', {'project_id': project.pk})
        self.assertFalse(Project.objects.filter(pk=project.pk).exists())
        self.assertFalse(ProjectRequirement.objects.filter(pk=requirement.pk).exists())
        self.assertFalse(ProjectMember.objects.filter(pk=member.pk).exists())
        self.assertFalse(Recommendation.objects.filter(pk=recommendation.pk).exists())
        receipt.refresh_from_db()
        self.assertIsNone(receipt.project_id)

    def test_employee_ranking_returns_profile_fields_without_n_plus_one_queries(self):
        employees = [self.employee]
        for index in range(1, 5):
            employees.append(Employee.objects.create(
                department=self.department,
                employee_code=f'RANK-{index}',
                first_name=f'Employee{index}',
                last_name='Fixture',
            ))
        for index, employee in enumerate(employees):
            EmployeeAIProfile.objects.create(
                employee=employee,
                job_title=f'Role {index}',
                experience_years=Decimal(index + 1),
                performance_score=Decimal(80 + index),
                availability_status='partially_available',
                current_workload=Decimal(10 + index),
            )

        with CaptureQueriesContext(connection) as one_employee:
            _, one_result, _, _, _ = self.dispatch(
                'database.list_employees', {'order_by': 'performance_score', 'limit': 1},
            )
        with CaptureQueriesContext(connection) as five_employees:
            _, result, _, _, _ = self.dispatch(
                'database.list_employees', {'order_by': 'performance_score', 'limit': 5},
            )

        self.assertEqual(len(one_employee), len(five_employees))
        rows = result['employees']
        self.assertEqual([row['rank'] for row in rows], [1, 2, 3, 4, 5])
        self.assertEqual(rows[0]['employee_name'], 'Employee4 Fixture')
        self.assertEqual(rows[0]['department_name'], self.department.name)
        self.assertEqual(rows[0]['job_title'], 'Role 4')
        self.assertEqual(rows[0]['experience_years'], '5.00')
        self.assertEqual(rows[0]['performance_score'], '84.00')
        self.assertEqual(rows[0]['availability_status'], 'partially_available')
        self.assertEqual(rows[0]['current_workload'], '14.00')
        self.assertEqual(one_result['employees'][0]['rank'], 1)

    def test_employee_profile_skill_and_department_crud(self):
        _, department, _, _, _ = self.dispatch(
            'database.create_department', {'name': 'Applied Research'},
        )
        department_id = department['department']['id']
        self.assertEqual(self.dispatch(
            'database.list_departments', {'search': 'Applied'},
        )[1]['total'], 1)
        self.assertEqual(self.dispatch(
            'database.get_department', {'department_id': department_id},
        )[1]['department']['employee_count'], 0)
        self.dispatch('database.update_department', {
            'department_id': department_id, 'description': 'Research group',
        })

        _, skill, _, _, _ = self.dispatch(
            'database.create_skill',
            {'name': 'Rust', 'category': 'Engineering'},
        )
        skill_id = skill['skill']['id']
        self.assertEqual(self.dispatch(
            'database.get_skill', {'skill_id': skill_id},
        )[1]['skill']['category'], 'Engineering')
        self.assertEqual(self.dispatch(
            'database.list_skills', {'category': 'engineering'},
        )[1]['total'], 1)
        self.dispatch('database.update_skill', {
            'skill_id': skill_id, 'description': 'Systems programming',
        })

        _, employee, _, _, _ = self.dispatch(
            'database.create_employee',
            {
                'department_id': department_id,
                'employee_code': 'EMP-002',
                'first_name': 'Mina',
                'last_name': 'Rao',
                'date_of_birth': '1998-04-12',
            },
        )
        employee_id = employee['employee']['id']
        self.assertEqual(
            self.dispatch('database.get_employee', {'employee_id': employee_id})[1]
            ['employee']['date_of_birth'],
            '1998-04-12',
        )
        self.assertEqual(
            self.dispatch('database.list_employees', {'search': 'Mina'})[1]['total'],
            1,
        )
        self.dispatch('database.update_employee', {
            'employee_id': employee_id, 'email': 'mina@example.test',
        })

        _, profile, _, _, _ = self.dispatch(
            'database.create_employee_profile',
            {
                'employee_id': employee_id,
                'job_title': 'Researcher',
                'experience_years': 4.5,
                'availability_status': 'partially_available',
            },
        )
        self.assertEqual(profile['profile']['availability_status'], 'partially_available')
        self.dispatch('database.update_employee_profile', {
            'employee_id': employee_id, 'job_title': None,
            'completed_projects': 2,
        })
        self.assertIsNone(self.dispatch(
            'database.get_employee_profile', {'employee_id': employee_id},
        )[1]['profile']['job_title'])
        self.dispatch('database.delete_employee_profile', {'employee_id': employee_id})

        _, assignment, _, _, _ = self.dispatch(
            'database.assign_employee_skill',
            {
                'employee_id': employee_id,
                'skill_id': skill_id,
                'proficiency': 82.5,
                'years_experience': 2.0,
            },
        )
        assignment_id = assignment['assignment']['id']
        self.assertEqual(self.dispatch(
            'database.list_employee_skills', {'employee_id': employee_id},
        )[1]['total'], 1)
        with self.assertRaises(DispatchFailure) as blocked:
            self.dispatch('database.delete_skill', {'skill_id': skill_id})
        self.assertEqual(blocked.exception.error.code, 'conflict')
        self.dispatch('database.update_employee_skill', {
            'employee_skill_id': assignment_id,
            'proficiency': None,
            'years_experience': 3.0,
        })
        self.assertIsNone(EmployeeSkill.objects.get(pk=assignment_id).proficiency)
        self.dispatch('database.remove_employee_skill', {
            'employee_skill_id': assignment_id,
        })
        self.dispatch('database.delete_skill', {'skill_id': skill_id})
        self.dispatch('database.delete_employee', {'employee_id': employee_id})
        self.dispatch('database.delete_department', {'department_id': department_id})

    def test_department_and_employee_deletes_remove_relationships_after_approval(self):
        profile = EmployeeAIProfile.objects.create(employee=self.employee)
        assignment = EmployeeSkill.objects.create(
            employee=self.employee, skill=self.skill,
        )
        project = Project.objects.create(company=self.company, name='Staffing')
        member = ProjectMember.objects.create(
            project=project, employee=self.employee, member_type='employee',
        )
        recommendation = Recommendation.objects.create(
            project=project, employee=self.employee, score=Decimal('0.75000'), rank=1,
        )
        _, _, metadata, _, _ = self.dispatch(
            'database.delete_employee', {'employee_id': self.employee.pk},
        )
        self.assertFalse(Employee.objects.filter(pk=self.employee.pk).exists())
        self.assertFalse(EmployeeAIProfile.objects.filter(pk=profile.pk).exists())
        self.assertFalse(EmployeeSkill.objects.filter(pk=assignment.pk).exists())
        self.assertFalse(ProjectMember.objects.filter(pk=member.pk).exists())
        self.assertFalse(Recommendation.objects.filter(pk=recommendation.pk).exists())
        self.assertEqual(DatabaseMutationReceipt.objects.count(), 1)
        self.assertFalse(metadata['duplicate_recovered'])

        second_employee = Employee.objects.create(
            department=self.department, employee_code='EMP-003',
            first_name='Second', last_name='Researcher',
        )
        second_profile = EmployeeAIProfile.objects.create(employee=second_employee)
        department_assignment = EmployeeSkill.objects.create(
            employee=second_employee, skill=self.skill,
        )
        department_project = Project.objects.create(company=self.company, name='Dept work')
        department_member = ProjectMember.objects.create(
            project=department_project, employee=second_employee, member_type='employee',
        )
        department_recommendation = Recommendation.objects.create(
            project=department_project, employee=second_employee,
            score=Decimal('0.70000'), rank=1,
        )
        self.dispatch('database.delete_department', {'department_id': self.department.pk})
        self.assertFalse(Employee.objects.filter(pk=second_employee.pk).exists())
        self.assertFalse(EmployeeAIProfile.objects.filter(pk=second_profile.pk).exists())
        self.assertFalse(EmployeeSkill.objects.filter(pk=department_assignment.pk).exists())
        self.assertFalse(ProjectMember.objects.filter(pk=department_member.pk).exists())
        self.assertFalse(Recommendation.objects.filter(pk=department_recommendation.pk).exists())

    def test_ai_agent_crud_and_project_relationships(self):
        _, output, _, _, _ = self.dispatch(
            'database.create_ai_agent',
            {'name': 'Planner', 'agent_type': 'planning', 'status': 'active'},
        )
        agent_id = output['ai_agent']['id']
        project = Project.objects.create(company=self.company, name='Agent assignment')
        member = ProjectMember.objects.create(
            project=project, ai_agent_id=agent_id, member_type='ai_agent',
        )
        recommendation = Recommendation.objects.create(
            project=project, ai_agent_id=agent_id, score=Decimal('0.80000'), rank=1,
        )
        self.assertEqual(self.dispatch(
            'database.list_ai_agents', {'search': 'Planner', 'status': 'active'},
        )[1]['total'], 1)
        self.dispatch('database.update_ai_agent', {
            'ai_agent_id': agent_id, 'description': 'Company metadata only.',
        })
        self.assertEqual(self.dispatch(
            'database.get_ai_agent', {'ai_agent_id': agent_id},
        )[1]['ai_agent']['description'], 'Company metadata only.')
        self.dispatch('database.delete_ai_agent', {'ai_agent_id': agent_id})
        self.assertFalse(AIAgent.objects.filter(pk=agent_id).exists())
        self.assertFalse(ProjectMember.objects.filter(pk=member.pk).exists())
        self.assertFalse(Recommendation.objects.filter(pk=recommendation.pk).exists())

    def test_mutation_receipts_replay_once_and_reject_payload_conflicts(self):
        execution_id = uuid4().hex
        inputs, first, _, context, approval = self.dispatch(
            'database.create_department',
            {'name': 'Exactly Once'},
            execution_id=execution_id,
        )
        self.assertFalse(first['duplicate_recovered'])
        duplicate, metadata = dispatch_real(
            self.registry, 'database.create_department', inputs, context,
            approval=approval,
        )
        self.assertTrue(duplicate['duplicate_recovered'])
        self.assertTrue(metadata['duplicate_recovered'])
        self.assertEqual(Department.objects.filter(
            company=self.company, name='Exactly Once',
        ).count(), 1)

        changed = self.registry.lookup('database.create_department')[1].input_schema.model_validate(
            {'name': 'Different payload'}, strict=True,
        )
        changed_approval = {
            **approval,
            'inputs': changed.model_dump(mode='json'),
            'review': database_approval_review('database.create_department', changed, context),
        }
        with self.assertRaises(DispatchFailure) as conflict:
            dispatch_real(
                self.registry, 'database.create_department', changed, context,
                approval=changed_approval,
            )
        self.assertEqual(conflict.exception.error.code, 'idempotency_conflict')
        self.assertEqual(Department.objects.filter(
            company=self.company, name='Exactly Once',
        ).count(), 1)

    def test_company_scoping_and_role_permissions_are_rechecked(self):
        other_owner = get_user_model().objects.create_user(username='other-company-owner')
        other_company = Company.objects.create(
            name='Other company', created_by_user=other_owner,
        )
        CompanyUser.objects.create(
            company=other_company, user=other_owner, role=CompanyUser.Role.OWNER,
        )
        foreign_department = Department.objects.create(
            company=other_company, name='Private',
        )
        foreign_employee = Employee.objects.create(
            department=foreign_department, employee_code='PRIVATE-1',
            first_name='Private', last_name='Person',
        )
        reader_context = ExecutionContext(
            user_id=self.member.pk,
            company_id=self.company.pk,
            allowed_capabilities=self.all_capabilities,
            permissions=frozenset({'workforce.read', 'projects.read', 'agents.read'}),
            thread_id='reader-thread',
            execution_id='reader-run',
            task_id='read',
        )
        _, employees, _, _, _ = self.dispatch(
            'database.list_employees', {}, user=self.member, context=reader_context,
        )
        self.assertEqual(
            [row['id'] for row in employees['employees']],
            [self.employee.pk],
        )
        with self.assertRaises(DispatchFailure) as foreign:
            self.dispatch(
                'database.get_employee',
                {'employee_id': foreign_employee.pk},
                user=self.member,
                context=reader_context,
            )
        self.assertEqual(foreign.exception.error.code, 'not_found')

        forged_writer_context = replace(
            reader_context,
            permissions=self.all_permissions,
            execution_id='forged-writer-run',
            task_id='create',
        )
        with self.assertRaises(DispatchFailure) as denied:
            self.dispatch(
                'database.create_department',
                {'name': 'Unauthorized'},
                user=self.member,
                context=forged_writer_context,
            )
        self.assertEqual(denied.exception.error.code, 'unauthorized')
        self.assertFalse(Department.objects.filter(name='Unauthorized').exists())


class DatabaseSupervisorApprovalTests(DatabaseCapabilityFixtures):
    def setUp(self):
        super().setUp()
        self.planner = Mock()
        self.registry = specialist_registry()
        self.service = SupervisorConversations(
            self.registry,
            memory_checkpoints(),
            mode='real',
            planner=self.planner,
            grants=lambda _scope: (
                self.all_capabilities,
                self.all_permissions,
            ),
        )
        self.thread = self.service.create_thread(self.owner, self.company.pk)

    def plan_employee_create(self):
        self.planner.invoke.return_value = {
            'parsed': {
                'outcome': 'plan',
                'response': 'Prepared an employee record.',
                'plan': {
                    'goal': 'Create an employee record.',
                    'tasks': [{
                        'task_id': 'create',
                        'capability': 'database.create_employee',
                        'description': 'Create the requested employee.',
                        'inputs': {
                            'department_id': self.department.pk,
                            'employee_code': 'EMP-APPROVAL',
                            'first_name': 'Nora',
                            'last_name': 'Ali',
                        },
                    }],
                },
            },
            'raw': AIMessage(content=''),
        }

    def test_rejection_leaves_no_business_write_or_receipt(self):
        self.plan_employee_create()
        state = self.service.turn(
            self.thread, self.owner, self.company.pk,
            'Create employee Nora Ali with code EMP-APPROVAL in Research.',
            execution_id='reject-employee',
        )
        approval, = state['pending_approvals']
        self.assertEqual(approval['capability'], 'database.create_employee')
        self.assertIn('Review database change', approval['summary'])
        self.assertFalse(Employee.objects.filter(employee_code='EMP-APPROVAL').exists())
        self.assertEqual(DatabaseMutationReceipt.objects.count(), 0)

        rejected = self.service.resume(
            self.thread, self.owner, self.company.pk,
            approval_id=approval['approval_id'],
            execution_id='reject-employee',
            approved=False,
        )
        self.assertEqual(rejected['approval_records']['create']['status'], 'rejected')
        self.assertFalse(Employee.objects.filter(employee_code='EMP-APPROVAL').exists())
        self.assertEqual(DatabaseMutationReceipt.objects.count(), 0)

    def test_project_deletion_requires_and_obeys_approval(self):
        def plan_project_deletion(project_id):
            self.planner.invoke.return_value = {
                'parsed': {
                    'outcome': 'plan',
                    'response': 'Prepared a project deletion for review.',
                    'plan': {
                        'goal': 'Delete a disposable project.',
                        'tasks': [{
                            'task_id': 'delete',
                            'capability': 'database.delete_project',
                            'description': 'Delete the disposable project after approval.',
                            'inputs': {'project_id': project_id},
                        }],
                    },
                },
                'raw': AIMessage(content=''),
            }

        rejected_project = Project.objects.create(
            company=self.company,
            name='Disposable rejected deletion',
        )
        plan_project_deletion(rejected_project.pk)
        pending_state = self.service.turn(
            self.thread,
            self.owner,
            self.company.pk,
            f'Review deletion of project {rejected_project.pk}.',
            execution_id='reject-project-deletion',
        )
        rejection, = pending_state['pending_approvals']
        self.assertEqual(rejection['capability'], 'database.delete_project')
        self.assertTrue(rejection['review']['confirmation_required'])
        self.assertTrue(Project.objects.filter(pk=rejected_project.pk).exists())
        self.assertFalse(DatabaseMutationReceipt.objects.exists())

        rejected_state = self.service.resume(
            self.thread,
            self.owner,
            self.company.pk,
            approval_id=rejection['approval_id'],
            execution_id='reject-project-deletion',
            approved=False,
        )
        self.assertEqual(rejected_state['approval_records']['delete']['status'], 'rejected')
        self.assertTrue(Project.objects.filter(pk=rejected_project.pk).exists())
        self.assertFalse(DatabaseMutationReceipt.objects.exists())

        approved_project = Project.objects.create(
            company=self.company,
            name='Disposable approved deletion',
        )
        plan_project_deletion(approved_project.pk)
        pending_state = self.service.turn(
            self.thread,
            self.owner,
            self.company.pk,
            f'Review deletion of project {approved_project.pk}.',
            execution_id='approve-project-deletion',
        )
        approval, = pending_state['pending_approvals']
        self.assertEqual(approval['capability'], 'database.delete_project')
        self.assertTrue(Project.objects.filter(pk=approved_project.pk).exists())

        approved_state = self.service.resume(
            self.thread,
            self.owner,
            self.company.pk,
            approval_id=approval['approval_id'],
            execution_id='approve-project-deletion',
            approved=True,
        )
        self.assertEqual(approved_state['approval_records']['delete']['status'], 'approved')
        self.assertFalse(Project.objects.filter(pk=approved_project.pk).exists())
        receipt = DatabaseMutationReceipt.objects.get(
            company=self.company,
            capability='database.delete_project',
        )
        self.assertEqual(receipt.status, DatabaseMutationReceipt.Status.COMMITTED)

    def test_approval_writes_once_and_duplicate_execution_recovers_receipt(self):
        self.plan_employee_create()
        state = self.service.turn(
            self.thread, self.owner, self.company.pk,
            'Create employee Nora Ali with code EMP-APPROVAL in Research.',
            execution_id='approve-employee',
        )
        approval, = state['pending_approvals']
        completed = self.service.resume(
            self.thread, self.owner, self.company.pk,
            approval_id=approval['approval_id'],
            execution_id='approve-employee',
            approved=True,
        )
        result = completed['results']['create']
        self.assertEqual(result.status, 'done')
        employee_id = result.output['employee']['id']
        receipt = DatabaseMutationReceipt.objects.get(company=self.company)
        self.assertEqual(receipt.status, DatabaseMutationReceipt.Status.COMMITTED)
        self.assertEqual(Employee.objects.filter(employee_code='EMP-APPROVAL').count(), 1)

        context = replace(
            self.service._context(self.owner, self.company.pk),
            thread_id=completed['thread_id'],
            execution_id='approve-employee',
            task_id='create',
        )
        inputs = self.registry.lookup('database.create_employee')[1].input_schema.model_validate(
            approval['inputs'], strict=True,
        )
        replay, metadata = dispatch_real(
            self.registry, 'database.create_employee', inputs, context,
            approval=completed['approval_records']['create'],
        )
        self.assertTrue(replay['duplicate_recovered'])
        self.assertTrue(metadata['duplicate_recovered'])
        self.assertEqual(replay['employee']['id'], employee_id)
        self.assertEqual(Employee.objects.filter(employee_code='EMP-APPROVAL').count(), 1)

    def test_destructive_approval_is_invalidated_by_new_relationships(self):
        self.planner.invoke.return_value = {
            'parsed': {
                'outcome': 'plan',
                'response': 'Prepared a deletion for review.',
                'plan': {
                    'goal': 'Delete an employee.',
                    'tasks': [{
                        'task_id': 'delete',
                        'capability': 'database.delete_employee',
                        'description': 'Delete employee.',
                        'inputs': {'employee_id': self.employee.pk},
                    }],
                },
            },
            'raw': AIMessage(content=''),
        }
        state = self.service.turn(
            self.thread, self.owner, self.company.pk,
            f'Delete employee {self.employee.pk}.',
            execution_id='delete-employee',
        )
        approval, = state['pending_approvals']
        self.assertTrue(approval['review']['confirmation_required'])
        self.assertIn('skill links', approval['review']['warning'])

        EmployeeSkill.objects.create(employee=self.employee, skill=self.skill)
        completed = self.service.resume(
            self.thread, self.owner, self.company.pk,
            approval_id=approval['approval_id'],
            execution_id='delete-employee',
            approved=True,
        )
        self.assertEqual(completed['results']['delete'].error.code, 'approval_stale')
        self.assertTrue(Employee.objects.filter(pk=self.employee.pk).exists())
        self.assertEqual(DatabaseMutationReceipt.objects.count(), 0)
