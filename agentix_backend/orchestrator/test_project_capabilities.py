from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TransactionTestCase
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from agents.models import AIAgent
from companies.models import Company, CompanyUser
from orchestrator.agents.project.schemas import (
    ProjectAgentOutput,
    ProjectAgentResult,
    ProjectSpecification,
)
from orchestrator.core.agent_registry import specialist_registry
from orchestrator.core.execution_context import ExecutionContext
from orchestrator.core.plan_schemas import ExecutionPlan
from orchestrator.core.project_capabilities import (
    PROJECT_MUTATION_CAPABILITIES,
    PROJECT_READ_CAPABILITIES,
    project_approval_review,
)
from orchestrator.core.permissions import database_context
from orchestrator.core.specialist_dispatch import DispatchFailure, dispatch_real
from orchestrator.graph.approvals import new_request
from orchestrator.graph.checkpoints import open_postgres_checkpoints
from orchestrator.graph.conversations import SupervisorConversations
from orchestrator.models import DatabaseMutationReceipt
from projects.models import Project, ProjectMember, ProjectRequirement
from workforce.models import Department, Employee


def _project_specification():
    return ProjectSpecification.model_validate({
        'name': 'Updated project proposal',
        'description': 'A revised project plan.',
        'project_type': 'software',
        'deadline': None,
        'features': [{
            'name': 'Reporting',
            'description': 'Provide reporting.',
        }],
        'functional_requirements': [{
            'identifier': 'FR-001',
            'description': 'Provide project reports.',
        }],
        'technology_stack': {
            'choices': [{
                'layer': 'backend',
                'name': 'Django',
                'purpose': 'Provide the API.',
                'rationale': 'Existing platform.',
            }],
            'architecture_style': 'API',
        },
        'required_roles': [{
            'name': 'Engineer',
            'responsibilities': ['Build reporting.'],
            'skills': ['Python'],
        }],
        'required_skills': [{
            'name': 'Python',
            'category': 'Technical',
        }],
        'milestones': [{
            'name': 'Reporting',
            'objective': 'Deliver reporting.',
            'deliverables': ['Reports'],
            'estimated_duration_weeks': 2,
        }],
    })


class ProjectCapabilityRegistryTests(SimpleTestCase):
    def test_phase_three_registers_seven_new_project_capabilities(self):
        registry = specialist_registry()
        self.assertEqual(len(registry._capabilities), 56)
        self.assertEqual(PROJECT_READ_CAPABILITIES, {
            'project.list_requirements',
            'project.get_requirement',
            'project.list_team_members',
            'project.analyze_existing',
        })
        self.assertEqual(PROJECT_MUTATION_CAPABILITIES, {
            'project.create_requirement',
            'project.update_requirement',
            'project.delete_requirement',
        })
        for capability in PROJECT_MUTATION_CAPABILITIES:
            self.assertTrue(registry.lookup(capability)[1].approval_required)

    def test_requirement_schemas_validate_dates_and_required_updates(self):
        registry = specialist_registry()
        create_schema = registry.lookup('project.create_requirement')[1].input_schema
        update_schema = registry.lookup('project.update_requirement')[1].input_schema
        valid = {
            'project_id': 1,
            'requirement': 'Add reporting',
            'deadline': '2027-03-15',
            'required_skills': 'Python',
            'required_roles': 'Engineer',
            'priority': 'high',
        }
        self.assertEqual(create_schema.model_validate(valid, strict=True).deadline, '2027-03-15')
        for deadline in ('2027-3-15', '2027-02-30', 'next month'):
            with self.subTest(deadline=deadline), self.assertRaises(ValidationError):
                create_schema.model_validate({**valid, 'deadline': deadline}, strict=True)
        with self.assertRaises(ValidationError):
            update_schema.model_validate({
                'project_id': 1,
                'requirement_id': 2,
            }, strict=True)
        with self.assertRaises(ValidationError):
            update_schema.model_validate({
                'project_id': 1,
                'requirement_id': 2,
                'requirement': None,
            }, strict=True)
        with self.assertRaises(ValidationError):
            create_schema.model_validate({**valid, 'unexpected': True}, strict=True)


