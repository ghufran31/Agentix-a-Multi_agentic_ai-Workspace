# Agentix V1 deployment on Dokploy

This release uses the existing backend Docker Compose application and a separate React Application. Keep the current backend application identity, database service, and `postgres_data` volume. Deploy only after reviewing the release and rehearsing recovery.

| Dokploy resource | Source and build | Public route | Container port |
| --- | --- | --- | --- |
| Existing backend Compose application | GitHub, reviewed branch or release revision, Compose mode, `./compose.production.yaml` | [Backend](https://api-agentix.duckdns.org) on service `web`, path `/`, HTTPS | 8000 |
| Frontend Application | Same repository and revision, Dockerfile build, Docker context `agentix_frontend`, Dockerfile `agentix_frontend/Dockerfile` relative to checkout | [Frontend](https://agentixx.duckdns.org), path `/`, HTTPS | 8080 |

Configure both hostnames to point to the Oracle VPS. Use Dokploy's Domains controls and Let's Encrypt. Route WebSocket upgrades through the API domain at `wss://api-agentix.duckdns.org/ws/chat/`. Preserve the original host and TLS scheme in proxy headers. Keep the database, Redis, and worker private. Standard internal ports are PostgreSQL 5432 and Redis 6379. Keep auto-deploy disabled while rehearsing an update. [Dokploy Compose setup](https://docs.dokploy.com/docs/core/docker-compose/example) · [Dokploy domains](https://docs.dokploy.com/docs/core/docker-compose/domains) · [Dokploy application build types](https://docs.dokploy.com/docs/core/applications/build-type)

## Backend environment

Use the existing application's **Environment** editor and [production example](../../.env.production.example). Keep secret values in Dokploy or the existing secret store. Preserve all database names, roles, passwords and the Django signing key. A populated PostgreSQL data directory retains its stored credentials.

| Setting | Value or source |
| --- | --- |
| `DJANGO_SECRET_KEY` | Existing strong signing key |
| `DJANGO_ALLOWED_HOSTS` | `api-agentix.duckdns.org` |
| `DJANGO_CORS_ALLOWED_ORIGINS` | `https://agentixx.duckdns.org` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://api-agentix.duckdns.org,https://agentixx.duckdns.org` |
| `WEBSOCKET_ALLOWED_ORIGINS` | `https://agentixx.duckdns.org,https://api-agentix.duckdns.org` |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD` | Existing database and application role settings. Compose supplies `db:5432` to Django. |
| `POSTGRES_USER`, `POSTGRES_PASSWORD` | Existing bootstrap administrator settings. Keep separate from the app role. |
| `REDIS_URL` | `redis://redis:6379/0` for bundled Redis |
| `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET` | Google web application OAuth credentials, if enabling Gmail |
| `GOOGLE_OAUTH_REDIRECT_URI` | `https://api-agentix.duckdns.org/api/v1/integrations/google/callback/` |
| `GOOGLE_OAUTH_TOKEN_ENCRYPTION_KEY` | Existing Fernet key. Keep it with encrypted recovery material. |
| `AGENTIX_FRONTEND_INTEGRATIONS_URL` | `https://agentixx.duckdns.org/integrations` |
| `GROQ_API_KEY`, `GOOGLE_API_KEY`, `TAVILY_API_KEY` | Set for the integrations in use. `GOOGLE_API_KEY` supplies embeddings only when Gemini is explicitly selected. |
| `CEREBRAS_API_KEY`, `OPENROUTER_API_KEY` | Optional Cerebras key and the shared OpenRouter key for generation and default document embeddings. See [OpenRouter configuration](../llm_implementation/02_OPENROUTER.md). |
| `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_OPENROUTER_PROVIDER`, `EMBEDDING_DIMENSIONS` | Defaults are `openrouter`, `openai/text-embedding-3-small`, `openai`, and `768`. Apply the same configuration to web and worker. [Document re-indexing](../RAG_AGENT.md#change-embedding-models) |
| `SPECIALIST_LLM_PROVIDER`, `SUPERVISOR_LLM_PROVIDER` and model overrides | OpenRouter defaults. Keep `SUPERVISOR_FALLBACK_ENABLED=false` for the native model chain and independent Groq fallback. |

Register the exact callback, including its trailing slash, in the Google OAuth web client. The frontend integration URL also defines the allowed browser origin for the one-time OAuth handoff. Keep the client secret and token encryption key on the backend. For a first-time integration, generate a Fernet key with `python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'` in a private terminal and store it securely. [Google OAuth setup](../GOOGLE_OAUTH_SETUP.md) · [Google web server OAuth](https://developers.google.com/identity/protocols/oauth2/web-server)

### Workspace concurrency and model settings

Set `AGENTIX_WORKFLOW_PARALLELISM=2` initially on the current Oracle VPS
(2 vCPUs, 12 GB RAM). This caps concurrent tasks per workflow. The default is
`4`, and Django clamps integer values to the supported range of 1–16.

Leave both optional settings blank to use empty maps. A blank
`LLM_TASK_MODELS` keeps the configured specialist defaults. A blank
`LLM_PRICING_USD_PER_MILLION` omits estimated costs. Nonempty values must be
JSON objects. Example values for a Compose environment file are shown below.

```dotenv
AGENTIX_WORKFLOW_PARALLELISM=2
LLM_TASK_MODELS='{"project.plan":{"provider":"groq","model":"openai/gpt-oss-120b"}}'
LLM_PRICING_USD_PER_MILLION='{"groq:openai/gpt-oss-120b":{"input":0.5,"output":1.0}}'
```

Model overrides are keyed by specialist capability and use `provider` and
`model` strings. Supported providers are `groq`, `gemini`, `openrouter`,
and `cerebras`. Pricing is keyed by `provider:model` and requires both
`input` and `output` rates in USD per million tokens. Replace the
illustrative rates with verified rates for your account. An estimate requires
both rates and reported input and output token counts.

Compose passes all three settings to Django web and the execution worker
through their shared backend environment.

## Frontend build arguments

The frontend Dockerfile uses the production URLs below when Dokploy omits the build arguments or passes empty values. To use different endpoints, set non-empty values in **Environment → Build Time Arguments** in the Dokploy Application. Vite embeds the URLs at build time, so changing either value requires rebuilding the image.

```dotenv
VITE_API_BASE_URL=https://api-agentix.duckdns.org
VITE_WS_BASE_URL=wss://api-agentix.duckdns.org/ws/chat/
```

Nginx serves the built React application and falls back to `index.html` for React Router navigation. Model and texture requests resolve under static asset paths. The frontend needs no credentials or mounted application volume.

## Back up and deploy

1. From the existing Compose deployment directory using the same project identity and environment, confirm the DB container still mounts the expected volume. Record the result and currently running revision.

   ```sh
   db_id=$(docker compose -f compose.production.yaml ps -q db)
   docker inspect --format '{{range .Mounts}}{{println .Name .Destination}}{{end}}' "$db_id"
   docker compose -f compose.production.yaml config --quiet
   ```

2. Schedule a maintenance window. Pause uploads and new executions and drain active runs. Create encrypted off-host backups of the database, including `agentix_checkpoints`, media, and the separately stored keys. Use a POSIX shell for binary redirects.

   On a prior release with Workspace runs, check for jobs still in flight:

   ```sh
   docker compose -f compose.production.yaml exec -T web python manage.py shell -c \
     "from orchestrator.models import WorkspaceRun; print(WorkspaceRun.objects.filter(status='running').count())"
   ```

   Wait for zero running jobs before replacing the worker. Pending approvals remain in PostgreSQL. A worker forced to exit after its grace period can leave a running row for operator reconciliation. Avoid requeuing it before checking durable side-effect receipts.

   ```sh
   umask 077
   docker compose -f compose.production.yaml exec -T db sh -c \
     'PGPASSWORD="$POSTGRES_PASSWORD" exec pg_dump -h 127.0.0.1 -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' \
     > agentix-v1-before.dump
   docker compose -f compose.production.yaml exec -T web tar -czf - -C /app/media . \
     > agentix-v1-media.tar.gz
   ```

   The `agentix_media` volume is private and shared by web and worker. The existing RAG upload path stores extracted chunks in PostgreSQL. It does not retain original upload bytes. If updating the legacy release without a media mount, record where existing persistent files live and back them up before replacing that container. An absent unused media directory needs no archive. Keep the signing and OAuth encryption keys recoverable. [PostgreSQL backup reference](https://www.postgresql.org/docs/17/backup-dump.html)
3. On the ARM64 host, confirm `uname -m` reports `aarch64`. Build the reviewed backend and frontend from the same revision. Deploy the backend first in the existing Compose application. The `migrate` service applies Django migrations and initializes checkpoints before `web` and `worker` start. Check its exit code and logs. Do not run a second manual migration while it is active.
4. Confirm the DB volume name, role access, and row counts match expectations. Then deploy the React Application, enable HTTPS, and verify both domains.

Before release, the Dockerfile checks can run from any Docker Buildx workstation:

```sh
docker buildx build --check --platform linux/arm64 -f Dockerfile .
docker buildx build --check --platform linux/arm64 deploy/postgres
docker buildx build --check --platform linux/arm64 agentix_frontend
```

Build checks do not execute the image. Complete the image builds and smoke tests on ARM64 before routing production traffic. [Docker multiplatform builds](https://docs.docker.com/build/building/multi-platform/)

## Verify after deployment

```sh
curl -fsS https://api-agentix.duckdns.org/healthz/
curl -fsS https://agentixx.duckdns.org/healthz
docker compose -f compose.production.yaml ps -a
docker compose -f compose.production.yaml exec -T web python manage.py showmigrations --plan
docker compose -f compose.production.yaml exec -T web python manage.py check --deploy
```

Check that frontend sign-in works and a nested React route reloads. Confirm CORS only permits expected origins. Open AI Workspace, verify the socket upgrades, and check the separate worker claims a disposable run. Refresh and confirm the saved conversation and ordered events return. Verify an office GLB loads, and that PostgreSQL, Redis, and the worker have no public port. Test Gmail consent and read access only with an authorized test account. Use existing test evidence before spending provider quota.

## Rollback and recovery

For an application rollback, stop new executions and canary the prior image with the current schema on a copy before switching Dokploy back to the prior revision. Image rollback alone cannot undo migrations. Preserve the original volume even if the new revision fails.

If schema rollback or corruption requires restoring data, provision an isolated recovery Compose project with new volumes and matching database role names. Start only `db` and restore the archive into its empty initialized application database. Keep the failed DB volume until reconciliation is complete.

```sh
# Run in the isolated recovery Compose directory, using its own project identity.
docker compose -f compose.production.yaml up -d --wait db
docker compose -f compose.production.yaml exec -T db sh -c \
  'PGPASSWORD="$POSTGRES_PASSWORD" exec pg_restore -h 127.0.0.1 -U "$POSTGRES_USER" --single-transaction --exit-on-error -d "$POSTGRES_DB"' \
  < agentix-v1-before.dump
```

If a media archive exists, build the recovery backend image first and restore files as the configured container user:

```sh
docker compose -f compose.production.yaml build web
docker compose -f compose.production.yaml run -T --rm --no-deps --entrypoint tar worker \
  -xzf - --no-same-owner -C /app/media < agentix-v1-media.tar.gz
```

Restore the environment and encryption keys from the secret store, run health and data checks, then switch routing after verifying the restored copy.

## Local development

Use a local PostgreSQL database with pgvector enabled and retain the existing local `.env` or configure it from [the backend example](../../.env.example). Start Redis, apply migrations and initialize checkpoints, then run Django ASGI and the worker in separate terminals from `agentix_backend`.

```sh
# Repository root
docker compose -f compose.local.yaml up -d redis
# From agentix_backend, with the existing Python environment active
python manage.py migrate
python manage.py setup_supervisor_checkpoints
python -m uvicorn config.asgi:application --host 127.0.0.1 --port 8000 --ws websockets-sansio --ws-max-size 8192
# Separate backend terminal with the same local environment
python manage.py run_workspace_worker
```

From `agentix_frontend`, run `npm ci` and `npm run dev`. With empty `VITE_API_BASE_URL` and `VITE_WS_BASE_URL`, set `AGENTIX_DEV_API_TARGET=http://127.0.0.1:8000` in the Vite terminal. Open [local Agentix](http://127.0.0.1:5173). For local Google OAuth, register a separate local callback and keep the backend and frontend URLs consistent with your local origins.

## Rehearsal results

- Docker Compose validation and native backend and PostgreSQL image builds passed. The backend build passed `pip check` and loaded the existing XGBoost artifacts. The ARM64 frontend image built and served health, SPA routes, and office assets under emulation. Backend and PostgreSQL ARM64 Dockerfile checks passed, and the production requirements resolved to 90 compatible ARM64 wheels.
- The disposable stack upgraded from orchestrator migration `0002`, preserved its test project, and started the web and worker after migration. The smoke verified JWT login and refresh, CORS, WebSocket heartbeat and reconnect replay, an independent worker handling an invalid-project run, and the saved transcript. A mocked Supervisor turn verified PostgreSQL checkpoint persistence across connections. Web and worker accessed the same media file.
- A PostgreSQL dump restored into a second disposable database and retained the test project, two transcript messages, and checkpoint schema. Local Django checks and Vite REST and WebSocket proxy checks passed. 33 frontend and 12 mocked OAuth tests passed. The Django deployment check reported the HSTS preload opt-in warning.
- Native ARM64 backend runtime, public Dokploy TLS and WebSocket routing, real Google consent, and the exact deployed database schema remain unverified. This rehearsal used local fixtures and zero live provider requests.
