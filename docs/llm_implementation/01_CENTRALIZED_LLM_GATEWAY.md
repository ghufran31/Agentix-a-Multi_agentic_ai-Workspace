# Centralized LLM gateway

The Supervisor and all specialists use `orchestrator.core.llm_factory` for
generation. OpenRouter is the default for both roles. See the
[OpenRouter migration guide](02_OPENROUTER.md) for current routing and setup.
RAG still embeds and retrieves
with Gemini and pgvector, and returns without a generation call if retrieval
finds no evidence. Gmail draft generation follows the specialist selection.

| Setting | Purpose |
| --- | --- |
| `GROQ_API_KEY`, `GROQ_MODEL_NAME` | Independent Groq credentials and model |
| `SPECIALIST_LLM_PROVIDER`, `SPECIALIST_LLM_MODEL` | Optional specialist override |
| `SUPERVISOR_LLM_PROVIDER`, `SUPERVISOR_LLM_MODEL` | Optional planning override |
| `CEREBRAS_API_KEY`, `CEREBRAS_MODEL_NAME` | Optional Cerebras credentials and exact model ID |
| `CEREBRAS_REQUEST_TIMEOUT`, `CEREBRAS_MAX_RETRIES`, `CEREBRAS_MAX_TOKENS` | Cerebras request limits |
| `SUPERVISOR_FALLBACK_ENABLED`, `SUPERVISOR_FALLBACK_1_*`, `SUPERVISOR_FALLBACK_2_*` | Optional ordered planning fallbacks |
| `LLM_PLANNER_HISTORY_MESSAGES` | Maximum recent messages sent with the plan, 0–12 |
| `LLM_USAGE_LOG_ENABLED` | Enable provider, model, elapsed time, HTTP status on errors, and available token totals |

Set the key and choose `cerebras` for either role to activate it. Cerebras
can also occupy a Supervisor fallback slot with an explicit model and
`CEREBRAS_FREE_TIER_CONFIRMED=true` after verifying that allocation. Leave
the key blank to keep it disabled. Gemini and OpenRouter remain available
through the existing role or fallback settings.

The dedicated Cerebras LangChain release excludes Python 3.13. Agentix uses
the [Cerebras OpenAI-compatible Chat Completions endpoint](https://inference-docs.cerebras.ai/resources/openai)
with `langchain-openai` and the OpenAI SDK. Production requirements inherit
the pins from `requirements.txt`. Cerebras structured calls use function
calling and local Pydantic parsing, so requests avoid combining native
structured response format with tools. Compatibility depends on the model.

Specialist requests use configured SDK retries. Supervisor requests disable
SDK retries and can advance to another eligible provider on temporary errors.
Provider cooldowns honor Retry-After where supplied. Authentication and
validation failures stop routing. Fallback applies to planning, so it does
not replay specialist tool workflows or partially emitted streams. Usage
logs report one record per model call, aggregated across stream chunks when
the provider supplies usage. They exclude prompts, output, credentials and
response bodies. SDK retries are not counted as separate log records.

## Verification before the OpenRouter migration

- 47 focused gateway, factory, fallback and planner tests passed. Cerebras
  test traffic used a local mock transport for tool calls, Pydantic outputs,
  streaming and an HTTP 429 response.
- 20 additional RAG and specialist dispatch unit tests passed. Two scoped
  dispatch tests passed against disposable PostgreSQL.
- Two live Groq `openai/gpt-oss-120b` calls used synthetic prompts. A
  `PlannerDecision` containing one lookup task validated with 1,100 tokens.
  A streamed `READY` response arrived in 43 chunks and used 128 tokens.
  Total usage was 1,228 tokens. No task was executed.
- Django checks, `pip check` and Compose configuration validation passed.
  Compose validation used placeholders for required secret fields. No Docker
  image build or live Cerebras request was made.
