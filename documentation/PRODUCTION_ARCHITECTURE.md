# Data, evidence and job architecture

## Data engineering and forecasting

```mermaid
flowchart LR
  OPSD[Pinned OPSD release] --> Normalize[UTC and cadence checks]
  Import[SMARD, ENTSO-E or Open-Meteo import] --> Normalize
  Normalize --> Snapshot[Dataset snapshot and quality report]
  Snapshot --> Features[Delayed lag and calendar features]
  Features --> Fit[Fit and rolling-origin folds]
  Fit --> Calibrate[Calibration selection and intervals]
  Calibrate --> Holdout[Untouched final holdout]
```

## Knowledge and agents

```mermaid
flowchart LR
  Public[Public source summaries] --> Hybrid[TF-IDF and Qdrant RRF]
  Private[Account documents] --> Lexical[Account-scoped lexical retrieval]
  Lexical --> Hybrid
  Hybrid --> Evidence[Verified excerpts and source IDs]
  Evidence --> Draft[Groq drafts claims with span IDs]
  Draft --> Check[Validate IDs and numbers, then review entailment]
  Check --> Answer[Cited prose or abstention]
  Evidence --> Fallback[Local excerpts for private data or provider outages]
```

```mermaid
flowchart LR
  Supervisor --> DataQuality
  DataQuality --> Research
  Research --> EDA --> ForecastComparison --> Settlement --> Risk
  Risk --> Verification --> Report
```

## Storage and jobs

`datasets` owns immutable-by-default observations and quality metadata, with observations keyed by dataset, timestamp and field. `runs` references the dataset and carries a state, lease, attempt count, deduplication key and JSON event/result envelope. `documents` and `conversation_turns` are filtered by authenticated owner.

PostgreSQL is the durable job store. Dispatchers claim rows with SKIP LOCKED, check attempt ownership when reporting progress or writing a result, and retry an expired lease once. A cancellation prevents an in-flight result from being committed; a Python native estimator already executing can continue until its call returns. Redis remains available in Compose for integrations. The main app avoids managing two independent sources of job state. SQLite local mode uses the same conditional state changes with one backend process.

The frontend uses Docker DNS to resolve the backend service during API requests. All host ports in the local development stack bind to loopback. Hosted environments should expose only the public HTTPS frontend and API, and use private networking for PostgreSQL, Qdrant and Redis.
