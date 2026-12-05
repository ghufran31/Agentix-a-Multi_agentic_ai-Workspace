import json
from decimal import Decimal

import httpx
from django.conf import settings
from django.core.cache import cache
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from orchestrator.core.llm_factory import openrouter_base_url, openrouter_options


def fetch(url, path, key=None):
    try:
        response = httpx.get(f'{url}/{path}', headers={'Authorization': f'Bearer {key}'} if key else {},
                             timeout=settings.OPENROUTER_TIMEOUT_MS / 1000, follow_redirects=False)
        response.raise_for_status()
        return response.json()['data']
    except httpx.HTTPStatusError as exc:
        raise CommandError(f'OpenRouter {path} returned HTTP {exc.response.status_code}.') from None
    except (httpx.RequestError, ValueError, KeyError):
        raise CommandError(f'OpenRouter {path} is unavailable or returned an invalid response.') from None


class Command(BaseCommand):
    help = 'Check OpenRouter model metadata and optionally the configured key and account credits. No inference.'

    def add_arguments(self, parser):
        parser.add_argument('--refresh', action='store_true', help='Bypass the catalog cache.')
        parser.add_argument('--credits', action='store_true', help='Read key limit and account credits when allowed.')

    def handle(self, *args, **options):
        url = openrouter_base_url()
        primary = settings.OPENROUTER_MODEL_NAME
        routing = openrouter_options(primary)
        models = routing.get('model_kwargs', {}).get('models', [primary])
        cache_key = 'agentix:openrouter:model-health:v1'
        previous = cache.get(cache_key)
        catalog = None if options['refresh'] else previous
        if catalog is None:
            catalog = fetch(url, 'models')
            cache.set(cache_key, catalog, max(0, settings.OPENROUTER_HEALTH_TTL))
        by_id = {row['id']: row for row in catalog}
        previous_prices = {row['id']: row.get('pricing') for row in previous or ()}
        unhealthy = []
        for model in models:
            row = by_id.get(model)
            if row is None:
                unhealthy.append(model)
                self.stdout.write(f'{model}: missing from the public catalog')
                continue
            parameters = set(row.get('supported_parameters') or ())
            prices = row.get('pricing') or {}
            ceilings = routing['openrouter_provider'].get('max_price', {})
            pricing_above_cap = any(
                price is not None and Decimal(str(price)) * 1_000_000 > Decimal(str(ceilings[k]))
                for k in ceilings if (price := prices.get(k)) is not None
            )
            context = row.get('context_length')
            expiration = row.get('expiration_date')
            expired = isinstance(expiration, str) and expiration[:10] <= timezone.localdate().isoformat()
            if (not {'tools', 'structured_outputs'} <= parameters or pricing_above_cap or expired
                    or not isinstance(context, int) or context <= settings.OPENROUTER_MAX_TOKENS):
                unhealthy.append(model)
            self.stdout.write(json.dumps({
                'model': model, 'context_tokens': context, 'expiration_date': expiration,
                'pricing_per_token': {key: prices.get(key) for key in ('prompt', 'completion')},
                'pricing_changed_since_cached_check': prices != previous_prices[model] if model in previous_prices else None,
                'tools': 'tools' in parameters, 'structured_outputs': 'structured_outputs' in parameters,
                'catalog_price_above_cap': pricing_above_cap,
            }))
        if options['credits']:
            key = settings.OPENROUTER_API_KEY.strip()
            if not key:
                raise CommandError('Set OPENROUTER_API_KEY before checking account credits.')
            info = fetch(url, 'key', key)
            self.stdout.write(json.dumps({'key_limit_remaining_usd': info.get('limit_remaining')}))
            try:
                credits = fetch(url, 'credits', key)
            except CommandError as exc:
                self.stderr.write(str(exc))
            else:
                self.stdout.write(json.dumps({
                    'account_remaining_usd': str(Decimal(str(credits['total_credits'])) - Decimal(str(credits['total_usage']))),
                }))
        if unhealthy:
            raise CommandError('Review the model availability, supported parameters, context and listed pricing above.')