class ProjectCapabilityFixtures:
    def setUp(self):
        super().setUp()
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username='phase3-owner')
        self.member = user_model.objects.create_user(username='phase3-member')
        self.other_owner = user_model.objects.create_user(username='phase3-other-owner')
        self.company = Company.objects.create(
            created_by_user=self.owner,
            name='Phase 03 Company',
        )
        self.other_company = Company.objects.create(
            created_by_user=self.other_owner,
            name='Other Phase 03 Company',
        )
        CompanyUser.objects.create(
            company=self.company, user=self.owner, role=CompanyUser.Role.OWNER,
        )
        CompanyUser.objects.create(
            company=self.company, user=self.member, role=CompanyUser.Role.MEMBER,
        )
        CompanyUser.objects.create(
            company=self.other_company,
            user=self.other_owner,
            role=CompanyUser.Role.OWNER,
        )
        self.project = Project.objects.create(
            company=self.company,
            name='Current plan',
            description='Existing project description.',
            deadline=date(2027, 4, 1),
        )
        self.requirement = ProjectRequirement.objects.create(
            project=self.project,
            requirement='Original reporting requirement.',
            required_skills='Python',
            required_roles='Engineer',
            priority='medium',
            deadline=date(2027, 3, 1),
        )
        department = Department.objects.create(
            company=self.company,
            name='Engineering',
        )
        employee = Employee.objects.create(
            department=department,
            employee_code='phase3-employee',
            first_name='Project',
            last_name='Engineer',
        )
        self.agent = AIAgent.objects.create(
            company=self.company,
            name='Project Helper',
            status='active',
        )
        ProjectMember.objects.create(
            project=self.project,
            employee=employee,
            role='Engineer',
            member_type='employee',
        )
        ProjectMember.objects.create(
            project=self.project,
            ai_agent=self.agent,
            role='Analyst',
            member_type='ai_agent',
        )
        self.other_project = Project.objects.create(
            company=self.other_company,
            name='Private project',
        )
        self.other_requirement = ProjectRequirement.objects.create(
            project=self.other_project,
            requirement='Private requirement.',
        )
        self.registry = specialist_registry()

    def context(self, capability, *, user=None, task_id='phase3-task', execution_id='phase3-execution',
                company_id=None, permissions=None):
        return ExecutionContext(
            user_id=(user or self.owner).pk,
            company_id=company_id or self.company.pk,
            allowed_capabilities=frozenset({capability}),
            permissions=frozenset(permissions or {
                'projects.read', 'projects.write', 'approvals.decide',
            }),
            thread_id='phase3-test-thread',
            execution_id=execution_id,
            task_id=task_id,
        )

    def inputs(self, capability, values):
        return self.registry.lookup(capability)[1].input_schema.model_validate(
            values, strict=True,
        )

    def approval(self, capability, inputs, context):
        task = type('ApprovalTask', (), {
            'task_id': context.task_id,
            'capability': capability,
            'description': 'Review project change',
        })()
        record = new_request(
            {'thread_id': context.thread_id, 'execution_id': context.execution_id},
            context,
            task,
            inputs,
            300,
        )
        record['status'] = 'approved'
        return record


