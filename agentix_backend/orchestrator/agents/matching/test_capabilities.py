from datetime import date, timedelta
from dataclasses import replace
from decimal import Decimal
from unittest.mock import Mock, patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.forms.models import model_to_dict
from django.test import SimpleTestCase, TransactionTestCase
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from agents.models import AIAgent
from companies.models import Company, CompanyUser
from orchestrator.core.agent_registry import specialist_registry
from orchestrator.core.execution_context import ExecutionContext
from orchestrator.core.matching_capabilities import (
    MATCHING_MUTATION_CAPABILITIES,
    matching_approval_review,
)
from orchestrator.core.plan_schemas import ExecutionPlan
from orchestrator.core.plan_validator import PlanLimits, PlanValidationFailure, validate_plan
from orchestrator.core.specialist_dispatch import DispatchFailure, dispatch_real
from orchestrator.graph.checkpoints import memory_checkpoints, open_postgres_checkpoints
from orchestrator.graph.conversations import SupervisorConversations
from orchestrator.ml_engine.loader import load_model
from orchestrator.models import DatabaseMutationReceipt
from projects.models import Project, ProjectMember, ProjectRequirement
from recommendations.models import Recommendation
from workforce.models import Department, Employee, EmployeeAIProfile, EmployeeSkill, Skill


class MatchingCapabilityRegistryTests(SimpleTestCase):
    def test_matching_mutations_are_approval_gated_and_strict(self):
        registry = specialist_registry()

        self.assertEqual(MATCHING_MUTATION_CAPABILITIES, {
            'matching.save_recommendations',
            'matching.update_recommendation_status',
            'matching.assign_project_member',
            'matching.remove_project_member',
        })
        self.assertEqual(len(registry._capabilities), 56)
        for name in MATCHING_MUTATION_CAPABILITIES:
            capability = registry.lookup(name)[1]
            self.assertTrue(capability.approval_required)
            self.assertEqual(capability.input_schema.model_config.get('extra'), 'forbid')
            self.assertTrue(capability.input_schema.model_config.get('strict'))
            self.assertEqual(capability.output_schema.model_config.get('extra'), 'forbid')
            self.assertTrue(capability.output_schema.model_config.get('strict'))

    def test_save_recommendations_requires_a_direct_genuine_rank_result(self):
        registry = specialist_registry()
        context = ExecutionContext(
            user_id=1,
            company_id=1,
            allowed_capabilities=frozenset(registry._capabilities),
            permissions=frozenset({'projects.read', 'projects.write', 'workforce.read',
                                   'approvals.decide'}),
        )
        plan = ExecutionPlan.model_validate({
            'goal': 'Save a proposed ranking.',
            'tasks': [
                {
                    'task_id': 'save',
                    'capability': 'matching.save_recommendations',
                    'description': 'Save ranking.',
                    'inputs': {
                        'ranking': {
                            'success': True,
                            'answer': 'Ranked 1 employee.',
                            'candidates': [{
                                'employee_id': 9,
                                'employee_name': 'Employee 9',
                                'rank': 1,
                                'model_score': 0.9,
                                'matched_skills': ['Python'],
                                'missing_skills': [],
                                'availability_status': 'available',
                                'explanation': 'Observed match.',
                            }],
                            'exclusions': [],
                            'metadata': {
                                'project_id': 4,
                                'candidate_count': 1,
                                'eligible_count': 1,
                                'ranked_count': 1,
                                'complete': True,
                                'model_artifact': 'test-artifact',
                                'score_semantics': 'Test only.',
                                'warnings': [],
                            },
                        },
                    },
                },
            ],
        })

        with self.assertRaises(PlanValidationFailure) as failure:
            validate_plan(plan, registry, context, PlanLimits(), require_mock=False,
                          allow_approvals=True)

        self.assertEqual(
            failure.exception.diagnostic['error_code'],
            'verified_ranking_required',
        )


