# Interview preparation

**Where can leakage enter?** A row can contain a valid delivery timestamp and still be published after the decision. Features use a configurable fixed lead and a conservative delay. Weather reanalysis is excluded from model features. The final holdout is separated from fit and interval calibration with embargoes.

**Why compare with seasonal naive?** Delivery price and power demand have calendar seasonality. A fixed previous-week reference is a simple observable benchmark to beat on identical holdout records.

**Why not MAPE?** Negative and zero prices are valid. MAPE divides by the actual and becomes unstable. MAE and RMSE are reported in the original units with WAPE and sMAPE as supplementary metrics.

**How do you handle daylight saving?** Persist absolute UTC timestamps. A fall-back hour with two explicit offsets becomes two distinct deliveries. Calendar features are derived after conversion into German local time.

**How is strategy P&L tied to electricity units?** Each hypothetical hourly settlement multiplies the delivery price spread in EUR/MWh by a signed MWh quantity, then deducts per-MWh friction.

**How does the assistant avoid invented results?** SQL and deterministic analytical tools calculate facts. Optional language-model output is limited to a routing enum. Validated reports render directly from linked numerical evidence, and the market assistant returns excerpts and source references.

**What should change for larger deployments?** Persist jobs in a durable queue, add object-backed artifacts, tenant quotas and historical as-of versioning. A multiworker deployment requires shared queue coordination and recovery.
