"""Conservative OpenRouter request admissions within a graph invocation."""
import json
from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal, InvalidOperation
from threading import Lock

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


_budget = ContextVar('openrouter_budget', default=None)


def budget_active():
    return _budget.get() is not None


@contextmanager
def openrouter_budget():
    token_limit = settings.OPENROUTER_WORKFLOW_TOKEN_LIMIT
    try:
        usd_limit = Decimal(settings.OPENROUTER_WORKFLOW_ESTIMATED_USD)
    except InvalidOperation:
        raise ImproperlyConfigured('Invalid OpenRouter workflow cost limit.') from None
    if token_limit < 0 or not usd_limit.is_finite() or usd_limit < 0:
        raise ImproperlyConfigured('OpenRouter workflow limits must be nonnegative.')
    scope = _budget.set([token_limit, usd_limit, 0, Decimal(0), Lock()] if token_limit or usd_limit else None)
    try:
        yield
    finally:
        _budget.reset(scope)


def admit(payload, output_tokens, prices):
    budget = _budget.get()
    if budget is None:
        return True
    token_limit, usd_limit, _, _, lock = budget
    # UTF-8 bytes are a deliberately conservative proxy for text tokens.
    prompt_tokens = len(json.dumps(payload, ensure_ascii=False, default=str).encode()) + 128
    estimate = sum(Decimal(str(prices.get(k, 0))) * count
                   for k, count in (('prompt', prompt_tokens), ('completion', output_tokens))) / 1_000_000
    with lock:
        if ((token_limit and budget[2] + prompt_tokens + output_tokens > token_limit)
                or (usd_limit and budget[3] + estimate > usd_limit)):
            return False
        budget[2] += prompt_tokens + output_tokens
        budget[3] += estimate
    return True
