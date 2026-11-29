# Pre-release audit · November 29, 2026

## Release decision

The project is a candidate for a public research portfolio repository. Before the first push, review the exact staging diff, decide on a source-code license and enable repository secret protection where available. Use an explicitly named branch/ref for the first push. Public multi-user hosting still needs a production security and capacity pass.

## Findings

| Area | Finding and treatment |
| --- | --- |
| Git contents | The index is empty and no commit is reachable. The private tool refs are trees. A local, value-suppressed scan inspected publishable files and all 152 existing Git blobs for common credential formats, credential URLs and current non-placeholder local credential values. It found zero matches. No history or refs were changed. Keep a separate review of the staged diff before publishing. A pattern scan can miss unfamiliar secret formats and cannot attest to former remote clones. |
| Data and artifacts | Archived CSVs have incomplete field-level redistribution evidence. Git and Docker build contexts exclude the extracts, environment variants, local databases, key files, generated outputs, dependency trees, and model artifacts. Existing historical files stay available through the documented local bind mount. The clean checkout uses fixed-seed synthetic data. Review [data terms and attribution](DATA_LICENSES.md). |
| Dependencies | Initial npm advisory check found five affected packages. The frontend lockfile now reports zero advisories after updating React Router, Vite and ECharts. Python advisory findings affected the framework, auth, multipart, PDF, graph and image dependencies. Updated Python pins resolved against the optional vector stack. The final host audit checked 104 installed packages and returned zero advisories. These are point-in-time registry results. OS, Docker base image, service images and R package advisories need their own scan before hosting. |
| Authentication | The API uses scrypt password hashes, HS256 tokens with issuer and expiration validation, and rejects production startup with a missing or short signing secret. The browser stores eight-hour bearer tokens in local storage. Public hosting needs a reviewed session and revocation strategy, registration and login abuse controls, and a response plan for account recovery. |
| Authorization | Private datasets, runs, documents and conversation history enforce owner scoping. Tests cover private upload visibility and retrieval boundaries. Anonymous demo run links are bearer capabilities for that run. Use demo data for guest workflows and set a retention policy before publishing a hosted service. |
| CORS and credentials | Production accepts exact HTTPS origins or an empty list for same-origin serving. Production refuses SQLite and the local default PostgreSQL credential. Set provider secrets server-side and use a private TLS database connection. |
| Rate limits and resource bounds | The API caps requests at 240/minute for each peer seen by a process and returns `Retry-After`. Behind a proxy the visible peer depends on trusted proxy configuration. Set edge limits for login, uploads, assistant and analysis jobs, and cap body sizes at ingress. Analysis worker and lease controls bound active work. Shared throttling, per-tenant quotas, upload parser isolation and load tests remain hosting work. |
| RAG and external services | Groq and Qdrant process public evidence. Private uploaded excerpts remain in the application’s lexical retrieval path. ENTSO-E live approval is pending. Local archives and synthetic workflows are independent. The offline assistant produced a source-linked answer during browser verification. Previously measured generative results remain in the evaluation documentation. |
| Code and scope | Reviewed the API, storage and migrations, RAG, feature construction and modeling, risk and backtesting, R scripts, UI, notebooks, scripts and delivery configuration. Redis has no application caller and remains an opt-in infrastructure service. No frontend redesign or speculative code removal. Automated checks cover selected behaviors. A comprehensive third-party penetration test and cloud load test remain outside the verified scope. |

## Verification

- Clean demo backend test configuration with an isolated SQLite database and no archived CSVs. **52 tests passed**. Ruff and `pip check` also passed. The suite emitted 15 third-party deprecation warnings.
- Frontend typecheck and production build passed. The bundler emitted dependency module-directive warnings and produced the static bundle.
- All 12 routes rendered their named pages in the browser. Verified the working forecast result and a source-linked answer from the assistant. Captured [Overview](demo-overview.jpg), [Forecasting Lab](demo-forecast.jpg), and [Market Assistant](demo-assistant.jpg) using the synthetic guest workspace and public corpus.
- The isolated synthetic API demo completed EDA, seasonal-naive and XGBoost forecasts, backtest, and agent report. It scored 243 synthetic holdout rows and verified four report claims. The release audit adds no fresh evidence about market forecast performance.

- Rebuilt the existing `energyquant-verify` project using alternate loopback ports to avoid conflicts with another local project. PostgreSQL, Redis, Qdrant, backend and frontend all became healthy. Existing historical data remained available. The historical demo ran on the already inspected 243-row holdout and reproduced XGBoost MAE **12.5748 EUR/MWh**, seasonal-naive MAE **10.5095 EUR/MWh**, hypothetical net settlement **EUR 1,091.59**, and **four** validated claims. This was a smoke rerun of the fixed workflow.
- The rebuilt stack completed the low-wind scenario, R diagnostics, and Markdown, PDF, CSV and JSON exports. A live public assistant question returned Groq verified synthesis with one linked citation and 11 semantic retrieval hits. Its reported server duration was 2.72 seconds for that request. The fixed evaluation results are recorded separately.
- A single post-demo `docker stats` sample reported **505.4 MiB** backend, **28.33 MiB** PostgreSQL and **324 MiB** Qdrant. This snapshot does not measure peak training consumption or concurrent jobs.

## Hosting

[Deployment](DEPLOYMENT.md) gives the local verification setup and a controlled-demo cloud configuration with persistent model artifacts, managed PostgreSQL, and an optional R/vector build. Both Compose overlays passed configuration validation. The proposed sizing is a starting point for measurement. The application was verified locally. Cloud resource creation and publishing require separate authorization.
