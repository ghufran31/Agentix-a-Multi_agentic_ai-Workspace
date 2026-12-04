from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test.signals import setting_changed
from httpx import NetworkError, RemoteProtocolError, TimeoutException
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI
from langchain_openrouter import ChatOpenRouter
from openai import APIConnectionError as CerebrasConnectionError, APIError as CerebrasAPIError
from openrouter.errors import OpenRouterError

from .llm_usage import LLMUsage


PROVIDER_KEYS = {
    'groq': 'GROQ_API_KEY', 'gemini': 'GOOGLE_API_KEY',
    'openrouter': 'OPENROUTER_API_KEY', 'cerebras': 'CEREBRAS_API_KEY',
}
_current_task = ContextVar('agentix_llm_task', default=None)


@contextmanager
def llm_task(capability):
    scope = _current_task.set(capability)
    try:
        yield
    finally:
        _current_task.reset(scope)


class LLMProviderError(RuntimeError):
    def __init__(self, status_code=None, *, headers=None, temporary=False, provider='OpenRouter'):
        self.status_code = status_code
        self.retry_after = (headers or {}).get('retry-after')
        self.temporary = temporary
        detail = {
            401: 'authentication failed',
            402: 'insufficient credits',
            403: 'request forbidden',
            404: 'model or compatible endpoint unavailable',
            429: 'rate limit reached',
        }.get(status_code, 'request failed' if status_code else 'connection failed')
        super().__init__(f'{provider} {detail}' + (f' (HTTP {status_code})' if status_code else ''))


def _cerebras_error(exc):
    return LLMProviderError(
        getattr(exc, 'status_code', None), headers=getattr(getattr(exc, 'response', None), 'headers', None),
        temporary=isinstance(exc, CerebrasConnectionError), provider='Cerebras',
    )


class AgentixCerebras(ChatOpenAI):
    """Use the compatible endpoint and discard raw SDK error bodies."""

    def _generate(self, *args, **kwargs):
        try:
            return super()._generate(*args, **kwargs)
        except CerebrasAPIError as exc:
            raise _cerebras_error(exc) from None

    async def _agenerate(self, *args, **kwargs):
        try:
            return await super()._agenerate(*args, **kwargs)
        except CerebrasAPIError as exc:
            raise _cerebras_error(exc) from None

    def _stream(self, *args, **kwargs):
        try:
            yield from super()._stream(*args, **kwargs)
        except CerebrasAPIError as exc:
            raise _cerebras_error(exc) from None

    async def _astream(self, *args, **kwargs):
        try:
            async for chunk in super()._astream(*args, **kwargs):
                yield chunk
        except CerebrasAPIError as exc:
            raise _cerebras_error(exc) from None


class AgentixOpenRouter(ChatOpenRouter):
    """Expose safe errors without provider response bodies or headers."""

    def _generate(self, *args, **kwargs):
        kwargs['retries'] = None
        try:
            return super()._generate(*args, **kwargs)
        except (OpenRouterError, NetworkError, RemoteProtocolError, TimeoutException) as exc:
            raise LLMProviderError(
                getattr(exc, 'status_code', None), headers=getattr(exc, 'headers', None),
                temporary=not isinstance(exc, OpenRouterError),
            ) from None

    async def _agenerate(self, *args, **kwargs):
        kwargs['retries'] = None
        try:
            return await super()._agenerate(*args, **kwargs)
        except (OpenRouterError, NetworkError, RemoteProtocolError, TimeoutException) as exc:
            raise LLMProviderError(
                getattr(exc, 'status_code', None), headers=getattr(exc, 'headers', None),
                temporary=not isinstance(exc, OpenRouterError),
            ) from None

    def _stream(self, *args, **kwargs):
        kwargs['retries'] = None
        try:
            yield from super()._stream(*args, **kwargs)
        except (OpenRouterError, NetworkError, RemoteProtocolError, TimeoutException) as exc:
            raise LLMProviderError(
                getattr(exc, 'status_code', None), headers=getattr(exc, 'headers', None),
                temporary=not isinstance(exc, OpenRouterError),
            ) from None

    async def _astream(self, *args, **kwargs):
        kwargs['retries'] = None
        try:
            async for chunk in super()._astream(*args, **kwargs):
                yield chunk
        except (OpenRouterError, NetworkError, RemoteProtocolError, TimeoutException) as exc:
            raise LLMProviderError(
                getattr(exc, 'status_code', None), headers=getattr(exc, 'headers', None),
                temporary=not isinstance(exc, OpenRouterError),
            ) from None


