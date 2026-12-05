import json
from io import StringIO
from unittest.mock import patch

import httpx
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from openrouter import OpenRouter
from pydantic import BaseModel

from orchestrator.core.llm_budget import openrouter_budget
from orchestrator.core.llm_factory import LLMProviderError, get_llm, structured_llm


class TaskPlan(BaseModel):
    tasks: list[str]


def double(number: int) -> int:
    """Double an integer."""
    return number * 2


@override_settings(
    GROQ_API_KEY='mock-groq',
    OPENROUTER_API_KEY='mock-router',
    SPECIALIST_LLM_PROVIDER='groq',
    SPECIALIST_LLM_MODEL='specialist-model',
    SUPERVISOR_LLM_PROVIDER='openrouter',
    SUPERVISOR_LLM_MODEL='openrouter/free',
)
class LLMFactoryTests(SimpleTestCase):
    @override_settings(OPENROUTER_MODEL_NAME='deepseek/deepseek-v4.1-flash-1017',
                       OPENROUTER_FALLBACK_MODELS=())
    @patch('orchestrator.management.commands.check_openrouter.fetch')
    def test_health_command_outputs_only_requested_catalog_metadata(self, fetch):
        fetch.return_value = [{
            'id': 'deepseek/deepseek-v4.1-flash-1017', 'context_length': 1048576,
            'pricing': {'prompt': '0.00000002', 'completion': '0.0000002'},
            'supported_parameters': ['tools', 'structured_outputs'],
        }]
        output = StringIO()
        call_command('check_openrouter', '--refresh', stdout=output)
        self.assertEqual(json.loads(output.getvalue())['context_tokens'], 1048576)
        fetch.assert_called_once_with('https://openrouter.ai/api/v1', 'models')

    @override_settings(SUPERVISOR_LLM_MODEL='deepseek/deepseek-v4.1-flash-1017',
                       OPENROUTER_GROQ_FALLBACK=True, SUPERVISOR_FALLBACK_ENABLED=False)
    def test_stream_failure_after_first_chunk_never_replays(self):
        def partial(*args, **kwargs):
            yield 'first chunk'
            raise httpx.ReadTimeout('private payload')

        with (patch('langchain_openrouter.ChatOpenRouter._stream', partial),
              patch('langchain_groq.ChatGroq._stream') as fallback):
            stream = get_llm(role='supervisor')._stream([])
            self.assertEqual(next(stream), 'first chunk')
            with self.assertRaisesMessage(LLMProviderError, 'connection failed'):
                next(stream)
            fallback.assert_not_called()

    @override_settings(SUPERVISOR_LLM_MODEL='deepseek/deepseek-v4.1-flash-1017',
                       OPENROUTER_MODEL_NAME='deepseek/deepseek-v4.1-flash-1017',
                       OPENROUTER_FALLBACK_MODELS=('z-ai/glm-5.3-flash', 'openai/gpt-oss-120b'),
                       OPENROUTER_MAX_PRICE={'prompt': 0.5, 'completion': 1.5},
                       OPENROUTER_GROQ_FALLBACK=True, SUPERVISOR_FALLBACK_ENABLED=False)
    def test_paid_routing_request_and_independent_retirement_fallback(self):
        def unavailable(request):
            payload = json.loads(request.content)
            self.assertEqual(payload['models'], ['deepseek/deepseek-v4.1-flash-1017',
                                                  'z-ai/glm-5.3-flash', 'openai/gpt-oss-120b'])
            self.assertEqual(payload['provider']['max_price'], {'prompt': '0.5', 'completion': '1.5'})
            self.assertTrue(payload['provider']['require_parameters'])
            return httpx.Response(status, json={'error': {'code': status, 'message': 'private fixture'}})

        for status in (404, 402, 401, 400):
            with self.subTest(status=status):
                model = self.mock_model(unavailable)
                reply = ChatResult(generations=[ChatGeneration(message=AIMessage(content='fallback'))])
                with patch('langchain_groq.ChatGroq._generate', return_value=reply) as groq:
                    if status in (404, 402):
                        result = model._generate([])
                        self.assertEqual(result.generations[0].message.response_metadata['agentix_provider'], 'groq')
                        groq.assert_called_once()
                    else:
                        with self.assertRaises(LLMProviderError) as captured:
                            model._generate([])
                        self.assertEqual(captured.exception.status_code, status)
                        groq.assert_not_called()

    @override_settings(OPENROUTER_WORKFLOW_TOKEN_LIMIT=1)
    def test_workflow_budget_rejects_before_transport(self):
        def unexpected(_):
            self.fail('An over-budget request reached the transport.')

        with openrouter_budget(), self.assertRaisesMessage(LLMProviderError, 'workflow budget'):
            self.mock_model(unexpected).invoke('hello')

    @override_settings(SUPERVISOR_LLM_MODEL='deepseek/deepseek-v4.1-flash-1017',
                       OPENROUTER_GROQ_FALLBACK=True, SUPERVISOR_FALLBACK_ENABLED=False)
    async def test_async_timeout_falls_back_once(self):
        reply = ChatResult(generations=[ChatGeneration(message=AIMessage(content='READY'))])
        router = get_llm(role='supervisor')
        with (patch('langchain_openrouter.ChatOpenRouter._agenerate', side_effect=httpx.ReadTimeout('private')),
              patch('langchain_groq.ChatGroq._agenerate', return_value=reply) as groq):
            result = await router._agenerate([])
        self.assertTrue(result.generations[0].message.response_metadata['agentix_fallback'])
        groq.assert_awaited_once()
    @patch('orchestrator.core.llm_factory.ChatGroq')
    def test_specialist_default_and_supervisor_are_independent(self, groq):
        self.assertIs(get_llm(), groq.return_value)
        self.assertEqual(groq.call_args.kwargs['model'], 'specialist-model')
        self.assertEqual(get_llm(role='supervisor').model, 'openrouter/free')

    def test_paid_models_and_unknown_providers_are_rejected(self):
        with self.assertRaises(ImproperlyConfigured):
            get_llm('openrouter/auto', provider='openrouter')
        with self.assertRaises(ImproperlyConfigured):
            get_llm(provider='unknown')

    @override_settings(OPENROUTER_API_KEY='')
    def test_missing_key(self):
        with self.assertRaisesMessage(ImproperlyConfigured, 'Set OPENROUTER_API_KEY'):
            get_llm(role='supervisor')

    def mock_model(self, handler):
        client = httpx.Client(transport=httpx.MockTransport(handler))
        self.addCleanup(client.close)
        model = get_llm(role='supervisor')
        return model.model_copy(update={'client': OpenRouter(
            api_key='mock-router', server_url='https://openrouter.ai/api/v1', client=client,
        )})

    @override_settings(SUPERVISOR_OPENROUTER_MAX_TOKENS=4096)
    def test_chat_task_plan_and_tool_call(self):
        requests = []

        def handler(request):
            self.assertEqual(str(request.url), 'https://openrouter.ai/api/v1/chat/completions')
            payload = json.loads(request.content)
            requests.append(payload)
            self.assertEqual(payload['model'], 'openrouter/free')
            self.assertEqual(payload['max_tokens'], 4096)
            self.assertEqual(payload['provider'], {
                'require_parameters': True, 'allow_fallbacks': False,
            })
            message = {'role': 'assistant', 'content': 'READY'}
            if payload.get('tools'):
                name = payload['tools'][0]['function']['name']
                arguments = {'tasks': ['Verify inputs']} if name == 'TaskPlan' else {'number': 3}
                message = {'role': 'assistant', 'content': None, 'tool_calls': [{
                    'id': 'call_1', 'type': 'function',
                    'function': {'name': name, 'arguments': json.dumps(arguments)},
                }]}
            return httpx.Response(200, json={
                'id': 'gen-test', 'model': 'mock-free-model', 'created': 1,
                'object': 'chat.completion', 'system_fingerprint': None,
                'choices': [{'index': 0, 'message': message,
                             'finish_reason': 'tool_calls' if payload.get('tools') else 'stop'}],
                'usage': {'prompt_tokens': 5, 'completion_tokens': 3, 'total_tokens': 8},
            })

        model = self.mock_model(handler)
        self.assertEqual(model.invoke('Reply READY').content, 'READY')
        result = structured_llm(model, TaskPlan, include_raw=True).invoke('Plan verification')
        self.assertEqual(result['parsed'], TaskPlan(tasks=['Verify inputs']))
        self.assertEqual(result['raw'].usage_metadata['total_tokens'], 8)
        self.assertNotIn('response_format', requests[1])
        response = model.bind_tools([double], tool_choice='double').invoke('Double 3')
        call = response.tool_calls[0]
        self.assertEqual((call['name'], double(**call['args'])), ('double', 6))
        self.assertEqual(len(requests), 3)

    def test_openrouter_research_summary_uses_validated_tool_output(self):
        from orchestrator.agents.research.agent import execute_research
        from orchestrator.core.llm_usage import capture_usage, summarize_usage

        url = 'https://example.org/guide'
        requests = []

        def handler(request):
            payload = json.loads(request.content)
            requests.append(payload)
            self.assertEqual(payload['tool_choice']['function']['name'], 'Summary')
            self.assertNotIn('response_format', payload)
            arguments = json.dumps({'answer': 'Overview', 'findings': [
                {'heading': 'A verified finding', 'claim': 'Observed behavior.', 'urls': [url]},
            ]})
            return httpx.Response(200, json={
                'id': 'gen-research', 'model': 'mock-free-model', 'created': 1,
                'object': 'chat.completion', 'system_fingerprint': None,
                'choices': [{'index': 0, 'finish_reason': 'tool_calls', 'message': {
                    'role': 'assistant', 'content': None, 'tool_calls': [{
                        'id': 'report_1', 'type': 'function',
                        'function': {'name': 'Summary', 'arguments': arguments},
                    }],
                }}],
                'usage': {'prompt_tokens': 5, 'completion_tokens': 3, 'total_tokens': 8,
                          'prompt_tokens_details': {'cached_tokens': 2, 'cache_write_tokens': 1}},
            })

        with (patch('orchestrator.agents.research.agent.get_llm', return_value=self.mock_model(handler)),
              capture_usage() as usage):
            result = execute_research('Summarize the findings.', prior_sources=[
                {'url': url, 'title': 'Guide', 'excerpt': 'Observed behavior.', 'provider': 'webpage'},
            ])
        self.assertEqual(result.status, 'ok')
        self.assertEqual(result.summary.findings[0].urls, [url])
        self.assertEqual((len(requests), result.model_responses, result.tokens), (1, 1, 8))
        self.assertEqual(summarize_usage(usage, {})['cache_read_tokens'], 2)
        self.assertEqual(summarize_usage(usage, {})['cache_write_tokens'], 1)

    @override_settings(
        SUPERVISOR_LLM_MODEL='deepseek/deepseek-v4.1-flash-1017',
        OPENROUTER_MODEL_NAME='deepseek/deepseek-v4.1-flash-1017',
        SUPERVISOR_OPENROUTER_REASONING_EFFORT='low',
        SUPERVISOR_OPENROUTER_MAX_TOKENS=8192,
        SUPERVISOR_OPENROUTER_DECISION_FALLBACK_MODEL='openai/gpt-oss-120b',
        SUPERVISOR_FALLBACK_ENABLED=False,
    )
    def test_openrouter_planner_wire_settings_and_single_structured_fallback(self):
        from orchestrator.core.agent_registry import specialist_registry
        from orchestrator.core.execution_context import ExecutionContext
        from orchestrator.graph.builder import build_planning_graph

        unauthorized = {'outcome': 'plan', 'response': 'Ready', 'plan': {'goal': 'Fixture', 'tasks': [{
            'task_id': 'delete', 'capability': 'database.delete_project',
            'description': 'Delete project', 'inputs': {'project_id': 1},
        }]}}
        for first_finish, first_args, second_args, expected in (
            ('length', None, {'outcome': 'direct_response', 'response': 'Ready'}, 'direct_response'),
            ('tool_calls', {'outcome': 'plan'}, {'outcome': 'direct_response', 'response': 'Ready'}, 'direct_response'),
            ('length', None, {'outcome': 'plan'}, 'planning_error'),
            ('length', None, unauthorized, 'planning_error'),
        ):
            with self.subTest(first_finish=first_finish, expected=expected):
                requests = []

                def handler(request):
                    payload = json.loads(request.content)
                    requests.append(payload)
                    self.assertEqual(payload['reasoning'], {'effort': 'low'})
                    self.assertEqual(payload['max_tokens'], 8192)
                    self.assertEqual(payload['tool_choice']['function']['name'], 'PlannerDecision')
                    first = len(requests) == 1
                    arguments = first_args if first else second_args
                    message = {'role': 'assistant', 'content': '' if arguments is None else None}
                    if arguments is not None:
                        message['tool_calls'] = [{'id': 'decision', 'type': 'function', 'function': {
                            'name': 'PlannerDecision', 'arguments': json.dumps(arguments),
                        }}]
                    return httpx.Response(200, json={
                        'id': 'fixture', 'model': payload['model'], 'created': 1,
                        'object': 'chat.completion', 'system_fingerprint': None,
                        'choices': [{'index': 0, 'message': message,
                                     'finish_reason': first_finish if first else 'tool_calls'}],
                        'usage': {'prompt_tokens': 5, 'completion_tokens': 3, 'total_tokens': 8},
                    })

                client = httpx.Client(transport=httpx.MockTransport(handler))
                self.addCleanup(client.close)
                sdk = OpenRouter(api_key='mock-router', server_url='https://openrouter.ai/api/v1', client=client)
                with patch('orchestrator.graph.planner.get_llm', side_effect=lambda *args, **kwargs:
                           get_llm(*args, **kwargs).model_copy(update={'client': sdk})):
                    state = build_planning_graph(specialist_registry()).invoke(
                        {'request': 'Explain an unfamiliar operation.'}, context=ExecutionContext(1, 1, frozenset()),
                    )
                self.assertEqual(state['decision'].outcome, expected)
                self.assertEqual([payload['model'] for payload in requests],
                                 ['deepseek/deepseek-v4.1-flash-1017', 'openai/gpt-oss-120b'])
                self.assertNotIn('models', requests[1])

    def test_rate_limit_and_unavailable_model_are_safe_and_not_retried(self):
        for status in (429, 404, 503):
            with self.subTest(status=status):
                count = []

                def handler(request):
                    count.append(request)
                    return httpx.Response(status, json={'error': {'message': 'sensitive body'}})

                with self.assertRaises(LLMProviderError) as captured:
                    self.mock_model(handler).invoke('Test')
                self.assertEqual(captured.exception.status_code, status)
                self.assertNotIn('sensitive body', str(captured.exception))
                self.assertEqual(len(count), 1)


    @override_settings(SUPERVISOR_LLM_PROVIDER='groq', SUPERVISOR_LLM_MODEL='openai/gpt-oss-120b',
                       SUPERVISOR_FALLBACK_ENABLED=False)
    def test_groq_supervisor_transport_and_strict_parsing(self):
        from groq import Groq
        from orchestrator.core.agent_registry import specialist_registry
        from orchestrator.core.execution_context import ExecutionContext
        from orchestrator.graph.builder import build_planning_graph

        cases = [
            ('{"private payload":', 'malformed_tool_arguments'),
            ('{"outcome":"plan","response":"Draft"}', 'pydantic_validation'),
            ('{"outcome":"direct_response","response":"Ready"}', None),
        ]
        context = ExecutionContext(1, 1, frozenset())
        graph = build_planning_graph(specialist_registry())
        for arguments, category in cases:
            with self.subTest(category=category):
                calls = []

                def handler(request):
                    payload = json.loads(request.content)
                    calls.append(payload)
                    self.assertNotIn('response_format', payload)
                    self.assertFalse(payload['parallel_tool_calls'])
                    self.assertEqual(payload['tool_choice']['function']['name'], 'PlannerDecision')
                    self.assertEqual(payload['tools'][0]['function']['parameters']['type'], 'object')
                    return httpx.Response(200, json={
                        'id': 'fixture', 'model': 'openai/gpt-oss-120b', 'created': 1,
                        'object': 'chat.completion',
                        'choices': [{'index': 0, 'finish_reason': 'tool_calls', 'message': {
                            'role': 'assistant', 'content': None, 'tool_calls': [{
                                'id': 'fixture-call', 'type': 'function',
                                'function': {'name': 'PlannerDecision', 'arguments': arguments},
                            }],
                        }}],
                        'usage': {'prompt_tokens': 10, 'completion_tokens': 5, 'total_tokens': 15},
                    })

                with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                    transport = Groq(api_key='fake', http_client=client, max_retries=0)
                    model = get_llm(role='supervisor').model_copy(update={
                        'client': transport.chat.completions,
                    })
                    with patch('orchestrator.graph.planner.get_llm', return_value=model):
                        result = graph.invoke({'request': 'Explain this workspace.'}, context=context)
                self.assertEqual(len(calls), 1)
                if category:
                    self.assertEqual(result['errors'][0].code, 'invalid_model_output')
                    detail = result['metadata']['planner_diagnostic']
                    self.assertEqual(detail['stage'], 'structured_parse')
                    self.assertEqual(detail['category'], category)
                    self.assertEqual(detail['structured_output_method'], 'function_calling')
                    self.assertEqual(detail['finish_reason'], 'tool_calls')
                    self.assertEqual(detail['total_tokens'], 15)
                    self.assertNotIn('private payload', str(detail))
                else:
                    self.assertEqual(result['decision'].outcome, 'direct_response')
                    self.assertFalse(result['errors'])
