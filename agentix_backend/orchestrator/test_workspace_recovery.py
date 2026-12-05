from unittest.mock import Mock, patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TransactionTestCase, override_settings

from companies.models import Company, CompanyUser
from workforce.models import Department
from .agents.research.schemas import ResearchResult
from .core.plan_schemas import ExecutionError, TaskResult
from .graph.checkpoints import open_postgres_checkpoints
from .graph.conversations import SupervisorConversations
from .graph.recovery import retryable_task_ids
from .models import WorkspaceConversation, WorkspaceRun
from .workspace_runs import RunConflict, change_run, claim_next_run, enqueue_run, execute_claimed_run


class RecoveryPolicyTests(SimpleTestCase):
    def test_only_confirmed_temporary_read_failures_can_retry(self):
        results = {}
        for identifier, capability, code, status in [
            ('research', 'research.search', 'specialist_provider_error', 503),
            ('bad_input', 'research.search', 'invalid_task_output', None),
            ('send', 'gmail.send', 'specialist_timeout', 504),
            ('database_write', 'database.create_department', 'specialist_timeout', 504),
        ]:
            results[identifier] = TaskResult(
                task_id=identifier, agent='fixture', capability=capability, status='failed',
                error=ExecutionError(code=code, message='Synthetic failure'),
                metadata={'provider_status': status},
            )
        self.assertEqual(retryable_task_ids({'results': results}), ['research'])


@override_settings(CHANNEL_LAYERS={'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}})
@patch.dict('os.environ', {'AGENTIX_CHECKPOINT_DSN': ''})
class WorkspaceRecoveryTests(TransactionTestCase):
    def setUp(self):
        owner = get_user_model().objects.create_user(username='recovery-owner')
        self.company = Company.objects.create(name='Recovery fixtures', created_by_user=owner)
        CompanyUser.objects.create(company=self.company, user=owner, role=CompanyUser.Role.OWNER)
        self.chat = WorkspaceConversation.objects.create(user=owner, company=self.company, title='Recovery')
        with open_postgres_checkpoints(setup=True):
            pass

    @patch('orchestrator.core.specialist_dispatch.execute_research')
    def test_retry_reopens_checkpoint_and_preserves_the_committed_write(self, research):
        question = 'Find synthetic source evidence.'
        source = 'https://example.org/fixture'
        research.side_effect = [
            ResearchResult(question=question, status='error', provider_status=503, errors=['LLMProviderError']),
            ResearchResult(question=question, status='ok', model_responses=1, tokens=30,
                           summary={'answer': 'Fixture', 'findings': [{'claim': 'Fixture evidence.', 'urls': [source]}]},
                           sources=[{'title': 'Fixture source', 'url': source, 'excerpt': 'Synthetic', 'provider': 'webpage'}]),
        ]
        department = Department.objects.create(company=self.company, name='Existing team')
        planner = Mock()
        planner.invoke.return_value = {'parsed': {'outcome': 'plan', 'response': 'Plan', 'plan': {
            'goal': 'Test separate read and write paths',
            'tasks': [
                {'task_id': 'research', 'capability': 'research.search', 'description': 'Read evidence',
                 'inputs': {'question': question}},
                {'task_id': 'write', 'capability': 'database.create_department', 'description': 'Create department',
                 'inputs': {'name': 'Approved team'}},
                {'task_id': 'child', 'capability': 'database.get_department', 'description': 'Retrieve existing team',
                 'inputs': {'department_id': department.pk}, 'depends_on': ['research']},
            ],
        }}}
        run, _ = enqueue_run(self.chat.pk, uuid4(), 'Find evidence and create the approved team.')
        with patch('orchestrator.workspace_runs.SupervisorConversations',
                   side_effect=lambda *a, **kw: SupervisorConversations(*a, planner=planner, **kw)):
            execute_claimed_run(claim_next_run())
            run.refresh_from_db()
            self.assertEqual(run.status, WorkspaceRun.Status.WAITING)
            planning_calls = planner.invoke.call_count
            self.assertIn(planning_calls, (1, 2))
            change_run(self.chat.pk, run.pk, 'approve', approval_id=run.approval_id, can_decide=True)
            execute_claimed_run(claim_next_run())
            run.refresh_from_db()
            self.assertEqual(run.status, WorkspaceRun.Status.COMPLETED)
            partial = run.events.get(event_type='run.completed')
            self.assertEqual(partial.data.get('retry_task_ids'), ['research'])
            self.assertEqual(Department.objects.filter(company=self.company, name='Approved team').count(), 1)
            change_run(self.chat.pk, run.pk, 'retry')
            change_run(self.chat.pk, run.pk, 'retry')
            self.assertEqual(run.events.filter(event_type='run.retry_queued').count(), 1)
            execute_claimed_run(claim_next_run())
        run.refresh_from_db()
        self.assertEqual(run.status, WorkspaceRun.Status.COMPLETED)
        final = run.events.filter(event_type='run.completed').last()
        self.assertEqual(final.data['message_id'], partial.data['message_id'])
        self.assertNotIn('retry_task_ids', final.data)
        self.assertEqual(self.chat.messages.count(), 2)
        self.assertEqual(Department.objects.filter(company=self.company, name='Approved team').count(), 1)
        self.assertEqual(run.events.filter(event_type='agent_started', data__task_id='write').count(), 1)
        self.assertEqual(run.events.filter(event_type='agent_started', data__task_id='child').count(), 1)
        self.assertEqual(research.call_count, 2)
        self.assertEqual(planner.invoke.call_count, planning_calls)
        with self.assertRaises(RunConflict):
            change_run(self.chat.pk, run.pk, 'retry')
