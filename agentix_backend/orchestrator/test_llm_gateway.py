import json

import httpx2
from django.core.exceptions import ImproperlyConfigured
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from openai import OpenAI
from pydantic import BaseModel

from orchestrator.core.llm_factory import LLMProviderError, get_llm, llm_task, structured_llm
from orchestrator.core.llm_usage import capture_usage, summarize_usage, workflow_metrics
from orchestrator.core.supervisor_routing import invoke_with_fallback, provider_failure


class Result(BaseModel):
    answer: str


@override_settings(
    SPECIALIST_LLM_PROVIDER='cerebras', SPECIALIST_LLM_MODEL='',
    CEREBRAS_MODEL_NAME='mock-model', CEREBRAS_API_KEY='mock-key', CEREBRAS_MAX_RETRIES=0,
    LLM_USAGE_LOG_ENABLED=True,
)
class CerebrasGatewayTests(SimpleTestCase):
    @override_settings(CEREBRAS_API_KEY='')
    def test_missing_key_disables_provider(self):
        with self.assertRaisesMessage(ImproperlyConfigured, 'CEREBRAS_API_KEY'):
            get_llm()

    def mock_model(self, respond):
        model = get_llm()
        transport = httpx2.MockTransport(respond)
        client = OpenAI(api_key='mock-key', base_url='https://api.cerebras.ai/v1',
                        http_client=httpx2.Client(transport=transport), max_retries=0)
        self.addCleanup(client.close)
        return model.model_copy(update={'client': client.chat.completions, 'root_client': client})

    def test_tool_structured_output_and_safe_usage_logging(self):
        def respond(request):
            self.assertEqual(str(request.url), 'https://api.cerebras.ai/v1/chat/completions')
            payload = json.loads(request.content)
            self.assertEqual(payload['model'], 'mock-model')
            self.assertEqual(payload['tools'][0]['function']['name'], 'Result')
            self.assertNotIn('response_format', payload)
            return httpx2.Response(200, json={
                'id': 'mock', 'model': 'mock-model', 'created': 1, 'object': 'chat.completion',
                'choices': [{'index': 0, 'finish_reason': 'tool_calls', 'message': {
                    'role': 'assistant', 'content': None, 'tool_calls': [{
                        'id': 'call1', 'type': 'function',
                        'function': {'name': 'Result', 'arguments': '{"answer":"private-result"}'},
                    }],
                }}],
                'usage': {'prompt_tokens': 4, 'completion_tokens': 2, 'total_tokens': 6},
            })

        with self.assertLogs('agentix.llm.usage', level='INFO') as metrics:
            result = structured_llm(self.mock_model(respond), Result).invoke('private-prompt')
        self.assertEqual(result.answer, 'private-result')
        self.assertIn('provider=cerebras model=mock-model', metrics.output[0])
        self.assertIn('total_tokens=6', metrics.output[0])
        self.assertIn('finish_reason=tool_calls', metrics.output[0])
        self.assertNotIn('private-', metrics.output[0])
        self.assertNotIn('mock-key', metrics.output[0])

    def test_rate_limit_is_sanitized_and_classified(self):
        def respond(request):
            return httpx2.Response(429, headers={'retry-after': '3'}, json={
                'error': {'message': 'private-provider-detail'},
            })

        with self.assertRaises(LLMProviderError) as raised:
            self.mock_model(respond).invoke('example')
        self.assertEqual(raised.exception.retry_after, '3')
        self.assertEqual(provider_failure(raised.exception), (429, 'rate_limited', True))
        self.assertNotIn('private-provider-detail', str(raised.exception))

    def test_streaming_uses_chat_completions(self):
        def respond(request):
            payload = json.loads(request.content)
            self.assertIs(payload['stream'], True)
            chunks = [
                {'choices': [{'index': 0, 'delta': {'role': 'assistant', 'content': 'READY'}}]},
                {'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}]},
                {'choices': [], 'usage': {'prompt_tokens': 3, 'completion_tokens': 1, 'total_tokens': 4}},
            ]
            content = ''.join('data: ' + json.dumps({
                'id': 'mock', 'model': 'mock-model', 'created': 1, 'object': 'chat.completion.chunk', **chunk,
            }) + '\n\n' for chunk in chunks) + 'data: [DONE]\n\n'
            return httpx2.Response(200, headers={'content-type': 'text/event-stream'}, text=content)

        with self.assertLogs('agentix.llm.usage', level='INFO') as metrics:
            chunks = list(self.mock_model(respond).stream('example'))
        self.assertEqual(''.join(chunk.content for chunk in chunks), 'READY')
        self.assertIn('total_tokens=4', metrics.output[0])

    @override_settings(
        LLM_USAGE_LOG_ENABLED=False,
        LLM_TASK_MODELS={'research.search': {'provider': 'cerebras', 'model': 'research-model'}},
        LLM_PRICING_USD_PER_MILLION={'cerebras:research-model': {'input': 1, 'output': 2}},
    )
    def test_scoped_model_and_usage_work_when_logs_are_disabled(self):
        def respond(request):
            self.assertEqual(json.loads(request.content)['model'], 'research-model')
            return httpx2.Response(200, json={
                'id': 'mock', 'model': 'research-model', 'created': 1, 'object': 'chat.completion',
                'choices': [{'index': 0, 'finish_reason': 'stop', 'message': {
                    'role': 'assistant', 'content': 'private',
                }}],
                'usage': {'prompt_tokens': 10, 'completion_tokens': 4, 'total_tokens': 14},
            })

        with llm_task('research.search'), capture_usage() as captured:
            self.mock_model(respond).invoke('private')
        metrics = summarize_usage(captured, {})
        self.assertEqual(metrics['llm_calls'], 1)
        self.assertEqual(metrics['total_tokens'], 14)
        self.assertEqual(metrics['estimated_cost_usd'], '0.000018')
        self.assertEqual(get_llm().model_name, 'mock-model')

    def test_missing_usage_or_prices_are_not_reported_as_free(self):
        complete = {'llm_calls': 1, 'input_tokens': 11, 'total_tokens': 15,
                    'estimated_cost_usd': '0.00001'}
        aggregate = workflow_metrics({'metadata': {'usage_metrics': complete, 'prior_attempt_metrics': [
            {'usage_metrics': {'llm_calls': 1}},
        ]}}, duration_ms=50)
        self.assertEqual(aggregate, {'duration_ms': 50, 'llm_calls': 2})

    @override_settings(
        GROQ_API_KEY='mock-groq', SUPERVISOR_LLM_PROVIDER='groq', SUPERVISOR_LLM_MODEL='',
        SUPERVISOR_FALLBACK_PROVIDERS=(('cerebras', 'mock-model'),), CEREBRAS_FREE_TIER_CONFIRMED=True,
    )
    def test_supervisor_fallback_respects_retry_after(self):
        cache_key = 'agentix:supervisor:retry-after:groq'
        cache.delete(cache_key)
        self.addCleanup(cache.delete, cache_key)
        attempts = []

        def invoke(provider, model):
            attempts.append(provider)
            if provider == 'groq':
                raise LLMProviderError(429, headers={'retry-after': '30'}, provider='Groq')
            self.assertEqual(get_llm(model, provider=provider, role='supervisor').max_retries, 0)
            return 'ok'

        for _ in range(2):
            self.assertEqual(invoke_with_fallback(invoke, {'invocations': 0}), 'ok')
        self.assertEqual(attempts, ['groq', 'cerebras', 'cerebras'])
