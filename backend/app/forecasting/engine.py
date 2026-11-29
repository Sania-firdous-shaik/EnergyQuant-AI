"""Fixed-lead evaluation with delayed observations and chronological calibration."""

import holidays
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import TimeSeriesSplit

TARGETS = ("price", "demand", "wind", "solar")
MODELS = ("persistence", "seasonal_naive", "xgboost", "lightgbm", "sarima", "r_arima", "moving_average", "linear", "ridge", "ensemble")


def features(frame, target, lead, *, extended=False):
    local = frame.index.tz_convert("Europe/Berlin")
    series = frame[target]
    observed = series.shift(lead + 24)
    result = pd.DataFrame(index=series.index)
    result["available_last"] = observed
    result["weekly_hour"] = series.shift(168)
    result["prior_day"] = observed.shift(24)
    result["previous_week"] = observed.shift(168)
    result["hour_sin"] = np.sin(local.hour * 2 * np.pi / 24)
    result["hour_cos"] = np.cos(local.hour * 2 * np.pi / 24)
    result["weekday"] = local.dayofweek
    result["month"] = local.month
    german = holidays.country_holidays("DE", years=local.year.unique())
    result["holiday"] = [int(value in german) for value in local.date]
    rolling = observed.rolling(24)
    for name in ("mean", "std", "min", "max"):
        result[f"rolling_{name}"] = rolling.agg(name)
    result["ewm"] = observed.ewm(span=24, min_periods=24).mean()
    if extended:
        result["available_lag_1"] = observed.shift(1)
        result["available_lag_48"] = observed.shift(48)
        result["weekend"] = (local.dayofweek >= 5).astype(int)
        result["weekday_sin"] = np.sin(local.dayofweek * 2 * np.pi / 7)
        result["weekday_cos"] = np.cos(local.dayofweek * 2 * np.pi / 7)
        if {"demand", "wind", "solar"} <= set(frame):
            residual = frame.demand - frame.wind - frame.solar
            result["available_residual_load"] = residual.shift(lead + 24)
    return result


def metrics(actual, predicted, reference):
    err = actual - predicted
    denom = abs(actual) + abs(predicted)
    return {
        "mae": float(abs(err).mean()),
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "wape": float(abs(err).sum() / abs(actual).sum()) if abs(actual).sum() else None,
        "smape": float(np.divide(2 * abs(err), denom, out=np.zeros(len(err)), where=denom != 0).mean()),
        "r2": float(r2_score(actual, predicted)) if len(actual) > 1 and np.ptp(actual) else None,
        "directional_accuracy": float((np.sign(actual - reference) == np.sign(predicted - reference)).mean()),
    }


def model_instance(name, trees):
    if name == "linear":
        return make_pipeline(StandardScaler(), LinearRegression())
    if name in ("ridge", "ensemble"):
        return make_pipeline(StandardScaler(), Ridge(alpha=10))
    if name == "xgboost":
        from xgboost import XGBRegressor
        return XGBRegressor(n_estimators=trees, max_depth=4, random_state=42, n_jobs=1)
    if name == "lightgbm":
        from lightgbm import LGBMRegressor
        return LGBMRegressor(n_estimators=trees, max_depth=4, random_state=42, n_jobs=1, verbosity=-1)
    return None


