# Model evaluation

The 2020-10-06 OPSD release provides 15,336 DE-LU hourly rows. The experiment used the extended lag, calendar and delayed residual-load features with a 36-hour lead and a 24-hour observation delay. The holdout is the last 20% of rows eligible for each target. Model eligibility is identical within each target. Missing observations and inactive lags result in different holdout counts across targets.

| Target | Holdout intervals | Calibration recommendation | Recommended MAE | Seasonal naive MAE |
| --- | ---: | --- | ---: | ---: |
| Price (EUR/MWh) | 3,005 | Ridge | 9.24 | 8.79 |
| Demand (MW) | 2,983 | LightGBM | 2,486.04 | 2,728.21 |
| Wind (MW) | 3,018 | Ridge | 7,307.84 | 9,038.96 |
| Solar (MW) | 3,017 | LightGBM | 2,193.49 | 2,643.93 |

The fixed equal-weight ridge/seasonal ensemble had the lowest observed price holdout MAE at 7.92 EUR/MWh. Its calibration MAE was 9.58 versus 9.47 for ridge, so the recommendation remains ridge. On the same holdout XGBoost scored 11.88 EUR/MWh. Model and regime shifts are plausible explanations given the calibration/holdout ranking reversal. This experiment compares predefined models and cannot establish whether changing tree settings would improve future performance.

[Full measured results](benchmark-results.json) include calibration MAE, holdout bounds, MASE, empirical interval coverage and all candidate scores. Reproduce with `.venv/bin/python scripts/benchmark_models.py datasets/benchmark/opsd-de-lu.csv --extended`.

## Optimized and explainable forecast pass

This is a new protocol applied once per target to the previously inspected OPSD holdout. Its scores are exploratory. The six trials per estimator used seed 42, three rolling origins, a 36-hour lead, and a 24-hour observation delay. Forecasting used the expanded delayed drivers. Missing-feature eligibility differs slightly by target and from the earlier experiment. All rows within each target comparison share an identical holdout. The last delivery is 2020-06-30 23:00 UTC for all four targets.

| Target | Holdout deliveries | Validation-selected model | Selection MAE | Holdout MAE | Holdout RMSE | Holdout MASE | 90% interval coverage | Persistence MAE | Seasonal naive MAE |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Price (EUR/MWh) | 3,005 | LightGBM | 8.08 | 12.30 | 16.74 | 1.069 | 95.14% | 13.31 | 8.79 |
| Demand (MW) | 2,982 | Ensemble | 1,989.63 | 2,091.82 | 2,843.38 | 0.794 | 93.76% | 12,553.97 | 2,728.34 |
| Wind (MW) | 3,018 | XGBoost | 8,247.84 | 6,997.01 | 8,861.19 | 0.733 | 95.59% | 9,281.28 | 9,043.60 |
| Solar (MW) | 3,017 | Ensemble | 1,037.59 | 2,225.00 | 3,845.35 | 1.304 | 72.36% | 14,318.18 | 2,642.33 |

Seasonal naive led the price holdout on MAE and directional accuracy. Its price direction score was 80.90%, versus 64.29% for selected LightGBM. Ridge had lower price RMSE than the seasonal baseline, at 14.05 EUR/MWh, but higher MAE at 9.52 EUR/MWh. The wind holdout MAE was lowest for LightGBM at 6,863.81 MW, and the solar holdout MAE was lowest for XGBoost at 2,125.09 MW. Those holdout rankings leave the validation-based recommendations unchanged.

The price model's 95.14% overall interval coverage masked poor coverage in its high-realized-price group, at 23.81% across 21 deliveries. Solar coverage fell below the nominal interval level overall. These observations are useful diagnostics, and they motivate testing the pipeline on a newly frozen period before making a deployment decision.

Price rolling-origin MAE fell from 7.52 to 6.28 for XGBoost, 7.14 to 6.15 for LightGBM, and 7.95 to 7.63 for Ridge relative to their fixed starting configurations. That development-period result did not translate to beating the seasonal price benchmark on holdout MAE. For demand LightGBM, the fixed starting configuration remained the best candidate on the rolling-origin folds.

Among 96 sampled price deliveries, selected LightGBM's largest mean absolute grouped contributions were delayed historical prices at 8.75 EUR/MWh and calendar variables at 2.42 EUR/MWh. The delayed demand and solar groups had zero contribution on this sample. These are model associations and can differ across models, run windows and deliveries.

[Complete measured optimization results](optimization-results.json) contain per-model scores, parameter trials, blend weights, UTC intervals, group diagnostics, feature metadata and attribution summaries. [Methodology and reproduction](FORECAST_OPTIMIZATION.md)
