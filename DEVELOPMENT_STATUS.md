# Development status

## Pre-release audit · November 29, 2026

A fresh checkout defaults to 1,440 deterministic synthetic demo observations. Historic scalars and benchmark results below describe the earlier archived datasets. Their CSVs remain reproducible locally and are excluded from publication while field-level redistribution rights remain unconfirmed. ENTSO-E live approval is pending. See [data licensing](documentation/DATA_LICENSES.md).

The isolated backend suite passed 52 tests, Ruff passed, and `pip check` found no broken dependencies. Frontend type checking and the production build passed. Final npm and Python advisory checks reported zero findings in their respective scanned dependency sets. All 12 browser routes rendered. The synthetic demo completed EDA, forecasting, backtesting and the agent report, which verified four claims across 243 synthetic holdout rows. The browser assistant returned a link to source evidence.

The rebuilt `energyquant-verify` Compose project reported five healthy services and retained its existing historical sample. The fixed historical smoke demo reproduced 12.5748 EUR/MWh XGBoost MAE versus 10.5095 EUR/MWh seasonal-naive MAE across 243 deliveries. R diagnostics, scenario processing, all four export formats, and one live Groq response with a linked citation and Qdrant retrieval were verified. These checks do not establish fresh holdout results or hosted capacity.

The audit reviewed contents and Git objects without displaying credentials. No staged files or reachable commits existed at audit time. Prepare the first commit after reviewing its exact staging diff and choosing a source-code license. Hosted operation remains subject to ingress abuse controls, session review, image/R advisories and resource testing. See the [release audit](documentation/RELEASE_AUDIT.md) and [hosting configuration](documentation/DEPLOYMENT.md).

## Original implementation snapshot

| Phase | Main files | Implemented |
| --- | --- | --- |
| Foundation | `backend/app/main.py`, `backend/app/repositories/store.py`, `backend/alembic/`, `docker-compose.yml` | FastAPI, React, health/API documentation, SQLite and PostgreSQL schemas, migrations, bounded local job execution, auth and owner access. |
| Data engineering | `backend/app/pipelines/`, `datasets/sample/`, `scripts/build_sample.py` | Bundled 1,440 DE-LU hourly observations joined to weather reanalysis. Open-Meteo imports, ENTSO-E A44, SMARD download ingestion, CSV validation, snapshot merge and UTC quality reporting. |
| Statistics and forecasting | `backend/app/services/statistics.py`, `backend/app/forecasting/engine.py`, `analytics-r/` | Descriptive analyses, decomposition and serial dependence. Delayed features, chronological holdout, calibration intervals and model artifacts. Persistence, seasonal naive, LightGBM, XGBoost, SARIMA and optional R auto.ARIMA. |
| Trading and risk | `backend/app/trading/`, `backend/app/risk/` | Five configurable signals, hypothetical hourly settlement, benchmark, cost and threshold sensitivity, trade history, drawdown, historical tail risk and stress testing. |
| Workflows and evidence | `backend/app/agents/`, `backend/app/validation/` | LangGraph routes deterministic analytical tools, records events, supports optional approval, validates numeric evidence and renders Markdown. Optional Groq classification uses a strict intent schema. |
| Knowledge and scenarios | `backend/app/rag/`, `backend/app/services/knowledge.py`, `backend/app/services/scenarios.py` | Cited extractive assistant, account-scoped documents and history, optional Qdrant/FastEmbed, measured regression cases, synthetic shocks and explicit price augmentation comparison. |
| Frontend and delivery | `frontend/`, `.github/workflows/ci.yml`, `documentation/` | All twelve workspace routes, analytical charts and tables, async job status, CSV/Markdown exports, local startup and hosting documentation. |

## Measured historical workflow

The default XGBoost model had 12.5748 EUR/MWh holdout MAE and 15.7422 EUR/MWh RMSE. The same 243 delivery intervals produced 10.5095 EUR/MWh MAE and 13.7892 EUR/MWh RMSE with the seasonal naive model. The workflow report verified four structured numerical claims. Its default hypothetical spread simulation settled EUR 1,091.59 net on the limited holdout.

## Original snapshot limitations

