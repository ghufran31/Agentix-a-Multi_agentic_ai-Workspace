import json
from unittest.mock import patch
from uuid import uuid4

import httpx
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from langchain_core.messages import AIMessage, AIMessageChunk
from openrouter import OpenRouter

from companies.models import Company, CompanyUser

from .core.llm_factory import get_llm
from .conversation_titles import title_from_request
from .general_conversation import GENERAL_EVENT, InvalidHandoff, WorkspaceHandoff, conversational_route, stream_answer
from .models import WorkspaceConversation, WorkspaceRun
from .workspace_runs import append_event, claim_next_run, enqueue_run, execute_claimed_run


class ConversationRoutingTests(SimpleTestCase):
    def test_unclear_requests_take_semantic_path_regardless_of_script(self):
        for text in ('Hellow whatsup', 'Hellow kia hall ha', 'Hor sanao kia hall ha',
                     'Write the Python hello world code', 'سلام، آپ کیسے ہیں؟',
                     'Could you explain gravity?', 'Brainstorm a few names'):
            with self.subTest(text=text):
                self.assertEqual(conversational_route(text), 'semantic')
        self.assertEqual(conversational_route('2+2'), 'general')
        self.assertEqual(conversational_route('Hello'), 'general')
        for text in ('Give me the projects', 'Hello, find the team members', 'Research the latest Flutter',
                     'Show our employees', 'Create a project and assign staff', 'Cancel it'):
            with self.subTest(text=text):
                self.assertEqual(conversational_route(text, prior_general=True), 'workspace')
        self.assertEqual(conversational_route('Project 4', pending=True), 'workspace')
        self.assertEqual(conversational_route('Make it shorter', prior_general=True), 'semantic')
        self.assertEqual(conversational_route('Save that', prior_general=True), 'general')
        self.assertEqual(conversational_route('Save that', prior_general=False), 'semantic')
        self.assertEqual(conversational_route('Okay', pending=True), 'workspace')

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

    @patch('orchestrator.general_conversation.get_llm')
    def test_semantic_handoff_never_yields_speculative_content_or_accepts_arguments(self, factory):
        model = factory.return_value.model_copy.return_value.bind_tools.return_value
        for args, expected in [('{}', WorkspaceHandoff), ('{"company_id":99}', InvalidHandoff)]:
            with self.subTest(args=args):
                model.stream.return_value = iter([
                    AIMessageChunk(content='Unverified answer'),
                    AIMessageChunk(content='', tool_call_chunks=[
                        {'name': 'UseAuthorizedWorkspace', 'args': args, 'id': 'handoff', 'index': 0},
                    ]),
                ])
                with self.assertRaises(expected):
                    next(stream_answer('Saday daftar di ginti daso', [], semantic=True))

    @patch('orchestrator.general_conversation.get_llm')
    def test_semantic_handoff_accepts_complete_message_envelopes(self, factory):
        model = factory.return_value.model_copy.return_value.bind_tools.return_value
        model.stream.return_value = iter([AIMessage(content='Seedha jawab')])
        self.assertEqual(list(stream_answer('Aasaan misaal dasso', [], semantic=True)), ['Seedha jawab'])
        model.stream.return_value = iter([AIMessage(content='Speculative', tool_calls=[
            {'name': 'UseAuthorizedWorkspace', 'args': {}, 'id': 'handoff'},
        ])])
        with self.assertRaises(WorkspaceHandoff):
            next(stream_answer('Saday daftar di ginti daso', [], semantic=True))

    @override_settings(SUPERVISOR_LLM_PROVIDER='openrouter', SUPERVISOR_LLM_MODEL='openai/gpt-oss-120b',
                       OPENROUTER_API_KEY='mock-openrouter')
    def test_semantic_route_streams_through_the_openrouter_transport(self):
        def handler(request):
            wire = json.loads(request.content)
            self.assertTrue(wire['stream'])
            self.assertEqual(wire['reasoning'], {'effort': 'low'})
            self.assertEqual([tool['function']['name'] for tool in wire['tools']], ['UseAuthorizedWorkspace'])
            event = {
                'id': 'test', 'model': wire['model'], 'created': 1, 'object': 'chat.completion.chunk',
                'choices': [{'index': 0, 'delta': delta, 'finish_reason': finish_reason}],
            }
            return httpx.Response(200, headers={'Content-Type': 'text/event-stream'},
                                  text=f'data: {json.dumps(event)}\n\ndata: [DONE]\n\n')

        for delta, finish_reason in (
            ({'role': 'assistant', 'content': 'Misaal de naal jawab.'}, 'stop'),
            ({'role': 'assistant', 'tool_calls': [{
              'index': 0, 'id': 'handoff', 'type': 'function',
              'function': {'name': 'UseAuthorizedWorkspace', 'arguments': '{}'},
            }]}, 'tool_calls'),
        ):
            with self.subTest(finish_reason=finish_reason), httpx.Client(transport=httpx.MockTransport(handler)) as client:
                sdk = OpenRouter(api_key='mock-openrouter', server_url='https://openrouter.ai/api/v1', client=client)
                model = get_llm(role='supervisor').model_copy(update={'client': sdk})
                with patch('orchestrator.general_conversation.get_llm', return_value=model):
                    answer = stream_answer('Saday daftar di ginti daso', [], semantic=True)
                    if finish_reason == 'tool_calls':
                        with self.assertRaises(WorkspaceHandoff):
                            list(answer)
                    else:
                        self.assertEqual(''.join(answer), 'Misaal de naal jawab.')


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

    @patch('orchestrator.workspace_runs.execute_graph')
    @patch('orchestrator.workspace_runs.stream_answer')
    def test_semantic_handoff_keeps_original_request_and_workspace_execution(self, stream, graph):
        stream.side_effect = WorkspaceHandoff
        graph.return_value = {'decision': type('Decision', (), {'outcome': 'direct_response'})(),
                              'final_response': 'Workspace fixture'}
        prompt = 'Saday daftar vich kinne departments ne?'
        run = self.run_turn(prompt)
        self.assertEqual(run.status, WorkspaceRun.Status.COMPLETED)
        self.assertEqual(graph.call_args.args[0].prompt, prompt)
        self.assertTrue(run.events.filter(event_type='conversation.workspace_handoff').exists())
        self.assertFalse(run.events.filter(event_type=GENERAL_EVENT).exists())

    @patch('orchestrator.workspace_runs.public_secrets', return_value=('fixture-secret-token',))
    @patch('orchestrator.workspace_runs.stream_answer')
    def test_stream_does_not_publish_split_secret_or_reasoning(self, stream, _):
        prefix = 'Visible answer ' * 12
        stream.return_value = iter([prefix + 'fixture-se', 'cret-token<th', 'ink>private', '</think>Done.'])
        run = self.run_turn('Hello')
        deltas = ''.join(run.events.filter(event_type='response.delta').order_by('id').values_list('data__text', flat=True))
        self.assertEqual(deltas, prefix + '[redacted]Done.')
        self.assertEqual(run.events.get(event_type='run.completed').data['text'], deltas)

    def save_result(self, conversation, capability, facts, *, status='completed'):
        run = conversation.runs.create(request_id=uuid4(), prompt='Inspect the Aurora shortlist', status=status)
        append_event(run, 'agent_result', capability=capability, status='done', presentation=facts)

    @patch('orchestrator.workspace_runs.execute_graph')
    @patch('orchestrator.workspace_runs.stream_answer')
    def test_worker_compares_reopened_results_without_dispatch(self, stream, graph):
        self.save_result(self.chat, 'matching.rank', {'description': 'Failed result'}, status='failed')
        self.save_result(self.chat, 'matching.rank', {'candidates': [
            {'employee_name': 'Mina', 'rank': 1, 'model_score': 0.83,
             'current_workload': 30, 'email': 'private@example.test'},
            {'employee_name': 'Jules', 'rank': 2, 'model_score': 0.74, 'current_workload': 10},
        ]})
        self.save_result(self.chat, 'gmail.get_message', {'description': 'Private mailbox'})
        another_chat = WorkspaceConversation.objects.create(company=self.company, user=self.user)
        self.save_result(another_chat, 'matching.rank', {'description': 'Other conversation'})
        self.chat = WorkspaceConversation.objects.get(pk=self.chat.pk)
        stream.return_value = iter(['Mina scored higher. Jules has a lower recorded workload.'])
        run = self.run_turn('Compare those ranked employees by workload.')
        [evidence] = stream.call_args.kwargs['evidence']
        self.assertEqual(evidence['capability'], 'matching.rank')
        self.assertEqual(evidence['facts']['candidates'][1]['current_workload'], 10)
        self.assertNotIn('email', evidence['facts']['candidates'][0])
        graph.assert_not_called()
        self.assertTrue(run.events.filter(event_type='response.delta').exists())
        self.assertTrue(run.events.get(event_type=GENERAL_EVENT).data['historical_evidence'])

    @patch('orchestrator.workspace_runs.execute_graph')
    @patch('orchestrator.workspace_runs.stream_answer')
    def test_fresh_action_still_hands_off_after_grounded_response(self, stream, graph):
        self.save_result(self.chat, 'database.list_projects', {'projects': [{'name': 'Aurora'}]})
        stream.return_value = iter(['Aurora was in those results.'])
        self.run_turn('Explain those results.')
        stream.side_effect = WorkspaceHandoff
        graph.return_value = {'decision': type('Decision', (), {'outcome': 'clarification'})(),
                              'final_response': 'Which operation should be saved?'}
        self.run_turn('Save that')
        graph.assert_called_once()
        self.assertEqual(graph.call_args.args[0].prompt, 'Save that')

    @patch('orchestrator.workspace_runs.stream_answer')
    def test_older_relevant_general_turn_survives_intervening_workspace_run(self, stream):
        stream.return_value = iter(['A semaphore limits concurrency.'])
        self.run_turn('Describe a semaphore.')
        self.save_result(self.chat, 'database.list_projects', {'projects': [{'name': 'Aurora'}]})
        stream.return_value = iter(['The semaphore example applies to a download pool.'])
        self.run_turn('Could you give me a semaphore example?')
        self.assertIn(('assistant', 'A semaphore limits concurrency.'), stream.call_args.args[1])

    @patch('orchestrator.workspace_runs.execute_graph')
    @patch('orchestrator.workspace_runs.stream_answer')
    def test_reopened_chat_summary_finds_plural_and_explicit_historical_references(self, stream, graph):
        self.save_result(self.chat, 'database.list_departments', {'departments': [
            {'name': 'Tidal Lab', 'description': 'Tests underwater acoustic sensors'},
            {'name': 'Wind Lab', 'description': 'Evaluates turbine vibration'},
        ]})
        self.chat = WorkspaceConversation.objects.get(pk=self.chat.pk)
        for prompt in (
            'Using the previous results after reopening this chat, summarize both labs in a two-row Markdown table.',
            'Could you outline how the labs differ in a short note for me?',
            'Using the previous results, write one sentence for each entry in the table.',
        ):
            with self.subTest(prompt=prompt):
                stream.return_value = iter(['| Tidal Lab | Wind Lab |'])
                run = self.run_turn(prompt)
                [evidence] = stream.call_args.kwargs['evidence']
                self.assertEqual([row['name'] for row in evidence['facts']['departments']],
                                 ['Tidal Lab', 'Wind Lab'])
                self.assertEqual(run.events.get(event_type='run.completed').data['text'],
                                 '| Tidal Lab | Wind Lab |')
        graph.assert_not_called()
