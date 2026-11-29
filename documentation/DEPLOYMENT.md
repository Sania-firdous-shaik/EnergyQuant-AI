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