def run(frame, target="price", model="xgboost", lead=36, trees=100, horizon=24, extended=False):
    if target not in TARGETS or target not in frame or model not in MODELS:
        raise ValueError("Choose an available target and supported model.")
    if len(frame) < 720 or frame.index[1] - frame.index[0] != pd.Timedelta(hours=1):
        raise ValueError("Forecasting requires at least 720 hourly delivery intervals.")
    x_all = features(frame, target, lead, extended=extended)
    aligned = x_all.join(frame[target].rename("actual")).dropna()
    if len(aligned) < 500:
        raise ValueError("The target has too few complete feature rows.")
    x, y = aligned.drop(columns="actual"), aligned.actual
    gap = lead + 24
    first, second = int(.60 * len(y)), int(.80 * len(y))
    fit_x, fit_y = x.iloc[:first-gap], y.iloc[:first-gap]
    x_validation, y_validation = x.iloc[first:second-gap], y.iloc[first:second-gap]
    test_x, test_y = x.iloc[second:], y.iloc[second:]
    if len(y_validation) < 24:
        raise ValueError("Too little calibration data after the availability embargo.")
    estimator = model_instance(model, trees)
    column = {"persistence": "available_last", "moving_average": "rolling_mean"}.get(model, "weekly_hour")
    importance = {}
    walk_forward = []
    fitted = None
    future_index = pd.date_range(frame.index[-1] + pd.Timedelta(hours=1), periods=horizon, freq="h")
    future_x = features(frame.reindex(frame.index.union(future_index)), target, lead, extended=extended).loc[future_index].dropna()
    if estimator is not None:
        for fit_indices, test_indices in TimeSeriesSplit(n_splits=3, gap=gap, test_size=24).split(fit_x):
            candidate = model_instance(model, trees).fit(fit_x.iloc[fit_indices], fit_y.iloc[fit_indices])
            fold_x = fit_x.iloc[test_indices]
            estimates = candidate.predict(fold_x)
            if model == "ensemble":
                estimates = .5 * (estimates + fold_x.weekly_hour.to_numpy())
            error = np.abs(estimates - fit_y.iloc[test_indices])
            walk_forward.append(float(error.mean()))
        fitted = estimator.fit(fit_x, fit_y)
        if hasattr(fitted, "feature_importances_"):
            importance = dict(zip(x.columns, map(float, fitted.feature_importances_)))
        elif hasattr(fitted, "steps"):
            importance = dict(zip(x.columns, map(float, fitted.steps[-1][1].coef_)))

        def predict(rows):
            estimates = fitted.predict(rows)
            if model == "ensemble":
                estimates = .5 * (estimates + rows.weekly_hour.to_numpy())
            return estimates
    elif model == "sarima":
        from statsmodels.tsa.statespace.sarimax import SARIMAX
        training = frame[target].loc[:fit_y.index[-1]].asfreq("h").tail(1440)
        fitted = SARIMAX(training, order=(1, 0, 1), seasonal_order=(1, 0, 0, 24)).fit(disp=False, maxiter=40)

        def predict(rows):
            indexed = frame[target].asfreq("h")
            end = max(rows.index) - pd.Timedelta(hours=gap)
            updates = indexed.loc[training.index[-1] + pd.Timedelta(hours=1):end]
            state = fitted
            forecasts = {}
            for stamp in rows.index:
                cutoff = stamp - pd.Timedelta(hours=gap)
                history = updates.loc[state.data.dates[-1] + pd.Timedelta(hours=1):cutoff]
                if len(history):
                    state = state.extend(history)
                steps = int((stamp - state.data.dates[-1]) / pd.Timedelta(hours=1))
                forecasts[stamp] = float(state.forecast(steps).iloc[-1])
            return np.array(list(forecasts.values()))
    elif model == "r_arima":
        from app.services.statistics import r_forecast

        if frame[target].isna().any() or frame[target].std() == 0:
            raise ValueError("R ARIMA requires a continuous target with nonzero variance.")
        timestamps = x_validation.index.union(test_x.index).union(future_x.index)
        positions = [1 + int((stamp - frame.index[0]) / pd.Timedelta(hours=1)) for stamp in timestamps]
        training_end = 1 + frame.index.get_loc(fit_y.index[-1])
        result = r_forecast(frame[target], training_end, positions, gap)
        fitted = {"coefficients": result["coefficients"]}
        lookup = pd.Series(result["predictions"], index=timestamps)

        def predict(rows):
            return lookup.loc[rows.index].to_numpy()
    else:
        def predict(rows):
            return rows[column].to_numpy()

    calibration_error = y_validation.to_numpy() - predict(x_validation)
    baseline_calibration = y_validation.to_numpy() - x_validation.weekly_hour.to_numpy()
    low, high = np.quantile(calibration_error, [.05, .95])
    predictions = predict(test_x)
    baseline = test_x.weekly_hour.to_numpy()
    future_predictions = predict(future_x) if len(future_x) else []
    points = [
        {"timestamp": time.isoformat(), "actual": float(actual), "prediction": float(pred),
         "lower": float(pred + low), "upper": float(pred + high), "baseline": float(base),
         "reference": float(ref), "residual": float(actual - pred)}
        for time, actual, pred, base, ref in zip(test_y.index, test_y, predictions, baseline, test_x.available_last)
    ]
    actual = test_y.to_numpy()
    assessment = metrics(actual, predictions, test_x.available_last.to_numpy())
    baseline_assessment = metrics(actual, baseline, test_x.available_last.to_numpy())
    scale = (fit_y - frame[target].shift(168).reindex(fit_y.index)).abs().mean()
    assessment["mase"] = assessment["mae"] / float(scale) if scale > 0 else None
    baseline_assessment["mase"] = baseline_assessment["mae"] / float(scale) if scale > 0 else None
    assessment["interval_coverage"] = float(((actual >= predictions + low) & (actual <= predictions + high)).mean())
    by_hour = pd.Series(abs(actual - predictions), index=test_y.index.tz_convert("Europe/Berlin").hour)
    return {
        "target": target, "model": model, "lead_hours": lead, "observation_delay_hours": 24,
        "train_end": fit_y.index[-1].isoformat(), "calibration_start": y_validation.index[0].isoformat(),
        "test_start": test_y.index[0].isoformat(), "rows": points,
        "metrics": assessment, "baseline_metrics": baseline_assessment,
        "calibration_mae": float(abs(calibration_error).mean()),
        "baseline_calibration_mae": float(abs(baseline_calibration).mean()),
        "mae_by_local_hour": by_hour.groupby(level=0).mean().to_dict(),
        "research_mode": "retrospective; delayed observed inputs and fixed lead",
        "extended_features": extended,
        "walk_forward_mae": walk_forward, "feature_importance": importance,
        "future": [{"timestamp": stamp.isoformat(), "prediction": float(pred),
                    "lower": float(pred + low), "upper": float(pred + high)}
                   for stamp, pred in zip(future_x.index, future_predictions)],
    }, fitted



def compare(frame, target="price", lead=36, trees=100, horizon=24, extended=False):
    names = ("seasonal_naive", "persistence", "moving_average", "ridge", "ensemble", "xgboost", "lightgbm")
    results = [run(frame, target, name, lead, trees, horizon, extended)[0] for name in names]
    selected = min(results, key=lambda item: item["calibration_mae"])
    return {
        **selected,
        "recommended_model": selected["model"],
        "selection_rule": "Lowest calibration MAE; holdout metrics are reported after model selection.",
        "comparison": [{"model": result["model"], "calibration_mae": result["calibration_mae"],
                        **result["metrics"]} for result in results],
    }
