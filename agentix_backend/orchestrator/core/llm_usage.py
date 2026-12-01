import logging
import re
from threading import Lock
from time import monotonic

from langchain_core.callbacks import BaseCallbackHandler


logger = logging.getLogger('agentix.llm.usage')


class LLMUsage(BaseCallbackHandler):
    """Log one bounded metric record per LangChain model call, including streams."""

    def __init__(self, provider, model, role):
        self.provider = provider
        self.model = model if re.fullmatch(r'[A-Za-z0-9/_.:-]{1,120}', model) else 'unavailable'
        self.role = role
        self._starts = {}
        self._lock = Lock()

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
        with self._lock:
            self._starts[run_id] = monotonic()

    def on_llm_end(self, response, *, run_id, **kwargs):
        usage = {}
        for batch in response.generations:
            # Multiple choices may carry the same request totals.
            for generation in batch:
                numbers = getattr(getattr(generation, 'message', None), 'usage_metadata', None)
                if numbers:
                    for key in ('input_tokens', 'output_tokens', 'total_tokens'):
                        value = numbers.get(key)
                        if type(value) is int and value >= 0:
                            usage[key] = usage.get(key, 0) + value
                    break
        self._record(run_id, 'response', usage)

    def on_llm_error(self, error, *, run_id, **kwargs):
        status = getattr(error, 'status_code', None)
        self._record(run_id, 'error', {}, status if type(status) is int and 100 <= status <= 599 else None)

    def _record(self, run_id, outcome, usage, status=None):
        with self._lock:
            started = self._starts.pop(run_id, None)
        if started is None:
            return
        logger.info(
            'llm_call provider=%s model=%s role=%s outcome=%s latency_ms=%d status=%s input_tokens=%s output_tokens=%s total_tokens=%s',
            self.provider, self.model, self.role, outcome, round((monotonic() - started) * 1000),
            status, usage.get('input_tokens'), usage.get('output_tokens'), usage.get('total_tokens'),
        )
