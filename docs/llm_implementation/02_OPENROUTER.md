# OpenRouter generation gateway

## Architecture

Supervisor planning and all generation-enabled specialists use
`orchestrator.core.llm_factory.get_llm`. The existing LangChain
`ChatOpenRouter` integration uses the OpenAI-compatible Chat Completions API.
`structured_llm` carries the Pydantic contract through function calling and
validates the result in Agentix. LangGraph owns checkpoints, approvals and tool
execution. Existing deterministic lookups and XGBoost prediction keep their
current paths. RAG uses a separate OpenRouter embedding request at 768
dimensions. See [Document RAG](../RAG_AGENT.md) for the embedding model and
how to rebuild older Gemini indexes.

| Path | Generation using the gateway |
|---|---|
| Supervisor | Structured decisions for requests that need planning. |
| Database | Interactive assistant. Scoped reads and writes dispatched by a validated plan use Django directly. |
| Project | Drafting tools and structured specification synthesis. |
| Matching | Conversational matching and explanations. Scores still come from the existing XGBoost model. |
| Research | Search orchestration and synthesis over verified evidence. |
| Gmail and RAG | Email draft generation and grounded document answers. |

Gemini, Groq and Cerebras remain available as explicit generation overrides.

## Configuration

Use the existing backend virtual environment and install the project's
requirements as described in the [repository setup](../../README.md#windows-powershell-setup).
This migration uses the existing `langchain-openrouter` and OpenRouter SDK pins.

Copy missing settings from the repository-root `.env.example` into your
existing ignored `.env`. Set the following values in that file or in Dokploy's
backend environment. Keep the API key out of source control and browser builds.

```dotenv
OPENROUTER_API_KEY=
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=deepseek/deepseek-v4.1-flash-1017
SUPERVISOR_LLM_PROVIDER=openrouter
SPECIALIST_LLM_PROVIDER=openrouter
SUPERVISOR_LLM_MODEL=
SPECIALIST_LLM_MODEL=
SUPERVISOR_FALLBACK_ENABLED=false
```

Paste your OpenRouter key after `OPENROUTER_API_KEY=` when Phase B is authorized.
Restart Django and the execution worker after changing their environment.
`OPENROUTER_MODEL_NAME` remains a legacy alias when the new variable is blank.
Existing explicit role settings take precedence over defaults. The
production Compose backend environment is shared by web and worker.

| Setting | Default and effect |
|---|---|
| `OPENROUTER_FALLBACK_MODELS` | `z-ai/glm-5.3-flash,openai/gpt-oss-120b`, ordered comma-separated IDs. Blank disables the native model list. |
| `OPENROUTER_SORT` | `price`. Use `throughput` or `latency` to change the selection preference. |
| `OPENROUTER_MAX_PRICE` | Blank uses `{"prompt":0.50,"completion":1.50}` in USD per million tokens. |
| `OPENROUTER_REASONING_EFFORT` | `low`. Accepts `high` or blank to defer to provider defaults. |
| `OPENROUTER_MAX_TOKENS`, `OPENROUTER_TIMEOUT_MS` | `4096` output tokens and `30000` ms. |
| `OPENROUTER_GROQ_FALLBACK` | `true`. Requires `GROQ_API_KEY` and uses `GROQ_MODEL_NAME`. |
| `OPENROUTER_HEALTH_TTL` | `900` seconds for the catalog cache used by the health command. |
| `OPENROUTER_WORKFLOW_TOKEN_LIMIT`, `OPENROUTER_WORKFLOW_ESTIMATED_USD` | `0` disables each optional admission limit. |

Verified in the public model catalog on December 4, 2026. Amounts are the
listed prompt and completion prices in USD per million tokens.

| Model | Context | Prompt / completion | Tools and structured outputs |
|---|---:|---:|---|
| `deepseek/deepseek-v4.1-flash-1017` | 1,048,576 | $0.02 / $0.20 | Both listed |
| `z-ai/glm-5.3-flash` | 1,048,576 | $0.15 / $0.50 | Both listed |
| `openai/gpt-oss-120b` | 131,072 | $0.09 / $0.36 | Both listed |

The catalog listed no expiration date for these IDs. The selected endpoint
can have different prices. The requested price ceiling applies even when
throughput is preferred. [OpenRouter Models API](https://openrouter.ai/api/v1/models) · [Model routing](https://openrouter.ai/blog/insights/model-routing/)

## Fallback, cost and health

OpenRouter receives the ordered model list and routes to endpoints that
support the request parameters within its price cap. The gateway submits
one SDK attempt. Independent Groq can handle an eligible network error,
timeout, rate limit, credit exhaustion, unavailable model or server error
before a response or stream chunk is returned. Authentication and malformed
requests stop. Once streaming has yielded a chunk, the gateway surfaces
failure without replay. The gateway retries generation at its call boundary
and never restarts the enclosing tool workflow. Explicit legacy Supervisor
fallback configuration remains available with its existing separate rules.

The optional workflow limits reserve prompt bytes plus output tokens at
admission, with the configured OpenRouter price ceilings. These are
conservative estimates for one graph invocation. Approval resumes start a
new invocation, and Groq costs are outside these OpenRouter-only limits.
Use a provider key spending limit for an enforceable account-side boundary.
Gateway logs separate reported cost from estimates and omit prompts, key
values, and response payloads. Automatic credit purchases are outside the gateway.

From `agentix_backend`, with the project environment active:

```bash
python manage.py check_openrouter --refresh
python manage.py check_openrouter --credits
```

The first command checks the public catalog without inference or a key. The
second reads the configured key limit and account credits when authorized.
Use `--refresh` to bypass the catalog cache. The command is operator-run.
Pricing changes are compared against the previous catalog if the configured
Django cache still holds it. Separate processes need a shared cache for that
comparison to persist across command runs.
Catalog availability and listed prices do not prove successful inference or
endpoint-specific compatibility. [Key information](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key) · [Account credits](https://openrouter.ai/docs/api/api-reference/credits/get-credits)

For retirement or a pricing change, verify a replacement's exact ID, tools,
structured output, reasoning parameters, context and price. Update
`OPENROUTER_MODEL` or the fallback list centrally, run the health check, and
repeat the authorized smoke on a capped key. For 401 or 403, verify the key
and account permissions. For 402 check credits and the key limit. For 404
check retirement, price ceilings and parameter eligibility. On 429 stop the
live verification and review the rate limit before another session.

## Testing and exhibition checklist

Phase A is offline. Run the Django suite against disposable PostgreSQL
with pgvector available. Use mocked provider transports.

```bash
python manage.py test orchestrator.test_llm_factory orchestrator.test_llm_gateway orchestrator.test_supervisor_fallback
```

Phase B requires separate authorization. Create an isolated key with a
spending limit of $0.50 or less in OpenRouter, add it to the ignored
`.env`, and start with the four small smoke requests below. The command
checks the key's limit before inference and reports latency, streamed
first visible token, and tokens and cost when returned.

```bash
python manage.py smoke_openrouter --confirm-paid --budget-usd 0.50
# Only if needed and still within the same key budget
python manage.py smoke_openrouter --confirm-paid --model z-ai/glm-5.3-flash
```

Record the returned model and upstream provider when available. Direct
fallback model probes verify the model itself. They do not prove native
failover. For an authorized routing drill, use a disposable process
configuration and the same capped key. Keep the ordinary primary probe
separate, and inspect the returned model and gateway logs. Use a local
mock transport fault for Groq failover verification before a real Groq test.

Before the exhibition, use synthetic records and one short prompt per
capability. Verify the Supervisor routes a read-only lookup, then run
`test_database_agent --user-id <id> --company-id <id>`,
`test_project_agent`, `test_matching_agent --user-id <id> --company-id <id>`,
and `test_research_agent --question "What is PostgreSQL?"` only as needed.
For one multi-agent check, ask for a synthetic project's requirements and
employee recommendations. Review the approval boundary in a disposable
company. Verify Gemini retrieval separately with a known synthetic indexed
document. Stop at the configured key limit and record usage, tool results,
approval behavior and any unverified fallbacks before switching to the
exhibition key.
