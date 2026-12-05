import json
from decimal import Decimal, InvalidOperation
from time import monotonic

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from pydantic import BaseModel

from orchestrator.core.llm_factory import get_llm, openrouter_base_url, structured_llm
from orchestrator.core.llm_usage import capture_usage
from orchestrator.core.supervisor_routing import PROVIDER_EXCEPTIONS

from .check_openrouter import fetch


class CheckResult(BaseModel):
    answer: int


def add_one(value: int) -> int:
    """Add one to a test integer."""
    return value + 1


class Command(BaseCommand):
    help = 'Run a small paid smoke test with a dedicated OpenRouter key capped at $0.50 or less.'

    def add_arguments(self, parser):
        parser.add_argument('--confirm-paid', action='store_true')
        parser.add_argument('--budget-usd', default='0.50')
        parser.add_argument('--model', help='Test an exact OpenRouter model without fallback.')

    def handle(self, *args, **options):
        if not options['confirm_paid']:
            raise CommandError('Phase B authorization is required. Pass --confirm-paid only after approval.')
        try:
            budget = Decimal(options['budget_usd'])
        except InvalidOperation:
            raise CommandError('Supply a decimal budget up to $0.50.') from None
        if not budget.is_finite() or not 0 < budget <= Decimal('0.50'):
            raise CommandError('Supply a positive budget up to $0.50.')
        key = settings.OPENROUTER_API_KEY.strip()
        if not key:
            raise CommandError('Set OPENROUTER_API_KEY to a dedicated capped key.')
        key_info = fetch(openrouter_base_url(), 'key', key)
        remaining = key_info.get('limit_remaining')
        limit = key_info.get('limit')
        if type(limit) not in (int, float) or type(remaining) not in (int, float) or not (
                0 < Decimal(str(remaining)) <= Decimal(str(limit)) <= budget):
            raise CommandError('Use a dedicated OpenRouter key with enough remaining credit and a limit within the test budget.')
        model = get_llm(options['model'], provider='openrouter').model_copy(
            update={'max_tokens': 256, 'independent_fallback': False, 'model_kwargs': {}},
        )
        started = monotonic()
        try:
            with capture_usage() as usage:
                response = model.invoke('Reply with exactly READY.')
                if not response.content:
                    raise CommandError('Connectivity test returned empty content.')
                stream_started = monotonic()
                first = None
                for chunk in model.stream('Say hello briefly.'):
                    if first is None and chunk.content:
                        first = round((monotonic() - stream_started) * 1000)
                if first is None:
                    raise CommandError('Streaming test returned no visible content.')
                result = structured_llm(model, CheckResult).invoke('Return the answer 2.')
                if result != CheckResult(answer=2):
                    raise CommandError('Structured output did not match the fixture.')
                tool = model.bind_tools([add_one], tool_choice='add_one').invoke('Call add_one with value 2.')
                if len(tool.tool_calls) != 1 or tool.tool_calls[0]['name'] != 'add_one' or tool.tool_calls[0]['args'] != {'value': 2}:
                    raise CommandError('Tool call did not match the fixture.')
        except PROVIDER_EXCEPTIONS as exc:
            raise CommandError(f'OpenRouter smoke failed, status {getattr(exc, "status_code", None)}.') from None
        self.stdout.write(json.dumps({
            'model': response.response_metadata.get('model_name', model.model_name),
            'provider': response.response_metadata.get('provider', 'openrouter'),
            'requests': len(usage), 'first_visible_token_ms': first,
            'duration_ms': round((monotonic() - started) * 1000),
            'usage': usage, 'tool_call': 'passed', 'structured_output': 'passed',
            'model_fallback_enabled': False,
        }, default=str))
