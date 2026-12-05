from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from langchain_core.messages import AIMessageChunk

from companies.models import Company, CompanyUser

from .conversation_titles import title_from_request
from .general_conversation import GENERAL_EVENT, conversational_route, stream_answer
from .models import WorkspaceConversation, WorkspaceRun
from .workspace_runs import claim_next_run, enqueue_run, execute_claimed_run


class ConversationRoutingTests(SimpleTestCase):
    def test_general_requests_use_model_and_workspace_requests_keep_their_route(self):
        for text in ('Hellow whatsup', 'Hellow kia hall ha', 'Hor sanao kia hall ha',
                     'Write the Python hello world code', '2+2', 'سلام، آپ کیسے ہیں؟',
                     'Could you explain gravity?', 'Brainstorm a few names'):
            with self.subTest(text=text):
                self.assertTrue(conversational_route(text))
        for text in ('Give me the projects', 'Hello, find the team members', 'Research the latest Flutter',
                     'Show our employees', 'Create a project and assign staff', 'Project 4', 'Cancel it'):
            with self.subTest(text=text):
                self.assertFalse(conversational_route(text, prior_general=True))
        self.assertTrue(conversational_route('Make it shorter', prior_general=True))
        self.assertTrue(conversational_route('Save that', prior_general=True))
        self.assertFalse(conversational_route('Save that', prior_general=False))
        self.assertFalse(conversational_route('Okay', pending=True))

    def test_titles_leave_social_turns_unnamed_and_capture_the_request(self):
        for text in ('Hellow whatsup', 'Hellow kia hall ha', 'Hor sanao kia hall ha'):
            self.assertIsNone(title_from_request(text))
        self.assertEqual(title_from_request('Hello! Write the Python hello world code'), 'Python Hello World')
        self.assertEqual(title_from_request('Give me the projects'), 'Projects')

    @patch('orchestrator.general_conversation.get_llm')
    def test_only_visible_text_leaves_the_model_stream(self, factory):
        model = factory.return_value.model_copy.return_value
        model.stream.return_value = iter([AIMessageChunk(content=[
            {'type': 'reasoning', 'reasoning': 'private'}, {'type': 'text', 'text': 'Visible'},
        ])])
        self.assertEqual(list(stream_answer('Hello', [('user', 'Earlier')])), ['Visible'])
        messages = model.stream.call_args.args[0]
        self.assertEqual([message.type for message in messages], ['system', 'human', 'human'])
        self.assertIn('equations in plain text or inline code', messages[0].content)
        self.assertEqual(messages[-1].content, 'Hello')


class GeneralWorkerTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='general-worker')
        self.company = Company.objects.create(name='General fixture', created_by_user=self.user)
        CompanyUser.objects.create(user=self.user, company=self.company)
        self.chat = WorkspaceConversation.objects.create(company=self.company, user=self.user, title='New chat')

    def run_turn(self, prompt):
        run, _ = enqueue_run(self.chat.pk, uuid4(), prompt)
        execute_claimed_run(claim_next_run())
        run.refresh_from_db()
        return run

    @patch('orchestrator.workspace_runs.execute_graph')
    @patch('orchestrator.workspace_runs.stream_answer')
    def test_worker_streams_and_persists_markdown_and_context(self, stream, workspace):
        markdown = '```python\nprint("Hello!")\n```'
        stream.side_effect = [iter([markdown[:13], markdown[13:]]), iter(['A shorter answer.'])]
        first = self.run_turn('Write Python hello world code')
        second = self.run_turn('Make it shorter')
        for run in (first, second):
            self.assertEqual(run.status, WorkspaceRun.Status.COMPLETED)
            self.assertTrue(run.events.filter(event_type=GENERAL_EVENT).exists())
            self.assertFalse(run.events.filter(event_type='agent_started').exists())
        self.assertEqual(first.events.get(event_type='run.completed').data['text'], markdown)
        self.assertEqual(first.events.get(event_type='response.delta').data['text'], markdown)
        self.assertEqual(stream.call_args.args[1][-1], ('assistant', markdown))
        workspace.assert_not_called()

    @patch('orchestrator.workspace_runs.stream_answer')
    def test_revoked_membership_is_denied_before_model_invocation(self, stream):
        CompanyUser.objects.filter(user=self.user, company=self.company).delete()
        run = self.run_turn('Hello')
        self.assertEqual(run.status, WorkspaceRun.Status.FAILED)
        stream.assert_not_called()

    @patch('orchestrator.workspace_runs.public_secrets', return_value=('fixture-secret-token',))
    @patch('orchestrator.workspace_runs.stream_answer')
    def test_stream_does_not_publish_split_secret_or_reasoning(self, stream, _):
        prefix = 'Visible answer ' * 12
        stream.return_value = iter([prefix + 'fixture-se', 'cret-token<th', 'ink>private', '</think>Done.'])
        run = self.run_turn('Hello')
        deltas = ''.join(run.events.filter(event_type='response.delta').order_by('id').values_list('data__text', flat=True))
        self.assertEqual(deltas, prefix + '[redacted]Done.')
        self.assertEqual(run.events.get(event_type='run.completed').data['text'], deltas)
