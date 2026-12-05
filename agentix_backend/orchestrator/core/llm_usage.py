import logging
import re
from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal, InvalidOperation
from math import isfinite
from threading import Lock
from time import monotonic

from django.conf import settings
from langchain_core.callbacks import BaseCallbackHandler


logger = logging.getLogger('agentix.llm.usage')
_capture = ContextVar('agentix_llm_capture', default=None)
TOKEN_FIELDS = ('input_tokens', 'output_tokens', 'total_tokens')
CACHE_FIELDS = ('cache_read_tokens', 'cache_write_tokens')
FINISH_REASONS = {
    'stop': 'stop',
    'STOP': 'stop',
    'length': 'length',
    'MAX_TOKENS': 'length',
    'content_filter': 'content_filter',
    'SAFETY': 'content_filter',
    'RECITATION': 'content_filter',
    'BLOCKLIST': 'content_filter',
    'PROHIBITED_CONTENT': 'content_filter',
    'SPII': 'content_filter',
    'IMAGE_SAFETY': 'content_filter',
    'tool_calls': 'tool_calls',
    'MALFORMED_FUNCTION_CALL': 'tool_calls',
    'UNEXPECTED_TOOL_CALL': 'tool_calls',
    'function_call': 'function_call',
}


def safe_finish_reason(value):
    return FINISH_REASONS.get(value) if isinstance(value, str) else None


@contextmanager
def capture_usage():
    records = []
    reset = _capture.set(records)
    try:
        yield records
    finally:
        _capture.reset(reset)


def estimate_cost(provider, model, tokens):
    prices = settings.LLM_PRICING_USD_PER_MILLION.get(f'{provider}:{model}')
    if not isinstance(prices, dict) or not all(type(tokens.get(key)) is int for key in TOKEN_FIELDS[:2]):
        return None
    try:
        rates = [Decimal(str(prices[key])) for key in ('input', 'output')]
        if any(not rate.is_finite() or rate < 0 or rate > 10000 for rate in rates):
            return None
        return sum(rate * tokens[key] for rate, key in zip(rates, TOKEN_FIELDS[:2])) / 1000000
    except (KeyError, InvalidOperation, TypeError, ValueError):
        return None


def summarize_usage(records, fallback, *, calls_key=None, default_zero=False):
    if records:
        metrics = {'llm_calls': len(records), 'llm_latency_ms': sum(record['latency_ms'] for record in records)}
        for key in (*TOKEN_FIELDS, *CACHE_FIELDS, 'reasoning_tokens'):
            if all(key in record for record in records):
                metrics[key] = sum(record[key] for record in records)
        for key in ('estimated_cost_usd', 'reported_cost_usd'):
            priced = [record.get(key) for record in records]
            if all(cost is not None for cost in priced):
                metrics[key] = format(sum(priced), 'f')
        return metrics

    calls = fallback.get(calls_key) if calls_key else fallback.get('model_requests', fallback.get('model_responses'))
    if type(calls) is not int and fallback.get('provider_used') is not False and not default_zero:
        return {}
    calls = calls if type(calls) is int else 0
    metrics = {'llm_calls': calls}
    for key in TOKEN_FIELDS:
        if type(fallback.get(key)) is int and fallback[key] >= 0 and (calls <= 1 or key == 'total_tokens' and not calls_key):
            metrics[key] = fallback[key]
    return metrics


def public_metrics(metadata):
    usage = metadata.get('usage_metrics') or {}
    metrics = {key: usage[key] for key in ('llm_calls', 'llm_latency_ms', *TOKEN_FIELDS, *CACHE_FIELDS, 'reasoning_tokens')
               if type(usage.get(key)) is int and 0 <= usage[key] <= 10**12}
    duration = metadata.get('duration_ms', usage.get('duration_ms'))
    if type(duration) in (int, float) and 0 <= duration <= 10**12:
        metrics['duration_ms'] = duration
    for key in ('estimated_cost_usd', 'reported_cost_usd'):
        cost = usage.get(key)
        if isinstance(cost, str) and re.fullmatch(r'\d{1,12}(?:\.\d{1,15})?', cost):
            metrics[key] = cost
    return metrics


