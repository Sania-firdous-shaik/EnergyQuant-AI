# Deployment

## Local Compose demo

Copy `.env.example` to `.env`. Set a stable JWT secret generated with `openssl rand -hex 32` if you want sessions to survive restarts. Start Docker Desktop and run `docker compose up --build`. Open `http://127.0.0.1:8080`. The frontend proxies to FastAPI, which applies Alembic migrations and seeds deterministic synthetic observations when no historical sample exists. PostgreSQL and model artifacts use named volumes.

For local historical research, reproduce both extracts using the [sample](../datasets/sample/README.md) and [benchmark](../datasets/benchmark/README.md) instructions. Then run:

```sh
docker compose -f docker-compose.yml -f docker-compose.historical.yml up --build
```

Select the imported historical dataset in the workspace. Existing datasets retain their IDs and contents. Host development loads the extracts from the local `datasets` directory at startup. ENTSO-E API approval is unrelated to the archived CSV workflow.

- Optional R diagnostics are enabled with `INSTALL_R=true` before building.
- Optional public vector retrieval uses `INSTALL_VECTOR=true COMPOSE_QDRANT_URL=http://qdrant:6333 docker compose --profile infra up --build`. For host development install `backend/requirements-vector.txt` and set `QDRANT_URL`. FastEmbed downloads its first model on demand.
- Groq synthesis needs `GROQ_API_KEY` and `GROQ_MODEL`. Offline retrieval works with both unset.
- If occupied, override backend and frontend host ports with `BACKEND_PORT` and `FRONTEND_PORT`. Defaults are 8000 and 8080. Changing `POSTGRES_PASSWORD` for a new local project also requires a matching `COMPOSE_DATABASE_URL`. Existing volume credentials require a deliberate database change.

## Hosted configuration for a controlled demo

Use a free static frontend with SPA fallback to `/index.html`, a paid always-on Docker web service, a persistent model disk, and managed PostgreSQL. For example, Render static hosting with its Docker Web Service and managed Postgres supports this layout. Configure the frontend build root as `frontend`, the build command as `npm ci && npm run build`, and the publish directory as `dist`. Set `VITE_API_URL` to the HTTPS API origin at build time. Frontend environment variables are public.

Build the backend from the repository root using `backend/Dockerfile`. The container uses the platform's `PORT` and runs Alembic before starting Uvicorn. Set the health check to `/api/health`. Configure these backend values using the provider’s environment panel:

```dotenv
APP_ENV=production
CORS_ORIGINS=https://your-frontend.example
MODEL_DIRECTORY=/model-runs
FASTEMBED_CACHE_PATH=/model-runs/embeddings
ANALYSIS_WORKERS=1
ANALYSIS_LEASE_SECONDS=240
OMP_NUM_THREADS=1
OPENBLAS_NUM_THREADS=1
```

Supply `JWT_SECRET` as a stable random 32-byte value encoded as hex. Set `DATABASE_URL` to the private database URL using the `postgresql+psycopg://` scheme and TLS as required by the provider. Store both as secrets. Use a paid persistent disk mounted at `/model-runs` and back up the database and model disk. Use one backend instance and one Uvicorn process initially. PostgreSQL persists queue state and job leases. The analysis runner is inside the backend process and Redis is optional.