def resolve_llm_selection(model_name=None, *, provider=None, role='specialist'):
    if role not in {'specialist', 'supervisor'}:
        raise ImproperlyConfigured('Unknown LLM role.')
    role_provider = getattr(settings, f'{role.upper()}_LLM_PROVIDER', 'groq')
    task = settings.LLM_TASK_MODELS.get(_current_task.get(), {}) if role == 'specialist' else {}
    if not isinstance(task, dict) or any(not isinstance(value, str) for value in task.values()):
        raise ImproperlyConfigured('LLM task overrides must specify provider and model strings.')
    task_provider = task.get('provider', role_provider).strip().lower()
    selected = (provider if provider is not None else task_provider).strip().lower()
    if selected not in PROVIDER_KEYS:
        raise ImproperlyConfigured('LLM provider must be groq, gemini, openrouter, or cerebras.')
    role_model = getattr(settings, f'{role.upper()}_LLM_MODEL', '')
    if selected != role_provider.strip().lower():
        role_model = ''
    task_model = task.get('model', '') if task_provider == selected else ''
    model = (model_name or task_model or role_model or getattr(settings, f'{selected.upper()}_MODEL_NAME', '')).strip()
    if not model:
        raise ImproperlyConfigured(f'Configure a model for the {selected} provider.')
    return selected, model


def get_llm(model_name=None, *, provider=None, role='specialist'):
    selected, model = resolve_llm_selection(model_name, provider=provider, role=role)
    return _provider_model(selected, model, role)


@lru_cache(maxsize=16)
def _provider_model(selected, model, role):
    setting = PROVIDER_KEYS[selected]
    key = getattr(settings, setting, '').strip()
    if not key:
        raise ImproperlyConfigured(f'Set {setting} in the repository-root .env file or environment.')
    callbacks = [LLMUsage(selected, model, role)]
    if selected == 'cerebras':
        return AgentixCerebras(
            model=model, api_key=key, base_url='https://api.cerebras.ai/v1', temperature=0,
            use_responses_api=False, callbacks=callbacks, stream_usage=True,
            timeout=settings.CEREBRAS_REQUEST_TIMEOUT, max_tokens=settings.CEREBRAS_MAX_TOKENS,
            max_retries=0 if role == 'supervisor' else settings.CEREBRAS_MAX_RETRIES,
        )
    if selected == 'gemini':
        return ChatGoogleGenerativeAI(
            model=model, google_api_key=key, vertexai=False, temperature=0,
            timeout=settings.GEMINI_REQUEST_TIMEOUT, max_retries=0, callbacks=callbacks,
        )
    if selected == 'openrouter':
        if not (model == 'openrouter/free' or model.endswith(':free')):
            raise ImproperlyConfigured('OpenRouter requires an explicit :free model or openrouter/free.')
        return AgentixOpenRouter(
            api_key=key,
            base_url='https://openrouter.ai/api/v1',
            model=model,
            temperature=0,
            timeout=settings.OPENROUTER_TIMEOUT_MS,
            max_tokens=settings.OPENROUTER_MAX_TOKENS,
            max_retries=0,
            openrouter_provider={'require_parameters': True, 'allow_fallbacks': False},
            streaming=False,
            callbacks=callbacks,
        )
    return ChatGroq(
        api_key=key,
        model=model,
        temperature=settings.GROQ_TEMPERATURE,
        timeout=settings.GROQ_REQUEST_TIMEOUT,
        max_retries=0 if role == 'supervisor' else settings.GROQ_MAX_RETRIES,
        max_tokens=min(settings.GROQ_MAX_TOKENS, 3072) if role == 'supervisor' else settings.GROQ_MAX_TOKENS,
        callbacks=callbacks,
    )


def supervisor_structured_method(provider):
    return 'function_calling' if provider != 'gemini' else 'json_schema'


def structured_llm(model, schema, *, include_raw=False):
    if isinstance(model, ChatGoogleGenerativeAI):
        return model.with_structured_output(schema, method='json_schema', include_raw=include_raw)
    if isinstance(model, AgentixCerebras):
        return model.with_structured_output(schema, method='function_calling', include_raw=include_raw)
    from .plan_schemas import PlannerDecision

    if schema is PlannerDecision and isinstance(model, ChatGroq):
        return model.with_structured_output(
            schema, method=supervisor_structured_method('groq'), include_raw=include_raw,
            parallel_tool_calls=False,
        )
    method = 'function_calling' if isinstance(model, ChatOpenRouter) else 'json_schema'
    return model.with_structured_output(schema, method=method, strict=False, include_raw=include_raw)


def _clear_factory_cache(setting, **kwargs):
    if setting.startswith(('GROQ_', 'OPENROUTER_', 'GEMINI_', 'GOOGLE_API_KEY', 'CEREBRAS_', 'LLM_USAGE_',
                           'SPECIALIST_LLM_', 'SUPERVISOR_LLM_')):
        get_llm.cache_clear()


get_llm.cache_clear = _provider_model.cache_clear
setting_changed.connect(_clear_factory_cache)
