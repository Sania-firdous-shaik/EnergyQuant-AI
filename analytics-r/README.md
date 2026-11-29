# R diagnostics

Install R and run `install.packages(c("forecast", "tseries", "jsonlite", "ggplot2"))`.
The EDA endpoint passes a validated series through stdin to a fixed script. The
script returns JSON diagnostics, decomposition, ARIMA forecasts and ggplot2
line coordinates. The host process applies a 90-second timeout.

Forecasting Lab can also select R auto.ARIMA. It fits parameters on the historical fit segment and re-filters only available observations at each evaluation decision.
