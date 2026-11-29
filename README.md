# EnergyQuant AI

EnergyQuant AI is a research workspace for the Germany–Luxembourg electricity market. It brings together data quality checks, time-series forecasting, explainable ML, simulated trading and risk, a source-cited market assistant, and reproducible reports.

## What you can do

- Explore hourly prices, demand, wind, solar and residual load in the market workspace. Review gaps, coverage and provenance before training.
- Compare seasonal naive, persistence, Ridge, XGBoost, LightGBM and ensembles. Tune models on rolling origins and inspect SHAP or linear contributions, prediction interval coverage and error slices.
- Simulate trading strategies and stress scenarios with explicit costs and exposure limits. Inspect backtest equity and risk estimates.
- Ask public market questions and inspect linked evidence. With Groq configured, the assistant can synthesize verified claims, fall back to excerpts or abstain. Signed-in users can save private datasets, references, conversations and reports.
- Run a research workflow that validates calculated claims and exports Markdown or PDF. Optional R diagnostics supplement the Python analyses.

## Workspace preview

![Market overview with synthetic demo observations](documentation/demo-overview.jpg)

[Forecasting Lab screenshot](documentation/demo-forecast.jpg) · [Market Assistant screenshot](documentation/demo-assistant.jpg)

## Architecture

```mermaid
flowchart LR
  UI[React · TypeScript · ECharts] --> API[FastAPI]
  API --> DB[(PostgreSQL · SQLite for local development)]
  DB --> Worker[Analysis dispatcher · job leases]
  Worker --> Models[scikit-learn · XGBoost · LightGBM · SHAP]
  Worker --> R[Optional R diagnostics]
  Worker --> Files[(Model artifacts)]
  API --> RAG[Scoped retrieval and claim verification]
  RAG --> Corpus[Public corpus and account-scoped references]
  RAG --> Vector[Optional Qdrant · public embeddings]
  RAG --> Groq[Optional Groq · public evidence]
```

## Run from a fresh checkout

Prerequisites are Git and Docker Compose v2. Run from the repository root after cloning.

```sh
cp .env.example .env
# Set JWT_SECRET in .env to the output of: openssl rand -hex 32
# Optional integrations can stay unset.
docker compose up --build
```

Open `http://127.0.0.1:8080`. Start in Data Explorer, run a forecast from Forecasting Lab, and use its completed result in Backtesting and Risk. Scenario Lab and Agent Workspace run independent jobs. The Market Assistant includes an offline retrieval path. The included synthetic demo uses a fixed seed and runs without provider keys.

For local Python development install Python 3.12, Node 22 and the native OpenMP runtime (`brew install libomp` on macOS or `sudo apt-get install libgomp1` on Debian/Ubuntu). From two shells at the repository root run:

```sh
python3.12 -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
(cd backend && ../.venv/bin/uvicorn app.main:app --reload)
```

```sh
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. The host backend defaults to local SQLite and Vite proxies `/api` to port 8000. For the existing PostgreSQL workflow, optional integrations and hosting configuration, see [Deployment](documentation/DEPLOYMENT.md).

Run local verification from the repository root after installing dependencies:

```sh
.venv/bin/python -m pip check
.venv/bin/ruff check backend scripts
(cd backend && ../.venv/bin/pytest -q)
(cd frontend && npm run typecheck && npm run build && npm audit)
.venv/bin/python scripts/run_demo.py --url http://127.0.0.1:8080
```

## Research results

The 15,336-hour OPSD DE–LU archive spans October 2018 through June 2020. The table reports a previous exploratory run on a previously inspected holdout. Model selection used validation MAE and rolling origins with a 36-hour lead and 24-hour observation delay.

| Target | Validation-selected model | Holdout MAE | Seasonal naive MAE | 90% interval coverage |
| --- | --- | ---: | ---: | ---: |
| Price (EUR/MWh) | LightGBM | 12.30 | 8.79 | 95.14% |
| Demand (MW) | Ensemble | 2,091.82 | 2,728.34 | 93.76% |
| Wind (MW) | XGBoost | 6,997.01 | 9,043.60 | 95.59% |
| Solar (MW) | Ensemble | 2,225.00 | 2,642.33 | 72.36% |

Seasonal naive had lower price MAE. Solar intervals covered fewer deliveries than their nominal 90% target. Historical publication vintages were unavailable, so the protocol uses a conservative observation delay. SHAP describes model associations. Trading metrics are from simulation. The [model evaluation](documentation/MODEL_EVALUATION.md) includes periods, configs, error slices and full measured results.

The recorded Market Assistant evaluation covered 32 answerable and 10 unanswerable prompts. It measured 100% Recall@4, 100% citation resolution, and 30/32 answerable prompts with the expected source and concepts in the response. All 10 unanswerable prompts triggered abstention. A manual review supported all 22 published claim and evidence pairs from the synthesized answers. Mean latency was 1.99 seconds and p95 was 5.20 seconds under the measured local configuration. Citation resolution and exact quote matching cover specific checks. The evaluation set is small and the drafting and semantic review steps share a provider model. See the [evaluation protocol and raw results](documentation/AI_EVALUATION.md).

## Data and reproducibility

The historical extracts were derived from Open Power System Data from primary ENTSO-E data. The early research sample also uses Open-Meteo reanalysis. Use the [benchmark](datasets/benchmark/README.md) and [sample](datasets/sample/README.md) reproduction instructions to restore local copies. See [data licenses and attribution](documentation/DATA_LICENSES.md) before redistribution. ENTSO-E live credential approval is pending. The archive, synthetic demo and offline assistant are independent of the live connector.

See [research notebooks](notebooks/README.md), the [data dictionary](documentation/DATA_DICTIONARY.md) and [development status](DEVELOPMENT_STATUS.md) for the evaluation boundaries and current verification status.

## License

The original project source code is available under the [MIT License](LICENSE).
Third-party datasets and dependencies are governed by their respective terms.
See [dataset licensing and attribution](documentation/DATA_LICENSES.md).

## Recruiter demo deployment

The separate [public demo configuration](documentation/DEPLOYMENT.md#read-only-recruiter-demo) serves all twelve pages with synthetic data and labelled, precomputed forecast, SHAP, trading, risk, scenario and workflow results. Visitors can explore the results and ask rate-limited, source-cited market questions. Training, accounts and uploads remain available in the full local research workspace.