Start capacity testing at 2 vCPU and 4 GiB with one training job, `INSTALL_R=true` for R, and vector embeddings disabled. Enable `INSTALL_VECTOR=true` and set a private authenticated `QDRANT_URL` only after checking memory and startup with the embedding cache. Render’s Pro web service lists $85/month for compute before database, disk, and optional integrations. For a lower bill, the [DigitalOcean Basic 2 vCPU / 4 GiB VM](https://www.digitalocean.com/pricing/droplets) lists $24/month before backups. Run the same Docker services with one worker, a TLS reverse proxy and PostgreSQL on the private Compose network. Plan operator-managed backups and minimize competing processes on a shared CPU tier. Free web instances on Render sleep, have ephemeral disks, and cannot attach persistent storage. Free Postgres expires after 30 days. These constraints make a full training and R deployment unsuitable for that free tier. See [Render pricing](https://render.com/pricing), [free instance behavior](https://render.com/docs/free) and [persistent disks](https://render.com/docs/disks).

### Single-VM Compose option

Set `POSTGRES_PASSWORD`, `COMPOSE_DATABASE_URL`, and `JWT_SECRET` in a host secret file outside the repository, with access limited to the deployment operator. The DSN uses the `postgres` service hostname and the password initialized for the database. Percent-encode reserved URL characters in the DSN. Set `ANALYSIS_WORKERS=1` explicitly when copying the local environment template. Start with the deployment-specific configuration:

```sh
docker compose --env-file /path/to/energyquant-host.env \
  -f docker-compose.yml -f docker-compose.hosted.yml config --quiet
docker compose --env-file /path/to/energyquant-host.env \
  -f docker-compose.yml -f docker-compose.hosted.yml up -d --build
```

The override requires a current Compose v2 release with `!reset` support. It removes direct host port bindings for PostgreSQL and FastAPI and keeps the frontend on loopback. Configure an HTTPS reverse proxy on the VM to forward to `127.0.0.1:8080`. The browser and API share an origin, so `CORS_ORIGINS` can be empty. Keep the optional infrastructure profile off unless the services have private, authenticated access.

Keep the public ingress behind an access gate for the controlled trial. Configure edge limits for authentication, uploads, analysis submission and the assistant. Cap request bodies at the proxy, prevent direct traffic around it, and verify client identity and forwarded headers. The API's limiter is per process and per visible peer. Test restart recovery, database backup restore and workload memory under the selected host before expanding access. No cloud resources were created for this audit.

## Read-only recruiter demo

The separate public API serves a committed, compressed fixture with 1,440 synthetic hourly observations, an optimized price forecast with locally computed SHAP values, a backtest and risk report, a low-wind scenario, and an agent research report. The UI labels these results as precomputed. Filters, charts, explanation selection and report downloads remain interactive. Rebuild the fixtures locally with `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 .venv/bin/python scripts/build_public_demo.py` from the repository root. This runs the full research pipeline offline.

### Run locally

```sh
docker build -f deployment/demo/Dockerfile -t energyquant-public-demo .
docker run --rm --memory=512m --cpus=0.1 -p 127.0.0.1:18200:8000 \
  -e DEMO_ORIGINS=http://localhost:18201 energyquant-public-demo
```

In another shell:

```sh
cd frontend
npm ci
VITE_PUBLIC_DEMO=true VITE_API_URL=http://localhost:18200 npm run dev -- --port 18201
```

Open `http://localhost:18201`. In Forecasting Lab, select the completed optimization result under Saved analyses. Open the completed backtest from Risk Analytics to inspect risk. The assistant uses public excerpts when Groq is unavailable.

### Vercel and Render

1. For an eligible personal, noncommercial portfolio, configure Vercel Hobby with root directory `frontend`, Vite preset, build command `npm run build` and output `dist`. The existing `frontend/vercel.json` handles the twelve direct route URLs.
2. On Render, after approval, use the repository root and the included `render.yaml` Blueprint, or create a Free Docker Web Service using `deployment/demo/Dockerfile`. Set health check to `/api/health`. The image honors Render's `PORT`.
3. In Vercel set `VITE_PUBLIC_DEMO=true` and `VITE_API_URL=https://YOUR-SERVICE.onrender.com` with no trailing slash. In Render set `DEMO_ORIGINS=https://YOUR-PROJECT.vercel.app` with no trailing slash. Add preview origins explicitly only if needed.
4. In **Render only**, set `GROQ_API_KEY` to the provider key, `GROQ_MODEL` to an enabled chat model supporting JSON mode, and `DEMO_ASSISTANT_PER_MINUTE=12` (allowed range 1–30). Set `RAG_MAX_TOKENS=512` to limit each model response. Never use a `VITE_` prefix for a credential. The app runs without Groq credentials and serves cited extracts. The public demo never needs `DATABASE_URL`, `JWT_SECRET`, ENTSO-E credentials, R, Redis or Qdrant.
5. Verify the production origin, a cold-start visit, a live cited question, fallback, and rate-limit behavior before sharing the URL. If the provider permits, restrict trusted proxy headers to the ingress network. A shared peer address can make the per-peer limit apply to many visitors.

The API permits the read-only research endpoints and the JSON assistant. The assistant caps the body at 4 KiB and each question at 500 characters, admits one request at a time, allows three per visible peer per minute, and shares a process budget of 12 per minute by default and 100 per rolling day. The existing verifier can issue multiple provider calls per accepted question. Limits reset when the process restarts. Configure a provider-side quota for an account-wide ceiling and edge throttling before sharing widely. CORS constrains browser access; direct clients are subject to server-side restrictions and quotas.

### Free-tier feasibility

[Vercel Hobby](https://vercel.com/docs/plans/hobby) is appropriate for eligible personal, noncommercial static hosting. [Render Free](https://render.com/docs/free) has idle suspension, ephemeral files, monthly usage limits and a wake-up that can take about a minute. The local container startup measures application startup after image acquisition. Host wake-up and network latency are separate. Review usage and spend controls before activation.

[Neon](https://neon.com/pricing) offers a free PostgreSQL option with scale-to-zero for low usage. [Supabase Free](https://supabase.com/pricing) offers PostgreSQL and pauses projects after sustained inactivity. Both would add an external dependency and a credential. This demo has no accounts, uploads or durable writes and uses immutable artifacts, so neither is required. The separate full deployment retains PostgreSQL, model storage and the optional services.

### Local verification and resource measurements

The final Linux amd64 image on Docker Desktop occupied **256,972,103 bytes (245.1 MiB)** according to Docker image inspect. With a **512 MiB** memory cap and **0.1 CPU**, three starts from the local image reached HTTP health in **15.52, 14.93 and 14.98 seconds**. Docker reported **41.50 MiB** at idle and **51.71 MiB** after sequential market, forecast, PDF, backtest, scenario, workflow and assistant requests. The container cgroup recorded a **59.84 MiB** peak during that run. The live public question returned Groq verified synthesis with one linked citation.

All twelve routes rendered in the local browser, including the labelled SHAP summary. Both frontend production builds and Ruff passed. The backend suite passed 54 tests. The observed footprint fits Render Free's advertised memory cap for this workload. Concurrent load, actual Render wake-up behavior and the hosted origin configuration remain unverified.
