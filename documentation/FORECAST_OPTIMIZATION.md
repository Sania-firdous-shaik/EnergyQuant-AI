# Forecast optimization and explanations

## Timing and experiment scope

The hourly OPSD DE-LU archive is a retrospective research benchmark. Its final-period outcomes were inspected in earlier work, so the comparison is exploratory even though this run excludes its evaluation rows from parameter tuning, ensemble weighting, model recommendation, and interval calibration. Actual market observations become available under an assumed 24-hour delay. All non-calendar predictors use delayed observations available by the forecast decision time. The archive's load forecast has no issue-time history and is excluded. R ARIMA and the original baseline paths remain available in Forecasting Lab.

Eligible complete feature rows define chronological boundaries at 55%, 68%, and 80%. The implementation removes rows before each next window whose labels would not yet have been published by the next forecast decision. Each split and expanding fold uses UTC elapsed hours for the embargo, including when observations are missing. Future rows in the interface are forecasts made under the same feature rules. Reports include the exact UTC periods, snapshot identity, feature availability, seeds and library versions.

## Search, ensemble, and scoring

Each model evaluates the existing fixed configuration and a bounded, seed-controlled sample from explicit hyperparameter grids. The three expanding rolling origins sit entirely inside the development period. Their labels are separated from the corresponding training data by the availability embargo. Trial ranking minimizes mean rolling-origin MAE. The fitted models use a single estimator thread. The interface caps the run at 12 trials per model.

The ensemble finds nonnegative weights summing to one by minimizing absolute error on out-of-fold predictions from the tuned models, persistence and seasonal naive. It competes with each of those candidates on a dedicated model-selection window. The lowest selection-window MAE determines the recommendation. After selection, the separate calibration window supplies the 5th and 95th residual quantiles for each candidate's nominal 90% interval. Holdout coverage is measured empirically. Nominal coverage can differ from achieved coverage across regimes and seasons.

MASE divides MAE by the development-period error of the 168-hour seasonal baseline. Price directional accuracy compares the sign of each prediction and actual against the same delayed observed price. The model reports grouped MAE, RMSE, seasonal baseline MAE, coverage and row counts for Berlin hours, weekdays and seasons, plus realized low, typical and high outcomes. Realized regime thresholds are the development-period 20th and 80th percentiles. Realized regimes are retrospective diagnostics only.

## SHAP and interpretation

XGBoost and LightGBM use SHAP TreeExplainer with tree-path-dependent weighting, in the original prediction units. Ridge contributions are calculated exactly for the linear model using the fitted training means and scales. The intercept is the reference prediction, and each contribution is its standardized feature value multiplied by its fitted coefficient. The ensemble explanation is the weighted sum of the component explanations. Persistence and seasonal naive assign their full change from their development mean to the one lag they use. Predictions are checked against reference value plus all signed contributions. [SHAP TreeExplainer documentation](https://shap.readthedocs.io/en/stable/generated/shap.TreeExplainer.html)

The application explains up to 96 evenly spaced holdout deliveries per model. Global importance is mean absolute contribution across that sample. The summary plot shows signed contributions and within-feature input values. Choose a delivery to see its additive decomposition. The feature groups include historical price, demand, wind, solar, residual load and calendar when those predictors are available. Delayed renewable output and load can encode seasonality or common market conditions. Residual load overlaps with its demand and renewable components, so credit can be shared among correlated features. These explanations describe model behavior and cannot establish causation.

The existing JSON export includes the evaluation, training parameters and feature metadata. A matching Joblib file stores the fitted estimators and the interval offsets in the existing model volume. Load model files only from trusted local runs.

## Reproduction

Use Forecasting Lab and select **Optimize and explain**. The default frozen benchmark settings are lead 36 hours, seed 42 and six trials per model. The [benchmark script](../scripts/optimization_benchmark.py) can run all four targets and accept an existing price run to avoid scoring it again during browser verification. Use the [optimization notebook](../notebooks/04_rolling_optimization.ipynb) and [SHAP notebook](../notebooks/05_shap_forecasts.ipynb) for a separate synthetic demonstration.