class ProjectCapabilityDatabaseTests(ProjectCapabilityFixtures, TransactionTestCase):
    def test_workspace_grants_project_reads_to_members_and_writes_to_project_writers(self):
        from orchestrator.workspace_runs import workspace_grants

        member_scope = database_context(
            self.member, self.company.pk, read_only=True,
        )
        member_caps, _ = workspace_grants(member_scope)
        self.assertTrue(PROJECT_READ_CAPABILITIES <= member_caps)
        self.assertFalse(PROJECT_MUTATION_CAPABILITIES & member_caps)

        owner_scope = database_context(
            self.owner, self.company.pk, read_only=True,
        )
        owner_caps, owner_permissions = workspace_grants(owner_scope)
        self.assertTrue(PROJECT_MUTATION_CAPABILITIES <= owner_caps)
        self.assertIn('projects.write', owner_permissions)
        self.assertIn('approvals.decide', owner_permissions)

    def test_requirements_and_project_team_are_company_scoped_and_paginated(self):
        ProjectRequirement.objects.create(
            project=self.project,
            requirement='Second requirement.',
            priority='low',
        )
        foreign_department = Department.objects.create(
            company=self.other_company,
            name='Private department',
        )
        foreign_employee = Employee.objects.create(
            department=foreign_department,
            employee_code='foreign-assignment',
            first_name='Private',
            last_name='Employee',
        )
        ProjectMember.objects.create(
            project=self.project,
            employee=foreign_employee,
            member_type='employee',
        )
        inputs = self.inputs('project.list_requirements', {
            'project_id': self.project.pk,
            'limit': 1,
            'offset': 0,
        })
        requirements, _ = dispatch_real(
            self.registry,
            'project.list_requirements',
            inputs,
            self.context('project.list_requirements'),
        )
        self.assertEqual(requirements['total'], 2)
        self.assertEqual(requirements['requirements'][0]['required_skills'], 'Python')
        self.assertEqual(requirements['requirements'][0]['deadline'], '2027-03-01')
        next_page, _ = dispatch_real(
            self.registry,
            'project.list_requirements',
            self.inputs('project.list_requirements', {
                'project_id': self.project.pk,
                'limit': 1,
                'offset': 1,
            }),
            self.context('project.list_requirements'),
        )
        self.assertEqual(next_page['requirements'][0]['requirement'], 'Second requirement.')

        members, _ = dispatch_real(
            self.registry,
            'project.list_team_members',
            self.inputs('project.list_team_members', {'project_id': self.project.pk}),
            self.context('project.list_team_members'),
        )
        self.assertEqual(members['total'], 2)
        self.assertEqual(
            {item['candidate_type'] for item in members['members']},
            {'employee', 'ai_agent'},
        )
        self.assertIn('Project Engineer', {item['candidate_name'] for item in members['members']})
        self.assertIn('Project Helper', {item['candidate_name'] for item in members['members']})

        foreign_inputs = self.inputs('project.get_requirement', {
            'project_id': self.other_project.pk,
            'requirement_id': self.other_requirement.pk,
        })
        with self.assertRaises(DispatchFailure) as denied:
            dispatch_real(
                self.registry, 'project.get_requirement', foreign_inputs,
                self.context('project.get_requirement'),
            )
        self.assertEqual(denied.exception.error.code, 'not_found')

    def test_create_update_delete_requirements_require_approval_and_recover_retries(self):
        create_capability = 'project.create_requirement'
        create_context = self.context(create_capability, task_id='create')
        create_inputs = self.inputs(create_capability, {
            'project_id': self.project.pk,
            'requirement': 'Add audit exports.',
            'required_skills': 'Python, SQL',
            'required_roles': 'Backend Engineer',
            'priority': 'high',
            'deadline': '2027-05-01',
        })
        with self.assertRaises(DispatchFailure) as required:
            dispatch_real(self.registry, create_capability, create_inputs, create_context)
        self.assertEqual(required.exception.error.code, 'approval_required')
        self.assertEqual(self.project.requirements.count(), 1)
        approval = self.approval(create_capability, create_inputs, create_context)
        with patch(
            'orchestrator.core.project_capabilities.ProjectRequirement.objects.create',
            side_effect=RuntimeError('test rollback'),
        ):
            with self.assertRaisesRegex(RuntimeError, 'test rollback'):
                dispatch_real(
                    self.registry, create_capability, create_inputs, create_context,
                    approval=approval,
                )
        self.assertEqual(self.project.requirements.count(), 1)
        self.assertFalse(DatabaseMutationReceipt.objects.filter(
            company=self.company, capability=create_capability,
        ).exists())
        created, _ = dispatch_real(
            self.registry, create_capability, create_inputs, create_context,
            approval=approval,
        )
        self.assertEqual(created['requirement']['required_skills'], 'Python, SQL')
        self.assertEqual(created['requirement']['required_roles'], 'Backend Engineer')
        self.assertEqual(created['requirement']['deadline'], '2027-05-01')
        replay, metadata = dispatch_real(
            self.registry, create_capability, create_inputs, create_context,
            approval=approval,
        )
        self.assertTrue(replay['duplicate_recovered'])
        self.assertTrue(metadata['duplicate_recovered'])
        self.assertEqual(self.project.requirements.count(), 2)
        conflicting_inputs = self.inputs(create_capability, {
            'project_id': self.project.pk,
            'requirement': 'Different payload under the original operation ID.',
        })
        with self.assertRaises(DispatchFailure) as conflict:
            dispatch_real(
                self.registry,
                create_capability,
                conflicting_inputs,
                create_context,
                approval=self.approval(
                    create_capability, conflicting_inputs, create_context,
                ),
            )
        self.assertEqual(conflict.exception.error.code, 'idempotency_conflict')
        self.assertEqual(self.project.requirements.count(), 2)

        requirement_id = created['requirement']['id']
        update_capability = 'project.update_requirement'
        update_context = self.context(update_capability, task_id='update')
        update_inputs = self.inputs(update_capability, {
            'project_id': self.project.pk,
            'requirement_id': requirement_id,
            'required_skills': 'Python, PostgreSQL',
            'required_roles': 'Data Engineer',
            'priority': 'urgent',
            'deadline': '2027-06-01',
        })
        update, _ = dispatch_real(
            self.registry, update_capability, update_inputs, update_context,
            approval=self.approval(update_capability, update_inputs, update_context),
        )
        self.assertEqual(update['requirement']['required_skills'], 'Python, PostgreSQL')
        self.assertEqual(update['requirement']['priority'], 'urgent')
        self.assertEqual(update['requirement']['deadline'], '2027-06-01')

        delete_capability = 'project.delete_requirement'
        delete_context = self.context(delete_capability, task_id='delete')
        delete_inputs = self.inputs(delete_capability, {
            'project_id': self.project.pk,
            'requirement_id': requirement_id,
        })
        delete_approval = self.approval(delete_capability, delete_inputs, delete_context)
        self.assertTrue(delete_approval['review']['confirmation_required'])
        deleted, _ = dispatch_real(
            self.registry, delete_capability, delete_inputs, delete_context,
            approval=delete_approval,
        )
        self.assertTrue(deleted['deleted'])
        recovered, _ = dispatch_real(
            self.registry, delete_capability, delete_inputs, delete_context,
            approval=delete_approval,
        )
        self.assertTrue(recovered['duplicate_recovered'])
        self.assertFalse(ProjectRequirement.objects.filter(pk=requirement_id).exists())
        self.assertEqual(
            DatabaseMutationReceipt.objects.filter(
                company=self.company,
                capability__in=PROJECT_MUTATION_CAPABILITIES,
            ).count(),
            3,
        )

    def test_stale_review_and_member_role_cannot_mutate_requirements(self):
        capability = 'project.update_requirement'
        inputs = self.inputs(capability, {
            'project_id': self.project.pk,
            'requirement_id': self.requirement.pk,
            'priority': 'high',
        })
        writer_context = self.context(capability, task_id='stale')
        approval = self.approval(capability, inputs, writer_context)
        self.requirement.requirement = 'Changed after review.'
        self.requirement.save(update_fields=('requirement',))
        with self.assertRaises(DispatchFailure) as stale:
            dispatch_real(
                self.registry, capability, inputs, writer_context, approval=approval,
            )
        self.assertEqual(stale.exception.error.code, 'approval_stale')
        self.assertFalse(DatabaseMutationReceipt.objects.filter(
            company=self.company, capability=capability,
        ).exists())

        member_context = self.context(
            capability,
            user=self.member,
            task_id='member',
            permissions={'projects.read', 'projects.write', 'approvals.decide'},
        )
        member_approval = self.approval(
            capability,
            inputs,
            self.context(capability, task_id='member'),
        )
        member_approval['user_id'] = self.member.pk
        with self.assertRaises(DispatchFailure) as denied:
            dispatch_real(
                self.registry,
                capability,
                inputs,
                member_context,
                approval=member_approval,
            )
        self.assertEqual(denied.exception.error.code, 'unauthorized')


