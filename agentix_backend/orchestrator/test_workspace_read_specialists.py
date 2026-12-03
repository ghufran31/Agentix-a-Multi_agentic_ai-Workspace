from contextlib import nullcontext
from unittest.mock import Mock, patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings
from langchain_core.messages import AIMessage

from companies.models import Company, CompanyUser
from integrations.google_oauth import GMAIL_READ
from workforce.models import Department
from .graph.checkpoints import memory_checkpoints
from .graph.conversations import SupervisorConversations
from .models import WorkspaceConversation
from .workspace_runs import claim_next_run, enqueue_run, execute_claimed_run


@override_settings(CHANNEL_LAYERS={'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}})
class WorkspaceReadSpecialistTests(TransactionTestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username='read-specialist-owner')
        self.company = Company.objects.create(name='Read specialists', created_by_user=self.owner)
        CompanyUser.objects.create(company=self.company, user=self.owner, role=CompanyUser.Role.MEMBER)
        self.chat = WorkspaceConversation.objects.create(user=self.owner, company=self.company, title='Read specialists')

    def run_task(self, capability, inputs, *, gmail_configured=False):
        planner = Mock()
        planner.invoke.return_value = {
            'parsed': {'outcome': 'plan', 'response': 'Read task', 'plan': {
                'goal': 'Read specialist data', 'tasks': [
                    {'task_id': 'read', 'capability': capability, 'description': 'Read only', 'inputs': inputs},
                ],
            }},
            'raw': AIMessage(content=''),
        }
        run, _ = enqueue_run(self.chat.pk, uuid4(), 'Find the requested information.')
        with (
            patch('orchestrator.workspace_runs.open_postgres_checkpoints', return_value=nullcontext(memory_checkpoints())),
            patch('orchestrator.workspace_runs.google_configured', return_value=gmail_configured),
            patch('orchestrator.workspace_runs.SupervisorConversations',
                  side_effect=lambda *args, **kwargs: SupervisorConversations(*args, planner=planner, **kwargs)),
        ):
            execute_claimed_run(claim_next_run())
        run.refresh_from_db()
        return run.events.order_by('id')

    def test_department_list_reads_real_company_rows_without_planning_call(self):
        Department.objects.create(company=self.company, name='Synthetic department')
        foreign_owner = get_user_model().objects.create_user(username='foreign-department-owner')
        foreign_company = Company.objects.create(name='Other company', created_by_user=foreign_owner)
        Department.objects.create(company=foreign_company, name='Outside scope')
        run, _ = enqueue_run(self.chat.pk, uuid4(), 'List departments.')
        with (
            patch('orchestrator.workspace_runs.open_postgres_checkpoints',
                  return_value=nullcontext(memory_checkpoints())),
            patch('orchestrator.graph.planner.get_llm') as provider,
        ):
            execute_claimed_run(claim_next_run())
        provider.assert_not_called()
        delivered = run.events.get(event_type='agent_result').data
        self.assertEqual(delivered['capability'], 'database.list_departments')
        self.assertEqual(delivered['result']['total'], 1)
        self.assertEqual([row['name'] for row in delivered['result']['departments']], ['Synthetic department'])
        persisted = self.chat.messages.get(role='assistant').content
        self.assertEqual(persisted, 'Retrieved 1 of 1 departments.')
        self.assertEqual(''.join(run.events.filter(event_type='response.delta').order_by('id')
                                 .values_list('data__text', flat=True)), persisted)

    def test_count_uses_company_total_even_when_only_one_row_is_retrieved(self):
        Department.objects.bulk_create([Department(company=self.company, name=f'Department {i}') for i in range(3)])
        run, _ = enqueue_run(self.chat.pk, uuid4(), 'How many departments are in my company?')
        with (
            patch('orchestrator.workspace_runs.open_postgres_checkpoints',
                  return_value=nullcontext(memory_checkpoints())),
            patch('orchestrator.graph.planner.get_llm') as provider,
        ):
            execute_claimed_run(claim_next_run())
        provider.assert_not_called()
        delivered = run.events.get(event_type='agent_result').data
        self.assertEqual(delivered['result']['total'], 3)
        self.assertEqual(len(delivered['result']['departments']), 1)
        self.assertTrue(delivered['presentation']['count_only'])
        self.assertEqual(self.chat.messages.get(role='assistant').content, 'Total departments: 3.')

    @patch('orchestrator.core.gmail_agent.access_token', return_value='synthetic-token')
    @patch('orchestrator.core.gmail_agent._request', return_value={
        'messages': [{'id': 'synthetic-id'}], 'nextPageToken': 'synthetic-private-token',
    })
    def test_configured_gmail_search_is_read_only_and_streams_counts(self, provider, token):
        events = self.run_task('gmail.search', {'query': 'subject:synthetic'}, gmail_configured=True)
        provider.assert_called_once_with('GET', '/messages', 'synthetic-token',
                                        params={'q': 'subject:synthetic', 'maxResults': 5})
        token.assert_called_once_with(self.owner.pk, self.company.pk, GMAIL_READ)
        result = events.get(event_type='agent_result')
        self.assertEqual(result.data['result'], {'message_count': 1, 'has_more': True})
        self.assertEqual(events.get(event_type='tool_activity').data['capability'], 'gmail.search')
        summary = self.chat.messages.get(role='assistant').content
        self.assertIn('1 matching messages', summary)
        self.assertNotIn('synthetic-private-token', str(list(events.values_list('data', flat=True))))
        self.assertEqual(''.join(events.filter(event_type='response.delta').values_list('data__text', flat=True)), summary)

    @patch('orchestrator.core.gmail_agent._request')
    def test_unconfigured_gmail_cannot_dispatch(self, provider):
        events = self.run_task('gmail.search', {'query': 'subject:synthetic'})
        self.assertFalse(events.filter(event_type='agent_started').exists())
        provider.assert_not_called()

    @patch('orchestrator.core.gmail_agent._request')
    def test_configured_workspace_cannot_dispatch_gmail_send(self, provider):
        events = self.run_task('gmail.send', {
            'to': ['synthetic@example.com'], 'subject': 'Synthetic', 'body': 'Synthetic',
        }, gmail_configured=True)
        self.assertFalse(events.filter(event_type='agent_started').exists())
        provider.assert_not_called()

    @patch('orchestrator.core.rag_agent.get_llm')
    @patch('orchestrator.core.rag_agent.structured_llm')
    @patch('orchestrator.core.rag_agent.retrieve', return_value=[
        (8, 2, 'Synthetic handbook', 1, 0, 'The internal demo code is ORANGE.'),
    ])
    def test_rag_dispatch_streams_validated_findings(self, retrieve, structured, factory):
        structured.return_value.invoke.return_value = {
            'answer': 'The demo code is ORANGE.',
            'citations': [{'chunk_id': 8, 'quote': 'code is ORANGE'}],
        }
        events = self.run_task('rag.answer', {'question': 'What is the demo code?'})
        retrieve.assert_called_once_with(self.company.pk, 'What is the demo code?', 4)
        self.assertEqual(events.get(event_type='agent_result').data['result'], {'citation_count': 1})
        self.assertEqual(events.get(event_type='tool_activity').data['capability'], 'rag.answer')
        summary = self.chat.messages.get(role='assistant').content
        self.assertIn('The demo code is ORANGE.', summary)
        self.assertEqual(''.join(events.filter(event_type='response.delta').values_list('data__text', flat=True)), summary)
