suppressPackageStartupMessages({
  library(forecast)
  library(jsonlite)
})
payload <- fromJSON(paste(readLines(file("stdin")), collapse = "\n"))
values <- payload$values
frequency <- 24
end <- payload$training_end
training <- ts(values[max(1, end-1439):end], frequency = frequency)
fit <- auto.arima(training, seasonal = FALSE, max.p = 2, max.q = 2, max.d = 1,
                  stepwise = TRUE, approximation = TRUE)
positions <- payload$positions
predictions <- numeric(length(positions))
# Use one availability cutoff per delivery block, set by its earliest requested delivery.
groups <- split(seq_along(positions), (positions - 1) %/% 24)
for (indices in groups) {
  deliveries <- positions[indices]
  cutoff <- min(min(deliveries) - payload$gap, length(values))
  if (cutoff < end) stop("Prediction cutoff predates parameter estimation.")
  available <- ts(values[max(1, cutoff-1439):cutoff], frequency = frequency)
  updated <- Arima(available, model = fit)
  steps <- deliveries - cutoff
  predictions[indices] <- as.numeric(forecast(updated, h = max(steps))$mean[steps])
}
cat(toJSON(list(predictions = predictions, coefficients = as.list(coef(fit))), digits = 12))
