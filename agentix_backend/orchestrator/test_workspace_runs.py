import signal
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from companies.models import Company, CompanyUser
from .core.matching_capabilities import (
    MATCHING_MUTATION_CAPABILITIES,
    MATCHING_READ_CAPABILITIES,
)
from .core.plan_schemas import ExecutionError, ExecutionPlan, ExecutionSummary, PlannerDecision, TaskResult
from .graph.events import workspace_presentation
from .management.commands import run_workspace_worker
from .models import WorkspaceConversation, WorkspaceRun
from .workspace_runs import claim_next_run, execute_claimed_run, stream_summary, workspace_grants


class WorkspacePresentationTests(SimpleTestCase):
    def present(self, capability, output):
        return workspace_presentation(TaskResult(task_id='fixture', agent=capability.split('.')[0],
                                                 capability=capability, status='done', output=output))

    def test_mail_cards_omit_bodies_and_mailbox_identifiers(self):
        result = self.present('gmail.get_thread', {'messages': [{
            'sender': 'Synthetic sender', 'subject': 'Meeting notes', 'body': 'Private content',
            'thread_id': 'opaque', 'message_id': 'opaque',
        }]})
        self.assertEqual(result, {'messages': [{'sender': 'Synthetic sender', 'subject': 'Meeting notes'}]})

    def test_ranked_skills_and_document_quotes_are_projected(self):
        ranking = self.present('matching.rank', {'structured_output': {'candidates': [{
            'employee_id': 4, 'rank': 1, 'model_score': 0.8, 'matched_skills': ['Python'],
        }]}})
        self.assertEqual(ranking['candidates'][0]['matched_skills'], ['Python'])
        result = self.present('rag.answer', {'answer': 'Synthetic answer', 'citations': [{
            'title': 'Handbook', 'page': 2, 'quote': 'Synthetic quote', 'document_id': 4,
        }]})
        self.assertEqual(result, {'answer': 'Synthetic answer',
                                  'citations': [{'title': 'Handbook', 'page': 2, 'quote': 'Synthetic quote'}]})


class WorkspaceWorkerCommandTests(SimpleTestCase):
    def test_matching_capabilities_are_granted_by_company_role(self):
        writer_capabilities, writer_permissions = workspace_grants(
            SimpleNamespace(role='owner'),
        )
        member_capabilities, member_permissions = workspace_grants(
            SimpleNamespace(role='member'),
        )

        self.assertTrue(MATCHING_READ_CAPABILITIES <= writer_capabilities)
        self.assertTrue(MATCHING_MUTATION_CAPABILITIES <= writer_capabilities)
        self.assertTrue(MATCHING_READ_CAPABILITIES <= member_capabilities)
        self.assertFalse(MATCHING_MUTATION_CAPABILITIES & member_capabilities)
        self.assertIn('projects.write', writer_permissions)
        self.assertIn('approvals.decide', writer_permissions)
        self.assertNotIn('projects.write', member_permissions)
        self.assertNotIn('approvals.decide', member_permissions)

    def test_sigterm_finishes_active_run_and_stops_claiming(self):
        claimed_run = object()
        with (
            patch.object(run_workspace_worker.signal, 'signal', return_value=signal.SIG_DFL) as install,
            patch.object(run_workspace_worker, 'claim_next_run', return_value=claimed_run) as claim,
            patch.object(run_workspace_worker, 'execute_claimed_run') as execute,
            patch.object(run_workspace_worker, 'close_old_connections') as close,
        ):
            execute.side_effect = lambda _run: install.call_args.args[1](signal.SIGTERM, None)
            run_workspace_worker.Command().handle(once=False)

        claim.assert_called_once_with()
        execute.assert_called_once_with(claimed_run)
        install.assert_called_with(signal.SIGTERM, signal.SIG_DFL)
        self.assertEqual(close.call_count, 2)