- The bundled dataset ends February 2020. ENTSO-E token authorization and Groq live classification require provider credentials. Provider documentation and mocked connector or response fixtures cover the unavailable credential paths.
- Historical weather is reanalysis at one representative coordinate. Archived forecast vintages, publication revisions and auction-specific gate times are still needed for realistic market execution research. Source import support is narrower than the full ENTSO-E catalog.
- Storage normalizes observations and private documents. Run-specific outputs use typed request configurations and JSON result payloads. Additional fully normalized catalogs, a durable distributed queue, active job cancellation, crash recovery, refresh scheduling and per-tenant job quotas are pending.
- The assistant returns excerpts. Generative answer synthesis, independently labelled retrieval evaluation at scale and live monitoring of provider outputs are pending.
- The strategy product is a hypothetical cash spread. Historical bid/offer execution, collateral, imbalance and exposure across overlapping instruments are outside the simulator.
- Markdown and CSV exports are supported. Report PDF export and hosted Vercel/backend deployment are pending.

## Initial release verification

- `OMP_NUM_THREADS=1 ../.venv/bin/pytest -q` in `backend/` passed 23 tests, including real-data forecasts, held-out backtesting, private upload and assistant history, workflow approval and evidence export.
- `ruff check .`, `pip check`, `npm --prefix frontend run typecheck` and `npm --prefix frontend run build` passed. The Python test runner printed dependency deprecation warnings. Vite printed TanStack Query module-directive warnings and produced a split production bundle.
- `alembic upgrade head` reached revision `002_conversations` on SQLite. PostgreSQL, FastAPI and the frontend proxy started successfully with `docker compose up -d --wait`.
- `scripts/run_demo.py --url http://127.0.0.1:8080` passed through the Compose proxy using PostgreSQL and the CPU-only XGBoost image. Browser checks covered the overview, forecast training, strategy settlement, and report evidence. [Generated demo report](documentation/sample-analysis.md)
- The optional local Qdrant service and FastEmbed BGE model returned a validated Open-Meteo citation for the archive question. The Open-Meteo archive was fetched during sample creation.
- The optional R image returned ADF, KPSS, residual diagnostics, correlations, and 336 ggplot2 chart coordinates from the real price series.
- The Docker-proxied Open-Meteo forecast endpoint returned 168 hourly forecast intervals. The fixed evidence regression endpoint passed five numeric and five citation cases, retrieved the expected top source for all three answerable questions, and abstained on both unanswerable questions.
- The final R auto.ARIMA comparison completed on the same 243 held-out delivery intervals and produced 24 future estimates. Its holdout MAE was 18.0289 EUR/MWh. The earlier seasonal per-interval R approach exceeded the timeout. The final R comparison uses bounded nonseasonal orders and conservative 24-hour block cutoffs.

## Production-readiness follow-up

| Area | Changes | Main files |
| --- | --- | --- |
| Proxy and deployment | Docker DNS uses a five-second validity and explicitly forwards the original request URI. Frontend and Qdrant health checks were added. Existing project identity and persistent volumes were retained. | `frontend/nginx.conf`, `docker-compose.yml`, `scripts/check_proxy_recovery.sh` |
| Knowledge | Expanded the curated corpus to 13 source-grounded chunks. Added source sections and dates, reciprocal rank fusion, account-scoped document listing/removal, follow-up context, diagnostic scores and token-bounded Groq evidence composition. Private embeddings and uploaded text stay outside Groq and Qdrant. Public indexing refreshes automatically. | `backend/app/rag/`, `backend/app/services/knowledge.py`, `backend/app/validation/evaluation.py`, `documentation/knowledge/` |
| Data | Added a pinned 15,336-hour UTC snapshot for DE-LU, from 2018-10-01 through 2020-06-30. Fields with actual values include 15,332 prices, 15,316 loads, 15,336 wind and 15,331 solar. Archive load forecasts cover 14,448 timestamps and are excluded from fitted predictors because their issue times are unavailable. The original sample remains separate. | `datasets/benchmark/`, `scripts/build_benchmark.py`, `backend/app/pipelines/history.py` |
| Forecasting and R | Added moving average, linear, ridge and an equal-weight ensemble, solar as a target, delayed residual load and extra lags, calibration-only model recommendation, MASE and interval coverage. R diagnostics return ACF, PACF, decomposition, stationarity and residual tests, plus interval estimates. | `backend/app/forecasting/engine.py`, `analytics-r/analyse.R`, `scripts/benchmark_models.py` |
| Trading and risk | Added momentum, calendar-spread and volatility filters, optional local day-ahead gate enforcement, dated trade decisions, position concentration and sample counts. Added configurable synthetic shocks and untouched clean holdout comparison. | `backend/app/trading/backtest.py`, `backend/app/risk/metrics.py`, `backend/app/services/scenarios.py` |
| Workflow and queue | Added a compound LangGraph path for source research, exploratory analysis, model comparison, settlement and risk. PostgreSQL-backed job leases, deduplication, cancellation and one expired-lease retry replace volatile submission. | `backend/app/agents/workflow.py`, `backend/app/main.py`, migration `003_job_leases` |
| UI and exports | Added model comparison, forecast diagnostics, benchmark paging, evidence panels, private document controls, cancellation and real-run PDF, CSV, Markdown and JSON exports. | `frontend/src/`, `backend/app/services/reports.py`, `backend/tests/test_production.py` |
| Research reproducibility | Added measured model result JSON, three executable research notebooks, and pipeline, job and graph documentation. | `notebooks/`, `documentation/PRODUCTION_ARCHITECTURE.md`, `documentation/MODEL_EVALUATION.md` |