class MatchingCapabilityWorkflowTests(TransactionTestCase):
    def setUp(self):
        users = get_user_model()
        self.owner = users.objects.create_user(username='matching-capability-owner')
        self.member = users.objects.create_user(username='matching-capability-member')
        self.company = Company.objects.create(
            name='Matching capability company',
            created_by_user=self.owner,
        )
        CompanyUser.objects.create(
            company=self.company, user=self.owner, role=CompanyUser.Role.OWNER,
        )
        CompanyUser.objects.create(
            company=self.company, user=self.member, role=CompanyUser.Role.MEMBER,
        )
        self.department = Department.objects.create(
            company=self.company, name='Engineering',
        )
        self.skill = Skill.objects.create(company=self.company, name='Python')
        self.project = Project.objects.create(
            company=self.company,
            name='Ranking project',
            deadline=date.today() + timedelta(days=30),
        )
        _, info = load_model()
        title = info['categories']['job_title'][0]
        ProjectRequirement.objects.create(
            project=self.project,
            requirement='Build a backend service.',
            required_skills='Python',
            required_roles=title,
        )
        self.employee = Employee.objects.create(
            department=self.department,
            employee_code='MATCH-001',
            first_name='Amina',
            last_name='Engineer',
        )
        EmployeeAIProfile.objects.create(
            employee=self.employee,
            job_title=title,
            experience_years=5,
            performance_score=80,
            availability_status='available',
            current_workload=20,
            previous_project_score=75,
            completed_projects=4,
            employment_status='active',
        )
        EmployeeSkill.objects.create(
            employee=self.employee,
            skill=self.skill,
            proficiency=4,
            years_experience=3,
        )
        self.agent = AIAgent.objects.create(
            company=self.company, name='Active test agent', status='active',
        )
        self.registry = specialist_registry()
        self.all_capabilities = frozenset(self.registry._capabilities)
        self.permissions = frozenset({
            'projects.read', 'projects.write', 'workforce.read',
            'agents.read', 'approvals.decide',
        })

    def context(self, *, user=None, capability='test.operation', execution_id=None):
        return ExecutionContext(
            user_id=(user or self.owner).pk,
            company_id=self.company.pk,
            allowed_capabilities=self.all_capabilities,
            permissions=self.permissions,
            thread_id='agentix:test:matching-capabilities',
            execution_id=execution_id or uuid4().hex,
            task_id=capability,
        )

    @patch.dict('os.environ', {'AGENTIX_CHECKPOINT_DSN': ''})
    def test_checkpoint_followups_save_show_and_assign_ranked_employees(self):
        self.project.name = 'Customer Portal Frontend'
        self.project.save(update_fields=['name'])
        profile_fields = model_to_dict(self.employee.ai_profile, exclude=['id', 'employee'])
        for index in range(2, 6):
            employee = Employee.objects.create(
                department=self.department, employee_code=f'MATCH-00{index}',
                first_name=f'Fixture {index}', last_name='Engineer',
            )
            EmployeeAIProfile.objects.create(employee=employee, **profile_fields)
            EmployeeSkill.objects.create(employee=employee, skill=self.skill, proficiency=4, years_experience=3)
        planner = Mock()

        def service_for(store):
            return SupervisorConversations(
                self.registry, store, mode='real', planner=planner,
                grants=lambda _: (self.all_capabilities, self.permissions),
            )

        caller = (self.owner, self.company.pk)
        with open_postgres_checkpoints(setup=True) as store:
            service = service_for(store)
            thread = service.create_thread(*caller)
            state = service.turn(
                thread, *caller,
                'Find the top 5 most suitable employees for the Customer Portal Frontend project',
            )
        rank_task, = state['plan'].tasks
        self.assertEqual(rank_task.capability, 'matching.rank')
        candidates = state['results'][rank_task.task_id].output['structured_output']['candidates']
        self.assertEqual(rank_task.inputs['project_id'], self.project.pk)
        self.assertEqual(len(candidates), 5)
        self.assertEqual(candidates[0]['department_name'], 'Engineering')

        with open_postgres_checkpoints(setup=True) as store:
            service = service_for(store)
            staffing = service.turn(thread, *caller, 'What are the staffing risks for these recommended employees?')
            self.assertIn('5 of 5 ranked candidates', staffing['final_response'])
            self.assertIn('Recorded workload: 20.00', staffing['final_response'])
            self.assertFalse(staffing['results'])
            state = service.turn(
                thread, *caller, 'Save these five recommendations for this project',
                execution_id='contextual-save',
            )
            self.assertFalse(Recommendation.objects.exists())
            self.assertEqual([task.capability for task in state['plan'].tasks], ['matching.save_recommendations'])
            self.assertEqual(state['pending_approvals'][0]['capability'], 'matching.save_recommendations')
            completed = service.resume(
                thread, *caller, approval_id=state['pending_approvals'][0]['approval_id'],
                execution_id='contextual-save', approved=True,
            )
            self.assertEqual(completed['results']['save_recommendations'].output['saved_count'], 5)
            repeated = service.turn(thread, *caller, 'Please store the 5 ranked employees for my project.')
            self.assertIn('already saved', repeated['final_response'])
            self.assertEqual(Recommendation.objects.count(), 5)

        with open_postgres_checkpoints() as store:
            service = service_for(store)
            state = service.turn(thread, *caller, 'show the second employee')
            self.assertEqual(state['results']['employee_details'].output['employee']['id'],
                             candidates[1]['employee_id'])
            state = service.turn(
                thread, *caller,
                'Assign the top three recommended employees to this project.',
                execution_id='contextual-assign',
            )
            self.assertFalse(ProjectMember.objects.exists())
            approvals = []
            while state['pending_approvals']:
                pending, = state['pending_approvals']
                approvals.append(pending['capability'])
                self.assertLessEqual(len(approvals), 6)
                state = service.resume(
                    thread, *caller, approval_id=pending['approval_id'],
                    execution_id='contextual-assign', approved=True,
                )
        self.assertEqual(approvals.count('matching.update_recommendation_status'), 3)
        self.assertEqual(approvals.count('matching.assign_project_member'), 3)
        self.assertEqual(set(ProjectMember.objects.values_list('employee_id', flat=True)),
                         {row['employee_id'] for row in candidates[:3]})
        with open_postgres_checkpoints() as store:
            service = service_for(store)
            for request in (
                'Assign those same three employees to this project again',
                'Please reassign the same team members.',
            ):
                repeated = service.turn(thread, *caller, request)
                self.assertIn('All 3 employees are already assigned', repeated['final_response'])
                self.assertFalse(repeated['results'])
                self.assertFalse(repeated['pending_approvals'])
            self.assertEqual(ProjectMember.objects.count(), 3)
        planner.invoke.assert_not_called()

    @patch.dict('os.environ', {'AGENTIX_CHECKPOINT_DSN': ''})
    def test_explicit_employee_and_project_names_reuse_approved_recommendations(self):
        recommendation = Recommendation.objects.create(
            project=self.project,
            employee=self.employee,
            score=Decimal('0.85000'),
            rank=1,
            status='approved',
        )
        planner = Mock()
        caller = (self.owner, self.company.pk)
        with open_postgres_checkpoints(setup=True) as store:
            service = SupervisorConversations(
                self.registry, store, mode='real', planner=planner,
                grants=lambda _: (self.all_capabilities, self.permissions),
            )
            thread = service.create_thread(*caller)
            state = service.turn(
                thread, *caller,
                f'Assign {self.employee.first_name} {self.employee.last_name} to the {self.project.name}.',
                execution_id='explicit-name-assignment',
            )
            task, = state['plan'].tasks
            self.assertEqual(task.capability, 'matching.assign_project_member')
            self.assertEqual(task.inputs['project_id'], self.project.pk)
            self.assertEqual(task.inputs['recommendation_id'], recommendation.pk)
            self.assertEqual(len(state['pending_approvals']), 1)
            self.assertEqual(
                state['pending_approvals'][0]['capability'],
                'matching.assign_project_member',
            )
            self.assertFalse(ProjectMember.objects.exists())
            completed = service.resume(
                thread, *caller,
                approval_id=state['pending_approvals'][0]['approval_id'],
                execution_id='explicit-name-assignment',
                approved=True,
            )
            self.assertEqual(
                completed['results']['assign_employee'].output['employee_id'],
                self.employee.pk,
            )
            self.assertEqual(ProjectMember.objects.count(), 1)
            duplicate = service.turn(
                thread, *caller,
                f'Assign {self.employee.first_name} {self.employee.last_name} to the {self.project.name}.',
            )
        self.assertEqual(duplicate['decision'].outcome, 'direct_response')
        self.assertIn('already assigned', duplicate['final_response'])
        self.assertEqual(ProjectMember.objects.count(), 1)
        planner.invoke.assert_not_called()

    @patch.dict('os.environ', {'AGENTIX_CHECKPOINT_DSN': ''})
    def test_multiple_named_employees_and_saved_top_team_without_a_checkpoint_ranking(self):
        first = self.employee
        second = Employee.objects.create(
            department=self.department, employee_code='MATCH-MULTI',
            first_name='Samira', last_name='Singh',
        )
        EmployeeAIProfile.objects.create(
            employee=second, **model_to_dict(first.ai_profile, exclude=['id', 'employee']),
        )
        EmployeeSkill.objects.create(employee=second, skill=self.skill, proficiency=4, years_experience=3)
        for rank, employee in enumerate((first, second), 1):
            Recommendation.objects.create(project=self.project, employee=employee,
                                          score=Decimal('0.85'), rank=rank, status='approved')
        planner = Mock()
        caller = (self.owner, self.company.pk)
        explicit = f'Assign {first.first_name} {first.last_name} and Samira Singh to {self.project.name}.'
        with open_postgres_checkpoints(setup=True) as store:
            service = SupervisorConversations(
                self.registry, store, mode='real', planner=planner,
                grants=lambda _: (self.all_capabilities, self.permissions),
            )
            thread = service.create_thread(*caller)
            state = service.turn(thread, *caller, f'Assign the top two recommended employees to this project.',
                                 project_id=self.project.pk, execution_id='saved-team')
            self.assertEqual(len(state['plan'].tasks), 2)
            self.assertFalse(ProjectMember.objects.exists())
            state = service.resume(thread, *caller, approval_id=state['pending_approvals'][0]['approval_id'],
                                   execution_id='saved-team', approved=False)
            if state['pending_approvals']:
                state = service.resume(thread, *caller, approval_id=state['pending_approvals'][0]['approval_id'],
                                       execution_id='saved-team', approved=False)
            self.assertFalse(ProjectMember.objects.exists())
            state = service.turn(thread, *caller, explicit, execution_id='explicit-team')
            self.assertEqual(len(state['plan'].tasks), 2)
            self.assertFalse(ProjectMember.objects.exists())
            for _ in range(2):
                approval, = state['pending_approvals']
                state = service.resume(thread, *caller, approval_id=approval['approval_id'],
                                       execution_id='explicit-team', approved=True)
            self.assertEqual(set(ProjectMember.objects.values_list('employee_id', flat=True)), {first.pk, second.pk})
            again = service.turn(thread, *caller, explicit)
            self.assertEqual(again['decision'].outcome, 'direct_response')
            self.assertEqual(ProjectMember.objects.count(), 2)
        planner.invoke.assert_not_called()

    def dispatch_approved(self, capability, values, *, context=None):
        context = context or self.context(capability=capability)
        inputs = self.registry.lookup(capability)[1].input_schema.model_validate(
            values, strict=True,
        )
        approval = {
            'status': 'approved',
            'capability': capability,
            'thread_id': context.thread_id,
            'execution_id': context.execution_id,
            'task_id': context.task_id,
            'user_id': context.user_id,
            'company_id': context.company_id,
            'inputs': inputs.model_dump(mode='json'),
            'review': matching_approval_review(capability, inputs, context),
        }
        return dispatch_real(
            self.registry, capability, inputs, context, approval=approval,
        )

    def plan_rank_then_save(self):
        planner = Mock()
        planner.invoke.return_value = {
            'parsed': {
                'outcome': 'plan',
                'response': 'Prepared employee ranking and recommendation saving.',
                'plan': {
                    'goal': 'Rank employees and save recommendations after approval.',
                    'tasks': [
                        {
                            'task_id': 'rank',
                            'capability': 'matching.rank',
                            'description': 'Run the existing employee matcher.',
                            'inputs': {'project_id': self.project.pk},
                        },
                        {
                            'task_id': 'save',
                            'capability': 'matching.save_recommendations',
                            'description': 'Save the genuine ranking after approval.',
                            'depends_on': ['rank'],
                            'references': {
                                'ranking': {'task_id': 'rank', 'field': 'structured_output'},
                            },
                        },
                    ],
                },
            },
            'raw': AIMessage(content=''),
        }
        service = SupervisorConversations(
            self.registry,
            memory_checkpoints(),
            mode='real',
            planner=planner,
            grants=lambda _scope: (self.all_capabilities, self.permissions),
        )
        thread = service.create_thread(self.owner, self.company.pk)
        state = service.turn(
            thread,
            self.owner,
            self.company.pk,
            f'Rank and save employee recommendations for project {self.project.pk}.',
            project_id=self.project.pk,
            execution_id='matching-save-approval',
        )
        return service, thread, state

    def test_supervisor_saves_only_verified_xgboost_rank_after_approval(self):
        service, thread, state = self.plan_rank_then_save()

        self.assertIn(
            'rank', state.get('results', {}),
            f"decision={state.get('decision')} errors={state.get('errors')}",
        )
        self.assertEqual(state['results']['rank'].status, 'done')
        ranked = state['results']['rank'].output['structured_output']
        self.assertTrue(ranked['metadata']['complete'])
        self.assertEqual(len(state['pending_approvals']), 1)
        pending = state['pending_approvals'][0]
        self.assertEqual(pending['capability'], 'matching.save_recommendations')
        self.assertEqual(
            [row['employee_id'] for row in pending['review']['candidates']],
            [row['employee_id'] for row in ranked['candidates']],
        )
        self.assertFalse(Recommendation.objects.filter(project=self.project).exists())

        completed = service.resume(
            thread,
            self.owner,
            self.company.pk,
            approval_id=pending['approval_id'],
            execution_id='matching-save-approval',
            approved=True,
        )

        result = completed['results']['save'].output
        self.assertEqual(result['saved_count'], len(ranked['candidates']))
        saved = Recommendation.objects.get(project=self.project)
        self.assertEqual(saved.employee_id, self.employee.pk)
        self.assertEqual(saved.rank, ranked['candidates'][0]['rank'])
        self.assertEqual(
            saved.score,
            Decimal(str(ranked['candidates'][0]['model_score'])).quantize(Decimal('0.00001')),
        )
        self.assertEqual(saved.reason, ranked['candidates'][0]['explanation'])
        reused, _ = self.dispatch_approved(
            'matching.save_recommendations',
            {'ranking': ranked},
        )
        self.assertEqual(reused['saved_count'], 0)
        self.assertEqual(reused['reused_count'], 1)
        self.assertEqual(reused['recommendation_ids'], [saved.pk])
        self.assertEqual(Recommendation.objects.filter(project=self.project).count(), 1)
        receipts = DatabaseMutationReceipt.objects.filter(
            capability='matching.save_recommendations',
        )
        self.assertEqual(receipts.count(), 2)
        self.assertFalse(receipts.exclude(
            status=DatabaseMutationReceipt.Status.COMMITTED,
        ).exists())

    def test_saved_records_status_approved_assignment_removal_and_retry(self):
        service, thread, state = self.plan_rank_then_save()
        pending = state['pending_approvals'][0]
        completed = service.resume(
            thread,
            self.owner,
            self.company.pk,
            approval_id=pending['approval_id'],
            execution_id='matching-save-approval',
            approved=True,
        )
        saved_id = completed['results']['save'].output['recommendation_ids'][0]
        save_context = replace(
            service._context(self.owner, self.company.pk),
            thread_id=completed['thread_id'],
            execution_id='matching-save-approval',
            task_id='save',
        )
        save_inputs = self.registry.lookup('matching.save_recommendations')[1].input_schema.model_validate(
            state['pending_approvals'][0]['inputs'], strict=True,
        )
        # A retry of the original approved operation recovers its committed result.
        original_approval = completed['approval_records']['save']
        recovered, metadata = dispatch_real(
            self.registry, 'matching.save_recommendations', save_inputs,
            save_context, approval=original_approval,
        )
        self.assertTrue(recovered['duplicate_recovered'])
        self.assertTrue(metadata['duplicate_recovered'])
        self.assertEqual(Recommendation.objects.filter(project=self.project).count(), 1)

        listed, _ = dispatch_real(
            self.registry,
            'matching.list_recommendations',
            self.registry.lookup('matching.list_recommendations')[1].input_schema.model_validate(
                {'project_id': self.project.pk}, strict=True,
            ),
            self.context(capability='list'),
        )
        self.assertEqual(listed['total'], 1)
        self.assertEqual(listed['recommendations'][0]['id'], saved_id)

        updated, _ = self.dispatch_approved(
            'matching.update_recommendation_status',
            {
                'project_id': self.project.pk,
                'recommendation_id': saved_id,
                'status': 'approved',
            },
        )
        self.assertEqual(updated['recommendation']['status'], 'approved')
        assigned, _ = self.dispatch_approved(
            'matching.assign_project_member',
            {'project_id': self.project.pk, 'recommendation_id': saved_id},
        )
        self.assertEqual(assigned['employee_id'], self.employee.pk)
        self.assertEqual(ProjectMember.objects.filter(project=self.project).count(), 1)

        with self.assertRaises(DispatchFailure) as duplicate:
            self.dispatch_approved(
                'matching.assign_project_member',
                {'project_id': self.project.pk, 'recommendation_id': saved_id},
            )
        self.assertEqual(duplicate.exception.error.code, 'already_assigned')

        member_id = assigned['project_member_id']
        remove_context = self.context(
            capability='remove',
            execution_id='remove-approved-member',
        )
        remove_inputs = self.registry.lookup(
            'matching.remove_project_member',
        )[1].input_schema.model_validate({
            'project_id': self.project.pk,
            'project_member_id': member_id,
        }, strict=True)
        remove_approval = {
            'status': 'approved',
            'capability': 'matching.remove_project_member',
            'thread_id': remove_context.thread_id,
            'execution_id': remove_context.execution_id,
            'task_id': remove_context.task_id,
            'user_id': remove_context.user_id,
            'company_id': remove_context.company_id,
            'inputs': remove_inputs.model_dump(mode='json'),
            'review': matching_approval_review(
                'matching.remove_project_member', remove_inputs, remove_context,
            ),
        }
        removed, _ = dispatch_real(
            self.registry, 'matching.remove_project_member', remove_inputs,
            remove_context, approval=remove_approval,
        )
        self.assertTrue(removed['removed'])
        self.assertFalse(ProjectMember.objects.filter(pk=member_id).exists())
        recovered, metadata = dispatch_real(
            self.registry, 'matching.remove_project_member', remove_inputs,
            remove_context, approval=remove_approval,
        )
        self.assertTrue(recovered['duplicate_recovered'])
        self.assertTrue(metadata['duplicate_recovered'])

    def test_assignment_requires_approved_same_company_candidate_and_member_role(self):
        recommendation = Recommendation.objects.create(
            project=self.project,
            ai_agent=self.agent,
            score=Decimal('0.75000'),
            rank=1,
            status='approved',
        )
        assigned, _ = self.dispatch_approved(
            'matching.assign_project_member',
            {'project_id': self.project.pk, 'recommendation_id': recommendation.pk},
        )
        self.assertIsNone(assigned['employee_id'])
        self.assertEqual(assigned['ai_agent_id'], self.agent.pk)
        self.assertEqual(assigned['member_type'], 'ai_agent')

        pending = Recommendation.objects.create(
            project=self.project,
            employee=self.employee,
            score=Decimal('0.70000'),
            rank=2,
            status='pending',
        )
        with self.assertRaises(DispatchFailure) as not_approved:
            self.dispatch_approved(
                'matching.assign_project_member',
                {'project_id': self.project.pk, 'recommendation_id': pending.pk},
            )
        self.assertEqual(
            not_approved.exception.error.code,
            'recommendation_not_approved',
        )

    def test_company_scoping_and_current_employee_eligibility(self):
        other_user = get_user_model().objects.create_user(
            username='other-matching-company',
        )
        other_company = Company.objects.create(
            name='Other matching company',
            created_by_user=other_user,
        )
        CompanyUser.objects.create(
            company=other_company,
            user=other_user,
            role=CompanyUser.Role.OWNER,
        )
        foreign_context = replace(
            self.context(user=other_user, capability='matching.list_recommendations'),
            company_id=other_company.pk,
            permissions=frozenset({'projects.read'}),
        )
        listing = self.registry.lookup('matching.list_recommendations')[1].input_schema.model_validate(
            {'project_id': self.project.pk}, strict=True,
        )
        with self.assertRaises(DispatchFailure) as foreign_project:
            dispatch_real(
                self.registry, 'matching.list_recommendations', listing, foreign_context,
            )
        self.assertEqual(foreign_project.exception.error.code, 'not_found')

        recommendation = Recommendation.objects.create(
            project=self.project,
            employee=self.employee,
            score=Decimal('0.85000'),
            rank=1,
            status='approved',
        )
        EmployeeAIProfile.objects.filter(employee=self.employee).update(
            employment_status='inactive',
        )
        with self.assertRaises(DispatchFailure) as ineligible:
            self.dispatch_approved(
                'matching.assign_project_member',
                {'project_id': self.project.pk, 'recommendation_id': recommendation.pk},
            )
        self.assertEqual(ineligible.exception.error.code, 'candidate_ineligible')
        self.assertFalse(ProjectMember.objects.filter(project=self.project).exists())

    def test_company_and_role_isolation_and_approval_are_enforced(self):
        recommendation = Recommendation.objects.create(
            project=self.project,
            employee=self.employee,
            score=Decimal('0.85000'),
            rank=1,
        )
        member_context = replace(
            self.context(user=self.member, capability='matching.assign_project_member'),
            permissions=frozenset({'projects.read', 'workforce.read'}),
        )
        inputs = self.registry.lookup('matching.assign_project_member')[1].input_schema.model_validate(
            {'project_id': self.project.pk, 'recommendation_id': recommendation.pk},
            strict=True,
        )
        with self.assertRaises(DispatchFailure) as denied:
            dispatch_real(
                self.registry, 'matching.assign_project_member', inputs, member_context,
            )
        self.assertEqual(denied.exception.error.code, 'unauthorized')

        owner_context = self.context(capability='matching.update_recommendation_status')
        status_inputs = self.registry.lookup(
            'matching.update_recommendation_status',
        )[1].input_schema.model_validate({
            'project_id': self.project.pk,
            'recommendation_id': recommendation.pk,
            'status': 'approved',
        }, strict=True)
        with self.assertRaises(DispatchFailure) as approval_required:
            dispatch_real(
                self.registry, 'matching.update_recommendation_status',
                status_inputs, owner_context,
            )
        self.assertEqual(approval_required.exception.error.code, 'approval_required')
        self.assertEqual(recommendation.status, 'pending')