class ProjectCapabilityWorkflowTests(ProjectCapabilityFixtures, TransactionTestCase):
    def test_mocked_supervisor_proposes_and_approval_applies_requirement_update(self):
        capability = 'project.update_requirement'
        self.caps = {'project.analyze_existing', capability}
        self.permissions = {'projects.read', 'projects.write', 'approvals.decide'}
        self.plan = ExecutionPlan.model_validate({
            'goal': 'Analyze the saved project and apply the approved requirement update.',
            'tasks': [
                {
                    'task_id': 'analyze',
                    'capability': 'project.analyze_existing',
                    'description': 'Propose an updated project plan.',
                    'inputs': {
                        'project_id': self.project.pk,
                        'requested_changes': 'Add audit exports and PostgreSQL skills.',
                    },
                },
                {
                    'task_id': 'update',
                    'capability': capability,
                    'description': 'Apply the requirement update after approval.',
                    'inputs': {
                        'project_id': self.project.pk,
                        'requirement_id': self.requirement.pk,
                        'required_skills': 'Python, PostgreSQL',
                        'required_roles': 'Backend Engineer',
                        'priority': 'high',
                        'deadline': '2027-06-01',
                    },
                    'depends_on': ['analyze'],
                },
            ],
        })

        class FixedPlanner:
            def invoke(inner_self, _messages):
                return {
                    'parsed': {
                        'outcome': 'plan',
                        'response': 'Prepared the project update workflow.',
                        'plan': self.plan.model_dump(mode='json'),
                    },
                    'raw': AIMessage(content=''),
                }

        with open_postgres_checkpoints(setup=True) as store:
            app = SupervisorConversations(
                self.registry,
                store,
                mode='real',
                planner=FixedPlanner(),
                grants=lambda _scope: (self.caps, self.permissions),
            )
            thread = app.create_thread(self.owner, self.company.pk)
            thread_id = app._config(
                thread, app._context(self.owner, self.company.pk),
            )['configurable']['thread_id']
            try:
                proposal = ProjectAgentOutput(
                    outcome='specification',
                    response='Updated proposal ready.',
                    specification=_project_specification(),
                )
                mocked_agent_result = ProjectAgentResult(
                    answer='Prepared an updated proposal.',
                    structured_output=proposal,
                )
                with patch(
                    'orchestrator.core.specialist_dispatch.execute_project_task',
                    return_value=mocked_agent_result,
                ) as execute:
                    analysis_inputs = self.inputs('project.analyze_existing', {
                        'project_id': self.project.pk,
                        'requested_changes': 'Add audit exports and PostgreSQL skills.',
                    })
                    direct_result, _ = dispatch_real(
                        self.registry,
                        'project.analyze_existing',
                        analysis_inputs,
                        self.context(
                            'project.analyze_existing',
                            task_id='direct-analysis',
                            execution_id='direct-analysis',
                            permissions={'projects.read'},
                        ),
                    )
                    self.assertEqual(
                        direct_result['project']['id'],
                        self.project.pk,
                    )
                    pending = app.turn(
                        thread,
                        self.owner,
                        self.company.pk,
                        'Analyze this project and add audit exports.',
                        project_id=self.project.pk,
                        execution_id='phase3-mocked-workflow',
                    )
                    self.assertEqual(execute.call_count, 2, {
                        'decision': pending.get('decision'),
                        'errors': pending.get('errors'),
                        'task_statuses': pending.get('task_statuses'),
                        'results': pending.get('results'),
                    })
                    prompt = execute.call_args.args[1]
                    self.assertIn('Existing project description.', prompt)
                    self.assertIn('Original reporting requirement.', prompt)
                    self.assertIn('Add audit exports and PostgreSQL skills.', prompt)
                    self.assertEqual(pending['results']['analyze'].status, 'done')
                    self.assertEqual(
                        pending['results']['analyze'].output['proposal']['outcome'],
                        'specification',
                    )
                    self.assertEqual(len(pending['pending_approvals']), 1)
                    self.requirement.refresh_from_db()
                    self.assertEqual(self.requirement.priority, 'medium')
                    self.assertEqual(
                        pending['pending_approvals'][0]['review']['changes']['priority'],
                        'high',
                    )

                    request = pending['pending_approvals'][0]
                    completed = app.resume(
                        thread,
                        self.owner,
                        self.company.pk,
                        approval_id=request['approval_id'],
                        execution_id=request['execution_id'],
                        approved=True,
                    )
                self.assertEqual(completed['results']['update'].status, 'done')
                self.requirement.refresh_from_db()
                self.assertEqual(self.requirement.required_skills, 'Python, PostgreSQL')
                self.assertEqual(self.requirement.required_roles, 'Backend Engineer')
                self.assertEqual(self.requirement.priority, 'high')
                self.assertEqual(self.requirement.deadline, date(2027, 6, 1))
                self.assertFalse(completed['pending_approvals'])
            finally:
                store.saver.delete_thread(thread_id)