### Benchmark and validation findings

- Extended price benchmark on 3,005 holdout rows. Seasonal naive MAE 8.79 EUR/MWh, ridge 9.24, ridge/seasonal ensemble 7.92 and XGBoost 11.88. The calibration period selected ridge. The lower ensemble holdout error is reported without changing the recommendation. [All four targets and model scores](documentation/MODEL_EVALUATION.md)
- Live hybrid retrieval evaluation. Recall@4 1.00, MRR 1.00, expected source ranked first for 7 of 7 answerable cases, correct cited evidence or abstention for all 10 cases, zero false answers among 3 unanswerable cases. Mean warm retrieval latency for this run was approximately 84 ms. The original question retrieved merit-order evidence from SMARD and market flexibility evidence from ACER.
- The reference demo passed and reproduced four verified claims, 243 holdout intervals, and EUR 1,091.59 of hypothetical settlement P&L.

### Open limitations

- Live ENTSO-E requests require an API token. OPSD supplies a historical benchmark and lacks publication vintages, renewable forecast issue times, and current cross-border, fuel and carbon observations. The benchmark and no-vintage assumptions support retrospective research. Out-of-sample research remains hypothetical even with gate filtering.
- Private document retrieval is lexical so the contents stay on the local application. The generative RAG follow-up below replaces the earlier excerpt-ordering implementation for public evidence.
- PostgreSQL is the queue authority. Redis is healthy in Compose and is not required by current job execution. Leases bound result acceptance, and cancellation prevents result commit. An estimator in native code may finish its current call before the worker slot is available.
- The optimization and SHAP follow-up below extends the predeclared comparison suite. Archived forecast vintages and production-specific publication feeds remain open.
- Hosted deployment and external publishing were outside the authorized scope. Provider tier, resource and security settings still need validation in a chosen hosting environment.

### Final checks

- Backend Ruff, dependency checks and pytest passed. The last full suite ran 32 tests with zero failures. Earlier checks caught SQLite lease synchronization and a LangGraph node/state naming conflict, both fixed.
- Frontend TypeScript and Vite production build passed. The browser displayed the live Groq answer with the correct SMARD and ACER links. The provider's initial JSON-mode rejection was fixed and retested using the configured model.
- The existing `energyquant-verify` Compose project was rebuilt in place. PostgreSQL reached `003_job_leases`. Frontend, backend, PostgreSQL, Redis and Qdrant were healthy. The proxy test reserved the old backend address and verified recovery across `172.21.0.4` to `172.21.0.7` without frontend recreation. It also verified query-string forwarding.
- The final hybrid evidence suite measured Recall@4 and MRR of 1.00 with a mean warm retrieval time of 102.9 ms. The fixed suite covers seven answerable and three unanswerable questions. The original failed question returned two Groq-selected public evidence excerpts in the browser.
- The R application endpoint processed 2,000 contiguous benchmark observations, returning 49 ACF values including lag zero, 48 PACF values and 24 forecast estimates with 80% and 95% bounds. All three notebook code paths ran successfully with the optional plotting libraries.
- The compound LangGraph run compared seven models, linked two public sources and verified ten numerical claims. It produced EUR 5,112.51 of hypothetical net P&L, 9.57% drawdown, EUR 192.64 empirical 95% daily VaR and EUR 390.96 expected shortfall over 127 observed days. PDF, CSV, Markdown and JSON exports were exercised.
- No external deployment or paid infrastructure was created. Data and reports were generated locally, and existing account, dataset and workflow records remained in the original PostgreSQL volume.
- Qdrant reported a green 384-dimensional cosine collection with 13 points. The final three-page PDF was downloaded from the deployed API and visually checked after rendering all pages.

