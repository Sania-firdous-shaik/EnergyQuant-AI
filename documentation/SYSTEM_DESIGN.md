# System design

FastAPI validates request schemas and uses SQLAlchemy for atomic dataset commits. Observations are keyed by dataset version, delivery timestamp and variable. Raw uploads are parsed in memory with an 8 MB cap. Dataset snapshots reconstruct a regular UTC grid on read. SQLite supports standalone exploration and PostgreSQL is the Compose default. Alembic creates the same storage schema on either engine.

Model training and simulations use two local worker threads with a bounded queue. Clients poll a run record for status and events. Run configuration and output are stored in a relational run envelope with JSON fields. Fitted models use local joblib files keyed by run ID. Keep joblib artifacts private and trusted.

The live archive connectors use explicit provider URLs and three timeout-bounded attempts. Requests are cached for up to an hour by parameters. Imports create dataset snapshots. Repeated imports are separate snapshots, so revision history remains available. Provider-derived time windows, freshness and quality checks are displayed by dataset.

The application is designed for a single analytical backend process. A durable queue, worker recovery after restart, job cancellation, quotas and object storage are needed before deploying as a multi-tenant training service.

The dataset merge endpoint combines equal-cadence snapshots by UTC timestamps and field names. It records both source version IDs and rejects conflicting overlap values. This supports incremental refreshes and attaching corresponding weather without modifying earlier runs.
