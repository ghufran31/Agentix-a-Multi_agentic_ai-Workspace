import json
from unittest.mock import Mock, patch
from uuid import uuid4

from django.test import TransactionTestCase, override_settings
from langchain_core.messages import AIMessage

from projects.models import Project
from workforce.models import EmployeeAIProfile

from .agents.matching import test_matching
from .graph.checkpoints import open_postgres_checkpoints
from .graph.conversations import SupervisorConversations
from .models import WorkspaceConversation, WorkspaceRun
from .workspace_runs import claim_next_run, enqueue_run, execute_claimed_run


@override_settings(CHANNEL_LAYERS={'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}})
@patch.dict('os.environ', {'AGENTIX_CHECKPOINT_DSN': ''})
class WorkspaceStaffingTests(TransactionTestCase):
    request = ('Analyze staffing risks for the Fixture project, compare workloads, and recommend suitable employees. '
               'Also explain the trade-offs in light of the project requirements.')
    followup = 'Which of those recommended employees has the lowest current workload and why recommend them?'

    def setUp(self):
        test_matching.MatchingTests.setUpTestData.__func__(self)
        EmployeeAIProfile.objects.filter(employee=self.employees[0]).update(current_workload=10)
        self.chat = WorkspaceConversation.objects.create(
            user=self.context.user, company=self.context.company, title='Staffing',
        )
        with open_postgres_checkpoints(setup=True):
            pass

    def response(self, rank_project='Fixture'):
        return {'parsed': {'outcome': 'plan', 'response': 'Ready', 'plan': {'goal': 'Staffing plan', 'tasks': [
            {'task_id': 'project_overview', 'capability': 'database.get_project', 'description': 'Read project',
             'inputs': {'project_id': 'Fixture'}, 'depends_on': ['rank'],
             'references': {'project_id': {'task_id': 'rank', 'field': 'structured_output'}}},
            {'task_id': 'requirements', 'capability': 'project.list_requirements', 'description': 'Get requirements',
             'inputs': {'project_id': 'Fixture'}},
            {'task_id': 'rank', 'capability': 'matching.rank', 'description': 'Rank candidates',
             'inputs': {'project_id': rank_project, 'top_n': 2}},
        ]}}}

    def execute(self, request, planner):
        run, _ = enqueue_run(self.chat.pk, uuid4(), request)
        with patch('orchestrator.workspace_runs.SupervisorConversations',
                   side_effect=lambda *a, **kw: SupervisorConversations(*a, planner=planner, **kw)):
            execute_claimed_run(claim_next_run())
        run.refresh_from_db()
        return run

    def test_staffing_reuses_named_project_and_workload_through_worker(self):
        planner = Mock()
        planner.invoke.return_value = self.response()
        run = self.execute(self.request, planner)
        self.assertEqual(run.status, WorkspaceRun.Status.COMPLETED)
        self.assertEqual(set(run.events.filter(event_type='agent_completed').values_list('data__task_id', flat=True)),
                         {'project_overview', 'requirements', 'rank'})
        self.assertTrue(run.events.get(event_type='planner_decision').data['project_binding_repaired'])
        self.assertIn('Staffing analysis', run.events.get(event_type='run.completed').data['text'])
        followup = self.execute(self.followup, planner)
        self.assertIn('lowest recorded workload was 10.00', followup.events.get(event_type='run.completed').data['text'])
        self.assertFalse(followup.events.filter(event_type='agent_started').exists())
        planner.invoke.assert_called_once()
        evidence = json.loads(planner.invoke.call_args.args[0][-2].content.split('\n', 1)[1])
        catalog = {entry['name']: entry for entry in evidence['capabilities']}
        self.assertGreater(len(catalog), 10)
        self.assertIn('maximum=25', catalog['matching.rank']['inputs']['top_n'])
        self.assertIn('maximum=25', catalog['project.list_requirements']['inputs']['limit'])
        self.assertIn('project_id', catalog['database.get_project']['inputs'])

    @override_settings(AGENTIX_WORKFLOW_PARALLELISM=1)
    def test_bounded_staffing_and_project_comparison_need_no_planner(self):
        planner = Mock()
        staffing = self.execute(
            'Analyze staffing risks for the Fixture project, compare workloads, and recommend suitable employees.',
            planner,
        )
        self.assertEqual(staffing.status, WorkspaceRun.Status.COMPLETED)
        self.assertIn('Staffing analysis', staffing.events.get(event_type='run.completed').data['text'])
        self.assertEqual(staffing.events.filter(event_type='agent_completed').count(), 4)
        followup = self.execute(self.followup, planner)
        self.assertIn('lowest recorded workload was 10.00', followup.events.get(event_type='run.completed').data['text'])
        other = Project.objects.create(company=self.context.company, name='Other fixture')
        comparison = self.execute(f'Compare projects {self.project.pk} and {other.pk}.', planner)
        self.assertEqual(comparison.status, WorkspaceRun.Status.COMPLETED)
        reply = comparison.events.get(event_type='run.completed').data['text']
        self.assertIn('Project comparison', reply)
        self.assertIn(other.name, reply)
        planner.invoke.assert_not_called()

    def test_followup_after_failed_plan_ignores_an_older_verified_ranking(self):
        planner = Mock()
        planner.invoke.return_value = self.response()
        self.assertEqual(self.execute(self.request, planner).status, WorkspaceRun.Status.COMPLETED)
        other = Project.objects.create(company=self.context.company, name='Other fixture')
        planner.invoke.return_value = self.response(rank_project=other.name)
        failed = self.execute(self.request, planner)
        self.assertEqual(failed.status, WorkspaceRun.Status.FAILED)
        diagnostic = failed.events.get(event_type='planner_decision').data['planner_diagnostic']
        self.assertEqual(diagnostic['plan_validation']['field'], 'project_id')
        self.assertEqual(diagnostic['plan_validation']['source_task_id'], 'rank')
        self.assertFalse(failed.events.filter(event_type='agent_started').exists())
        for _ in range(2):
            followup = self.execute(self.followup, planner)
            reply = followup.events.get(event_type='run.completed').data['text']
            self.assertIn('previous workflow did not complete', reply)
            self.assertNotIn('10.00', reply)
            self.assertFalse(followup.events.filter(event_type='agent_started').exists())
        self.assertEqual(planner.invoke.call_count, 2)

    def test_worker_uses_full_authorized_catalog_and_previous_turn_on_first_call(self):
        planner = Mock()
        prior = 'Find employees who know Python.'
        self.assertEqual(self.execute(prior, planner).status, WorkspaceRun.Status.COMPLETED)
        planner.invoke.assert_not_called()

        def choose(messages):
            evidence = json.loads(messages[-2].content.split('\n', 1)[1])
            names = {entry['name'] for entry in evidence['capabilities']}
            if 'database.list_employee_skills' not in names or prior not in [msg.content for msg in messages]:
                return {'parsed': {'outcome': 'direct_response', 'response': 'Please name the operation.'}}
            self.assertNotIn('gmail.send', names)
            self.assertTrue(any(row['capability'] == 'database.list_employees' for row in evidence['previous_results']))
            return self.response()

        planner.invoke.side_effect = choose
        run = self.execute(self.request, planner)
        self.assertEqual(run.status, WorkspaceRun.Status.COMPLETED)
        self.assertEqual(run.events.filter(event_type='agent_started').count(), 3)
        planner.invoke.assert_called_once()

    def test_ungrounded_decision_still_stops_with_no_dispatch(self):
        planner = Mock()
        planner.invoke.return_value = {'parsed': {
            'outcome': 'direct_response', 'response': 'Please name the operation and record.',
        }}
        run = self.execute(self.request, planner)
        decision = run.events.get(event_type='planner_decision').data
        self.assertEqual(decision['error_code'], 'ungrounded_decision')
        self.assertGreater(decision['planner_diagnostic']['request_size']['capability_count'], 10)
        self.assertFalse(run.events.filter(event_type='agent_started').exists())
        planner.invoke.assert_called_once()

    def test_bad_structured_output_does_not_retry(self):
        planner = Mock()
        for detail, category in (
            ({'parsing_error': ValueError('Synthetic parser failure')}, 'parser_error'),
            ({'raw': AIMessage(content='', response_metadata={'finish_reason': 'length'})}, 'truncated_decision'),
        ):
            with self.subTest(category=category):
                planner.reset_mock()
                planner.invoke.return_value = {
                    'parsed': {'outcome': 'unsupported', 'response': 'Unusable partial content'}, **detail,
                }
                run = self.execute(self.request, planner)
                self.assertEqual(run.status, WorkspaceRun.Status.FAILED)
                decision = run.events.get(event_type='planner_decision').data
                self.assertEqual(decision['planner_diagnostic']['stage'], 'structured_parse')
                self.assertEqual(decision['planner_diagnostic']['category'], category)
                self.assertFalse(run.events.filter(event_type='agent_started').exists())
                planner.invoke.assert_called_once()
