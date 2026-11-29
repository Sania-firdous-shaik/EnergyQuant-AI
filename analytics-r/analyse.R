suppressPackageStartupMessages({
  library(forecast)
  library(tseries)
  library(jsonlite)
  library(ggplot2)
})
input <- read.csv(file("stdin"))
values <- ts(input[[2]], frequency = 24)
fit <- auto.arima(values, seasonal = TRUE, stepwise = TRUE, approximation = TRUE)
projection <- forecast(fit, h = 24, level = c(80, 95))
decomposition <- stl(values, s.window = "periodic")
plot <- ggplot(input, aes(x = seq_len(nrow(input)), y = .data[[names(input)[2]]])) +
  geom_line(colour = "#236867") + labs(x = "Delivery interval", y = names(input)[2])
plot_data <- ggplot_build(plot)$data[[1]][c("x", "y")]
result <- list(
  adf_p_value = suppressWarnings(adf.test(values)$p.value),
  kpss_p_value = suppressWarnings(kpss.test(values)$p.value),
  residual_ljung_box_p_value = Box.test(residuals(fit), lag = 24, type = "Ljung-Box",
                                       fitdf = min(length(coef(fit)), 23))$p.value,
  aic = AIC(fit),
  correlations = as.data.frame(suppressWarnings(cor(input[-1], use = "pairwise.complete.obs"))),
  summary = as.list(summary(as.numeric(values))),
  acf = as.numeric(acf(values, lag.max = 48, plot = FALSE)$acf),
  pacf = as.numeric(pacf(values, lag.max = 48, plot = FALSE)$acf),
  decomposition = as.data.frame(tail(decomposition$time.series, 336)),
  arima_forecast = data.frame(horizon = seq_len(24), estimate = as.numeric(projection$mean),
                              lower_80 = projection$lower[, 1], upper_80 = projection$upper[, 1],
                              lower_95 = projection$lower[, 2], upper_95 = projection$upper[, 2]),
  residual_summary = as.list(summary(as.numeric(residuals(fit)))) ,
  seasonal = as.numeric(tail(decomposition$time.series[, "seasonal"], 168)),
  plot_data = tail(plot_data, 336)
)
cat(toJSON(result, auto_unbox = TRUE, digits = 8))