## Generative RAG follow-up

- The Market Assistant now drafts natural-language claims with Groq using stable, server-numbered evidence spans. It checks span membership and numeric tokens locally, then uses a separate Groq review to test entailment and coverage of the question. It publishes only supported claims when the surviving set answers the question. Inline links use original source URLs selected by the server. Rejected or insufficient evidence leads to abstention. Provider failures use clearly labelled extractive fallback, with bounded retries and a shared cooldown for rate-limit responses.
- Signed-in follow-ups use account and dataset history. The browser carries the preceding question for guests. Past questions provide context only. Private document excerpts and follow-up context that originated from private evidence stay in local lexical retrieval. Untrusted source text is isolated as data, common instruction overrides are screened, and neither provider call can use tools.
- The final live Groq/Qdrant evaluation ran 32 answerable and 10 unanswerable questions through the local proxy. Recall@4 and MRR were both **1.00**. **30/32** answerable cases cited the labelled source section and contained the expected concepts. **10/10** unanswerable cases abstained. All printed citation markers resolved to returned source URLs.
- Across the 32 answerable cases, **18** produced verified synthesis, **12** used extractive fallback and **2** abstained. Exact-span groundedness was **22/22** among published synthesized claims. Manual inspection of those same 22 claim/span pairs also found all 22 supported. This is a bounded corpus audit. The deployed reviewer uses the same configured Groq model in a separate call.
- Mean server retrieval latency was **201 ms**. End-to-end HTTP latency averaged **1.99 s**, with **5.20 s p95**, excluding client pacing. The run includes cold-start and fallback behavior. [Raw evaluation cases, answers and evidence](documentation/rag-evaluation-results.json)
- Ruff, the Python dependency check, **42 pytest tests**, frontend TypeScript checks, and the Vite production build passed. The existing Compose project was rebuilt in place and all five services were healthy at Alembic revision `003_job_leases`. No schema migration, external deployment, or ENTSO-E credential was needed.
- Browser verification confirmed live synthesized prose with clickable SMARD and ACER citations, then asked “And what if demand is also low?” The follow-up used the prior context and cited ACER.

## Forecast optimization and explainable AI

- Forecasting Lab includes **Optimize and explain** for price, demand, wind and solar. It runs a seeded bounded search for XGBoost, LightGBM and Ridge, using three expanding rolling origins and a UTC availability embargo. It learns ensemble weights from out-of-fold predictions, recommends from a separate validation window, and calibrates residual intervals on a third pre-holdout window. The original baseline and R paths remain available.
- SHAP TreeExplainer and exact linear Ridge attributions drive global importance, grouped feature effects, SHAP scatter summaries, and individual signed contribution charts. The model explains up to 96 evenly spaced holdout deliveries per candidate. Each explanation passes an additivity check. Grouped errors show sample counts, MAE, RMSE, baseline error and coverage by local hour, weekday, season and realized market regime.
- One exploratory pass used the existing 15,336-hour OPSD snapshot, six trials per estimator, a 36-hour lead and seed 42. Seasonal naive beat the validation-selected price model on holdout MAE, **8.79 vs 12.30 EUR/MWh**. The validation-selected models beat seasonal naive for demand **2,091.82 vs 2,728.34 MW**, wind **6,997.01 vs 9,043.60 MW**, and solar **2,225.00 vs 2,642.33 MW**. Solar interval coverage was **72.36%**, below the nominal 90%. The recommendations were not revised using the holdout. [Measured model report](documentation/MODEL_EVALUATION.md)
- Fitted model artifacts and reproducibility metadata were saved in the existing model volume and run records. The JSON reports include candidate configurations, selection and calibration periods, SHAP values, and data provenance. Both new notebooks ran with the synthetic demonstration. [Optimization and SHAP methods](documentation/FORECAST_OPTIMIZATION.md)
- Backend linting, dependency checks, all **49 tests**, frontend TypeScript and Vite build passed. The rebuilt `energyquant-verify` Compose stack is healthy at Alembic revision `003_job_leases`. Browser checks submitted the price optimization once, displayed its validation-only recommendation, switched the error grouping to market regime, changed the explained model to Ridge, and selected a different holdout delivery. All seven rendered charts had a nonzero canvas.
- No fresh untouched evaluation period was available. Training respects assumed observation availability, and SHAP measures predictive associations, with shared credit among correlated features. A newly frozen period and market publication vintages are needed to assess prospective performance. ENTSO-E approval was unnecessary for this work.