class WorkspaceRunTests(APITestCase):
    def setUp(self):
        users = get_user_model()
        owner = users.objects.create_user(username='run-owner')
        self.peer = users.objects.create_user(username='run-peer')
        company = Company.objects.create(name='Synthetic', created_by_user=owner)
        for user in (owner, self.peer):
            CompanyUser.objects.create(company=company, user=user)
        self.chat = WorkspaceConversation.objects.create(user=owner, company=company, title='Run')
        self.url = reverse('workspace-runs', args=[company.pk, self.chat.pk])
        self.client.force_authenticate(owner)

    def test_idempotency_conflicts_and_scope(self):
        request = {'request_id': str(uuid4()), 'message': 'Read project 42'}
        created = self.client.post(self.url, request, format='json')
        self.assertEqual(created.status_code, 202)
        repeated = self.client.post(self.url, request, format='json')
        self.assertEqual(repeated.data['run_id'], created.data['run_id'])
        self.assertEqual(self.client.post(self.url, {**request, 'message': 'Different'}, format='json').status_code, 409)
        self.assertEqual(self.client.post(self.url, {**request, 'request_id': str(uuid4())}, format='json').status_code, 409)
        self.assertEqual(self.chat.messages.count(), 1)
        self.client.force_authenticate(self.peer)
        self.assertEqual(self.client.post(self.url, request, format='json').status_code, 404)

    @patch('orchestrator.workspace_runs.execute_graph')
    def test_worker_commits_result_and_streams_only_public_text(self, graph):
        self.client.post(self.url, {'request_id': str(uuid4()), 'message': 'Read project'}, format='json')
        run = claim_next_run()
        self.assertIsNone(claim_next_run())
        plan = ExecutionPlan(goal='Read', tasks=[{'task_id': 'read', 'description': 'Read', 'capability': 'database.get_project'}])
        task = TaskResult(task_id='read', agent='database', capability='database.get_project',
                          status='done', output={'execution_results': [{'data': {'project': {
                              'id': 42, 'status': 'draft', 'private': 'SECRET',
                          }}}]})
        graph.return_value = {
            'decision': PlannerDecision(outcome='plan', response='Plan', plan=plan),
            'execution_summary': ExecutionSummary(request='Read', goal='Read', plan=plan, status='done',
                                                  completed=[task], failed=[], blocked=[], errors=[]),
        }
        execute_claimed_run(run)
        run.refresh_from_db()
        self.assertEqual(run.status, WorkspaceRun.Status.COMPLETED)
        final = self.chat.messages.get(role='assistant').content
        deltas = run.events.filter(event_type='response.delta').order_by('id').values_list('data', flat=True)
        self.assertEqual(''.join(delta['text'] for delta in deltas), final)
        self.assertEqual(final, 'Found project #42 (status draft).')
        self.assertNotIn('SECRET', final + str(list(run.events.values_list('data', flat=True))))


    @patch('orchestrator.workspace_runs.execute_graph', side_effect=RuntimeError('private diagnostic'))
    def test_failure_is_persisted_without_raw_exception(self, graph):
        self.client.post(self.url, {'request_id': str(uuid4()), 'message': 'Read project'}, format='json')
        run = claim_next_run()
        execute_claimed_run(run)
        run.refresh_from_db()
        self.assertEqual(run.status, WorkspaceRun.Status.FAILED)
        self.assertEqual(run.events.latest('id').event_type, 'run.failed')
        self.assertNotIn('private diagnostic', self.chat.messages.get(role='assistant').content)

    @override_settings(GROQ_API_KEY='groq-test-secret')
    def test_summary_preserves_findings_and_safe_failure_reasons(self):
        self.client.post(self.url, {'request_id': str(uuid4()), 'message': 'Research and rank'}, format='json')
        run = claim_next_run()
        research = TaskResult(task_id='research', agent='research', capability='research.search',
                              status='done', output={
                                  'sources': [{'url': 'https://example.com/', 'title': 'Fixture release notes',
                                               'provider': 'webpage', 'excerpt': 'Offline support'}],
                                  'summary': {'findings': [{'claim': 'The release adds offline support. <think>private</think>',
                                                            'urls': ['https://example.com/']}]},
                              })
        blocked = TaskResult(task_id='rank', agent='matching', capability='matching.rank',
                             status='blocked', error=ExecutionError(code='approval_rejected',
                                                                    message='groq-test-secret'))
        failed = TaskResult(task_id='lookup', agent='database', capability='database.get_project',
                            status='failed', error=ExecutionError(code='not_found',
                                                                  message='private database error'))
        summary = ExecutionSummary(request='Research and rank', goal='Research', status='partial',
                                   plan=ExecutionPlan(goal='Research', tasks=[
                                       {'task_id': 'research', 'capability': 'research.search', 'description': 'Research'},
                                   ]), completed=[research], failed=[failed], blocked=[blocked], errors=[])
        text = stream_summary(run, summary)
        deltas = list(run.events.filter(event_type='response.delta').order_by('id').values_list('data', flat=True))
        self.assertGreater(len(deltas), 1)
        self.assertEqual(''.join(item['text'] for item in deltas), text)
        self.assertIn('The release adds offline support.', text)
        self.assertIn('Failed: database.get_project (not found).', text)
        self.assertIn('Blocked: matching.rank (approval rejected).', text)
        self.assertIn('Review Agent Activity', text)
        self.assertNotIn('groq-test-secret', text)
        self.assertNotIn('private', text)
