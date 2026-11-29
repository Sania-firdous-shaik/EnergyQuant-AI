# Reproducible notebooks

Use the project Python environment with `jupyterlab`, `matplotlib` and `seaborn`. Start Jupyter from the repository root or the notebooks directory.

- [Market exploratory analysis](01_market_eda.ipynb) covers source quality, residual load and price relationships with an optional R diagnostic.
- [Forecasting and model comparison](02_forecasting.ipynb) evaluates price, demand, wind and solar using shared per-target holdouts.
- [Trading and risk](03_trading_risk.ipynb) runs the cash spread simulation, stress tests and an independent synthetic scenario.

The notebooks call the application modules directly. The results are computed when you run each notebook. For a notebook-free benchmark, use `scripts/benchmark_models.py`.

- [Rolling optimization](04_rolling_optimization.ipynb) runs the bounded search and validation-only ensemble, then saves a reusable artifact. It defaults to synthetic inputs to avoid repeatedly scoring the known historical holdout.
- [Forecast explanations](05_shap_forecasts.ipynb) reads that output and renders global importance, a SHAP summary and signed local contributions without refitting.