def workflow_metrics(state, *, duration_ms, additional_usage=None):
    metadata = state.get('metadata', {})
    parts = [public_metrics(metadata)]
    if additional_usage:
        parts.append(public_metrics({'usage_metrics': additional_usage}))
    parts.extend(public_metrics(attempt) for attempt in metadata.get('prior_attempt_metrics', []))
    parts.extend(public_metrics(result.metadata) for result in state.get('results', {}).values()
                 if result.status != 'blocked' and result.metadata)
    metrics = {'duration_ms': duration_ms}
    if all('llm_calls' in part for part in parts):
        metrics['llm_calls'] = sum(part['llm_calls'] for part in parts)
    for key in (*TOKEN_FIELDS, *CACHE_FIELDS):
        if all(key in part or part.get('llm_calls') == 0 for part in parts):
            metrics[key] = sum(part.get(key, 0) for part in parts)
    for key in ('estimated_cost_usd', 'reported_cost_usd'):
        if metrics.get('llm_calls') and all(key in part or part.get('llm_calls') == 0 for part in parts):
            metrics[key] = format(sum(Decimal(part.get(key, '0')) for part in parts), 'f')
    return metrics


class LLMUsage(BaseCallbackHandler):
    """Log one bounded metric record per LangChain model call, including streams."""

    run_inline = True

    def __init__(self, provider, model, role):
        self.provider = provider
        self.model = model if re.fullmatch(r'[A-Za-z0-9/_.:-]{1,120}', model) else 'unavailable'
        self.role = role
        self._starts = {}
        self._lock = Lock()

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
        with self._lock:
            self._starts[run_id] = (monotonic(), _capture.get())

    def on_llm_end(self, response, *, run_id, **kwargs):
        usage = {}
        details = {}
        for batch in response.generations:
            # Multiple choices may carry the same request totals.
            for generation in batch:
                message = getattr(generation, 'message', None)
                details = getattr(message, 'response_metadata', {})
                numbers = getattr(message, 'usage_metadata', None)
                if numbers:
                    for key in ('input_tokens', 'output_tokens', 'total_tokens'):
                        value = numbers.get(key)
                        if type(value) is int and value >= 0:
                            usage[key] = usage.get(key, 0) + value
                    reasoning = (numbers.get('output_token_details') or {}).get('reasoning')
                    if type(reasoning) is int and reasoning >= 0:
                        usage['reasoning_tokens'] = reasoning
                    details_in = numbers.get('input_token_details') or {}
                    for direction, field in (('read', 'cache_read'), ('write', 'cache_creation')):
                        cached = details_in.get(field)
                        if type(cached) is int and cached >= 0:
                            usage[f'cache_{direction}_tokens'] = cached
                    break
        self._record(run_id, 'response', usage, details=details)

    def on_llm_error(self, error, *, run_id, **kwargs):
        status = getattr(error, 'status_code', None)
        self._record(run_id, 'error', {}, status if type(status) is int and 100 <= status <= 599 else None)

    def _record(self, run_id, outcome, usage, status=None, details=None):
        with self._lock:
            entry = self._starts.pop(run_id, None)
        if entry is None:
            return
        started, capture = entry
        latency = round((monotonic() - started) * 1000)
        details = details or {}
        provider = 'groq' if details.get('agentix_provider') == 'groq' else self.provider
        model = details.get('model_name', self.model)
        model = model if isinstance(model, str) and re.fullmatch(r'[A-Za-z0-9/_.:-]{1,120}', model) else self.model
        finish_reason = safe_finish_reason(details.get('finish_reason'))
        cost = details.get('cost')
        reported_cost = Decimal(str(cost)) if type(cost) in (float, int) and isfinite(cost) and cost >= 0 else None
        if capture is not None:
            capture.append({'latency_ms': latency, **usage, 'provider': provider, 'model': model,
                            'fallback': details.get('agentix_fallback') is True or model != self.model,
                            'estimated_cost_usd': estimate_cost(provider, model, usage),
                            'reported_cost_usd': reported_cost, 'finish_reason': finish_reason})
        if not settings.LLM_USAGE_LOG_ENABLED:
            return
        logger.info(
            'llm_call provider=%s model=%s role=%s outcome=%s latency_ms=%d status=%s input_tokens=%s output_tokens=%s total_tokens=%s reasoning_tokens=%s cache_read_tokens=%s cache_write_tokens=%s reported_cost_usd=%s finish_reason=%s',
            provider, model, self.role, outcome, latency, status,
            usage.get('input_tokens'), usage.get('output_tokens'), usage.get('total_tokens'),
            usage.get('reasoning_tokens'), usage.get('cache_read_tokens'), usage.get('cache_write_tokens'),
            reported_cost, finish_reason,
        )
