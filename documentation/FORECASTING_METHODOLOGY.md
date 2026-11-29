# Forecasting methodology

For delivery time `t`, decision time is `t − lead`. The fixed experimental lead defaults to 36 hours. Target observations are assumed available 24 hours after delivery starts. This conservative proxy is applied to all targets and does not reconstruct historical publication vintages. The latest value, daily lag, past-week lag, trailing mean, standard deviation, min, max and exponential average use observations no newer than `t − lead − 24h`. The comparable hour one week ago is already available. Calendar encodings, national public holidays and cyclic hour are known in advance. Weather reanalysis is excluded.

Model fit, residual calibration and final test are chronological. Fit and calibration are embargoed by lead plus publication delay before their respective next splits. Tree models run three expanding validation folds within the fit segment with an availability gap. SARIMA estimates parameters on the initial fit segment and updates state only with observations available at each decision. Direct-lag models only extrapolate into the period where features can be computed from the supplied history.

MAE and RMSE use target units. WAPE is absolute error divided by absolute actual volume and is undefined for all-zero actuals. sMAPE uses twice the absolute error divided by the sum of the absolute prediction and actual. A jointly zero pair contributes zero. R² is omitted for constant targets, and directional accuracy compares movement against the delayed observation. The 5th and 95th residual quantiles from calibration form a nominal 90% empirical interval whose coverage can change with regime.

Synthetic scenarios can be inspected separately. The bundled data uses archived final values. Production evaluation needs auction-aligned cutoffs, archived revisions and forecast vintages.

The optional price-shock robustness check trains two models before an embargoed holdout. One adds an explicitly synthetic, sustained +80 EUR/MWh block to the original training rows. Both are evaluated on identical clean and independently stressed holdout windows. The result measures that specified perturbation and can expose a trade-off with clean accuracy.

R auto.ARIMA searches nonseasonal orders up to p=2, d=1, q=2 for a lightweight independent comparison. It reuses fitted coefficients and uses one conservative observation cutoff per 24-hour delivery block. The first requested delivery in that block sets the cutoff, so later deliveries in the block use older information than the fixed minimum lead.
