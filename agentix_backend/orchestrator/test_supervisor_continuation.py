from datetime import date, timedelta
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TransactionTestCase

from companies.models import Company, CompanyUser
from orchestrator.core.agent_registry import specialist_registry
from orchestrator.core.execution_context import ExecutionContext
from orchestrator.graph.checkpoints import open_postgres_checkpoints
from orchestrator.graph.clarifications import continue_draft
from orchestrator.graph.conversations import SupervisorConversations
from projects.models import Project, ProjectRequirement


class ClarificationSchemaTests(SimpleTestCase):
    def test_opaque_gmail_id_is_parsed_by_the_registered_schema(self):
        name = 'gmail.get_message'
        registry = specialist_registry()
        context = ExecutionContext(1, 2, frozenset({name}), frozenset({'gmail.read'}))
        pending = {'task_id': 'mail', 'field': 'message_id', 'draft': {
            'goal': 'Retrieve an email', 'tasks': [{
                'task_id': 'mail', 'capability': name, 'description': 'Retrieve the requested email.',
            }],
        }}
        decision = continue_draft(pending, 'Message id: 18d0abc123', registry.visible(context), None)
        self.assertEqual(decision.plan.tasks[0].inputs, {'message_id': '18d0abc123'})
        self.assertEqual(continue_draft(pending, '18d0abc123', {}, None).outcome, 'unsupported')


@patch.dict('os.environ', {'AGENTIX_CHECKPOINT_DSN': ''})
class SupervisorContinuationTests(TransactionTestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='continuation-owner')
        self.company = Company.objects.create(name='Continuation', created_by_user=self.user)
        CompanyUser.objects.create(user=self.user, company=self.company, role=CompanyUser.Role.OWNER)
        self.project = Project.objects.create(
            pk=4, company=self.company, name='Fixture', deadline=date.today() + timedelta(days=30),
        )
        self.planner = Mock()
        self.registry = specialist_registry()

    def service(self, store):
        return SupervisorConversations(
            self.registry, store, mode='real', planner=self.planner,
            grants=lambda _: ({'matching.rank', 'database.get_employee', 'database.get_employee_profile',
                               'project.get_requirement'},
                              {'projects.read', 'workforce.read'}),
        )

    @patch('orchestrator.graph.nodes.dispatch_real')
    def test_project_reply_restores_matching_intent_after_reopen(self, dispatch):
        self.planner.invoke.side_effect = [
            {'parsed': {'outcome': 'clarification', 'response': 'Which project?'}},
            {'parsed': {'outcome': 'plan', 'response': 'Prepare ranking', 'plan': {
                'goal': 'Find employees', 'tasks': [{
                    'task_id': 'rank', 'capability': 'matching.rank', 'description': 'Rank employees',
                    'inputs': {'project_id': 4, 'top_n': 'not-a-number'},
                }],
            }}},
        ]
        dispatch.return_value = ({'success': True, 'answer': 'Fixture'}, {})
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            thread = service.create_thread(self.user, self.company.pk)
            first = service.turn(thread, self.user, self.company.pk, 'Find the best employees for my project.')
        self.assertEqual(first['decision'].outcome, 'clarification')
        with open_postgres_checkpoints() as store:
            continued = self.service(store).turn(thread, self.user, self.company.pk, 'Project 4.')
        self.assertEqual(continued['decision'].outcome, 'plan')
        self.assertEqual(dispatch.call_args.args[2].project_id, 4)
        self.assertIn('project', first['final_response'].lower())
        self.assertIsNone(continued['pending_request'])
        self.planner.invoke.assert_not_called()

    @patch('orchestrator.graph.nodes.dispatch_real')
    def test_schema_driven_clarification_resumes_a_different_capability(self, dispatch):
        dispatch.return_value = ({'profile': {
            'id': 1, 'employee_id': 27, 'job_title': 'Engineer', 'education': None,
            'experience_years': '4', 'performance_score': None, 'availability_status': 'available',
            'current_workload': '0', 'previous_project_score': None, 'completed_projects': 0,
            'employment_status': 'active', 'updated_at': '2026-12-04',
        }}, {})
        self.planner.invoke.return_value = {'parsed': {'outcome': 'plan', 'response': 'Look up profile.', 'plan': {
            'goal': 'Get employee profile', 'tasks': [{
                'task_id': 'profile', 'capability': 'database.get_employee_profile',
                'description': 'Read the employee profile.', 'inputs': {},
            }],
        }}}
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            thread = service.create_thread(self.user, self.company.pk)
            first = service.turn(thread, self.user, self.company.pk, 'Show an employee AI profile.')
            self.assertEqual(first['decision'].outcome, 'clarification')
            self.assertIn('employee id', first['final_response'].lower())
            self.assertEqual(first['pending_request']['field'], 'employee_id')
        with open_postgres_checkpoints() as store:
            service = self.service(store)
            invalid = service.turn(thread, self.user, self.company.pk, 'unknown')
            self.assertEqual(invalid['decision'].outcome, 'clarification')
            dispatch.assert_not_called()
            continued = service.turn(thread, self.user, self.company.pk, 'Employee #27.')
        self.assertEqual(continued['decision'].plan.tasks[0].inputs, {'employee_id': 27})
        self.assertEqual(continued['results']['profile'].status, 'done')
        self.assertIsNone(continued['pending_request'])
        dispatch.assert_called_once()
        self.planner.invoke.assert_called_once()

    def test_foreign_project_reply_keeps_pending_request_without_disclosure(self):
        foreign_owner = get_user_model().objects.create_user(username='other-continuation-owner')
        foreign_company = Company.objects.create(name='Other', created_by_user=foreign_owner)
        Project.objects.create(pk=77, company=foreign_company, name='Hidden')
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            thread = service.create_thread(self.user, self.company.pk)
            service.turn(thread, self.user, self.company.pk, 'Find the best employees for my project.')
            foreign = service.turn(thread, self.user, self.company.pk, 'Project 77.')
            missing = service.turn(thread, self.user, self.company.pk, 'Project 78.')
        self.assertEqual(foreign['decision'].outcome, 'clarification')
        self.assertEqual(foreign['final_response'], missing['final_response'])
        self.assertIsNone(missing.get('project_id'))
        self.assertEqual(missing['pending_request']['field'], 'project_id')
        self.planner.invoke.assert_not_called()

    def test_two_required_fields_resume_the_same_real_lookup(self):
        requirement = ProjectRequirement.objects.create(project=self.project, requirement='Review access roles.')
        self.planner.invoke.return_value = {'parsed': {'outcome': 'plan', 'response': 'Look up requirement.', 'plan': {
            'goal': 'Read requirement', 'tasks': [{
                'task_id': 'lookup', 'capability': 'project.get_requirement',
                'description': 'Read the selected requirement.', 'inputs': {},
            }],
        }}}
        caller = (self.user, self.company.pk)
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            thread = service.create_thread(*caller)
            first = service.turn(thread, *caller, 'Show a project requirement.')
            self.assertEqual(first['pending_request']['field'], 'project_id')
            second = service.turn(thread, *caller, '4')
            self.assertEqual(second['pending_request']['field'], 'requirement_id')
        with open_postgres_checkpoints() as store:
            state = self.service(store).turn(thread, *caller, f'Requirement #{requirement.pk}')
        result = state['results']['lookup']
        self.assertEqual(result.output['requirement']['id'], requirement.pk)
        self.assertEqual(result.output['requirement']['project_id'], self.project.pk)
        self.assertIsNone(state['pending_request'])
        self.planner.invoke.assert_called_once()
