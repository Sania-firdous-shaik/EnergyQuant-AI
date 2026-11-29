"""Rolling-origin optimization with separate model selection, interval calibration and holdout."""

from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, eye, hstack, vstack
from sklearn.model_selection import ParameterSampler

from app.forecasting.engine import TARGETS, features, metrics, model_instance
from app.forecasting.explanations import build_explanations
from app.pipelines.history import UNITS

MODELS = ("xgboost", "lightgbm", "ridge")
BASELINES = {"persistence": "available_last", "seasonal_naive": "weekly_hour"}
OBSERVATION_DELAY = 24
BENCHMARK_LABEL = "Exploratory historical benchmark; previously viewed holdout and delayed observed inputs."
SEASONS = ("Winter", "Winter", "Spring", "Spring", "Spring", "Summer",
           "Summer", "Summer", "Autumn", "Autumn", "Autumn", "Winter")
SEARCH = {
    "xgboost": {"n_estimators": [60, 100, 160], "max_depth": [2, 3, 4, 5],
                "learning_rate": [.025, .05, .09], "min_child_weight": [4, 12, 24], "reg_lambda": [1., 5., 15.]},
    "lightgbm": {"n_estimators": [60, 100, 160], "max_depth": [2, 3, 4, 5], "num_leaves": [4, 7, 12],
                 "learning_rate": [.025, .05, .09], "min_child_samples": [24, 48, 96]},
    "ridge": {"ridge__alpha": [.03, .1, .3, 1., 3., 5., 20., 50., 150., 500., 1500., 5000.]},
}


@dataclass(frozen=True)
class Windows:
    development: pd.DataFrame
    selection: pd.DataFrame
    calibration: pd.DataFrame
    holdout: pd.DataFrame
    embargo_hours: int


def driver_features(frame, target, lead):
    data = features(frame, target, lead, extended=True)
    delay = lead + OBSERVATION_DELAY
    metadata = {}
    lags = {"available_last": delay, "weekly_hour": 168, "prior_day": delay + 24,
            "previous_week": delay + 168, "available_lag_1": delay + 1, "available_lag_48": delay + 48,
            "available_residual_load": delay, "ewm": delay}
    lags.update({key: delay for key in data if key.startswith("rolling_")})
    for name in data:
        hours = lags.get(name)
        group = "Residual load" if name == "available_residual_load" else (
            "Calendar" if hours is None else {"demand": "Demand", "wind": "Wind", "solar": "Solar",
                                             "price": "Historical prices"}[target])
        metadata[name] = {"group": group, "lag_hours": hours,
                          "unit": None if hours is None else "MW" if name == "available_residual_load" else UNITS[target]}
    for field, group in (("price", "Historical prices"), ("demand", "Demand"), ("wind", "Wind"), ("solar", "Solar")):
        if field != target and field in frame and frame[field].notna().any():
            name = f"delayed_{field}"
            data[name] = frame[field].shift(delay)
            metadata[name] = {"group": group, "lag_hours": delay, "unit": UNITS[field]}
    return data, metadata


def split_windows(aligned, embargo_hours):
    if len(aligned) < 720 or not aligned.index.is_monotonic_increasing or not aligned.index.is_unique:
        raise ValueError("Optimization needs at least 720 chronological, complete feature rows.")
    index = aligned.index
    boundaries = [index[int(len(index) * portion)] for portion in (.55, .68, .80)]
    embargo = pd.Timedelta(hours=embargo_hours)
    a, b, c = boundaries
    origin = aligned.loc[index < a - embargo]
    selection = aligned.loc[(index >= a) & (index < b - embargo)]
    calibration = aligned.loc[(index >= b) & (index < c - embargo)]
    holdout = aligned.loc[index >= c]
    if min(len(selection), len(calibration)) < 24 or len(origin) < 240:
        raise ValueError("The availability embargo leaves too little data for separate selection and calibration.")
    return Windows(origin, selection, calibration, holdout, embargo_hours)


def rolling_origins(index, embargo_hours):
    embargo = pd.Timedelta(hours=embargo_hours)
    length = max(24, min(168, len(index) // 12))
    for fraction in (.50, .70, .90):
        offset = int(len(index) * fraction)
        valid = np.arange(offset, min(offset + length, len(index)))
        fit = np.flatnonzero(index < index[offset] - embargo)
        if len(fit) < 48:
            raise ValueError("Too few pre-origin observations for rolling evaluation.")
        yield fit, valid


def candidate_model(model, seed, params):
    estimator = model_instance(model, 100)
    if model != "ridge":
        estimator.set_params(random_state=seed)
    return estimator.set_params(**params)


def optimize_model(name, fit_x, fit_y, folds, trials, seed, progress):
    results, winner = [], None
    for number, params in enumerate(({}, *ParameterSampler(SEARCH[name], n_iter=trials - 1, random_state=seed)), 1):
        errors, predictions = [], []
        for train, valid in folds:
            model = candidate_model(name, seed, params).fit(fit_x.iloc[train], fit_y.iloc[train])
            pred = model.predict(fit_x.iloc[valid])
            errors.append(float(np.abs(fit_y.iloc[valid].to_numpy() - pred).mean()))
            predictions.extend(pred)
        score = float(np.mean(errors))
        results.append({"trial": number, "parameters": params, "cv_mae": score, "fold_mae": errors})
        if winner is None or score < winner[0]["cv_mae"]:
            winner = (results[-1], np.asarray(predictions))
        progress({"model": name, "trial": number, "trials": trials, "best_cv_mae": winner[0]["cv_mae"]})
    return winner, results


def ensemble_weights(out_of_fold, actual):
    names = list(out_of_fold)
    design = csr_matrix(np.column_stack(list(out_of_fold.values())))
    slack = eye(len(actual), format="csr")
    width = len(names)
    result = linprog(np.r_[np.zeros(width), np.ones(len(actual)) / len(actual)],
                     A_ub=vstack([hstack([design, -slack]), hstack([-design, -slack])]).tocsr(),
                     b_ub=np.r_[actual, -actual],
                     A_eq=csr_matrix(np.r_[np.ones(width), np.zeros(len(actual))][None, :]),
                     b_eq=[1.], bounds=(0, None), method="highs")
    if not result.success:
        raise ValueError("Could not determine validation-only ensemble weights.")
    weights = np.maximum(result.x[:width], 0)
    return dict(zip(names, map(float, weights / weights.sum())))


def errors_by_group(index, actual, predicted, baseline, lower, upper, fit_actual):
    local = index.tz_convert("Europe/Berlin")
    low, high = fit_actual.quantile([.2, .8])
    groups = {
        "hour": local.hour,
        "weekday": local.day_name(),
        "season": [SEASONS[month - 1] for month in local.month],
        "regime": np.select([actual < low, actual > high], ["Low actual", "High actual"], default="Typical actual"),
    }
    values = pd.DataFrame({"absolute": np.abs(actual - predicted), "squared": np.square(actual - predicted),
                           "baseline": np.abs(actual - baseline), "covered": (actual >= lower) & (actual <= upper)})
    return {key: [{"period": str(label), "count": len(part), "mae": float(part.absolute.mean()),
                   "rmse": float(np.sqrt(part.squared.mean())), "seasonal_naive_mae": float(part.baseline.mean()),
                   "coverage": float(part.covered.mean())}
                  for label, part in values.groupby(labels, sort=False)]
            for key, labels in groups.items()}, {"low": float(low), "high": float(high)}


def optimize_forecast(frame, *, target="price", lead=36, horizon=24, trials=6, seed=42,
                      progress=lambda event: None):
    if target not in TARGETS or target not in frame or not 3 <= trials <= 12:
        raise ValueError("Choose an available forecast target and 3 to 12 trials per model.")
    if len(frame) < 720 or not (frame.index.to_series().diff().iloc[1:] == pd.Timedelta(hours=1)).all():
        raise ValueError("Optimization requires a regular hourly delivery grid.")
    data, metadata = driver_features(frame, target, lead)
    split = split_windows(data.join(frame[target].rename("actual")).dropna(), lead + OBSERVATION_DELAY)
    fit = split.development
    fit_x, fit_y = fit.drop(columns="actual"), fit.actual
    folds = list(rolling_origins(fit.index, split.embargo_hours))
    valid_indices = np.concatenate([valid for _, valid in folds])
    oof = {name: fit_x[column].iloc[valid_indices].to_numpy() for name, column in BASELINES.items()}
    estimators, tuning = {}, {}
    for model in MODELS:
        (best, oof[model]), attempts = optimize_model(model, fit_x, fit_y, folds, trials, seed, progress)
        estimators[model] = candidate_model(model, seed, best["parameters"]).fit(fit_x, fit_y)
        tuning[model] = {"selected_trial": best["trial"], "parameters": best["parameters"], "trials": attempts}
    weights = ensemble_weights(oof, fit_y.iloc[valid_indices].to_numpy())

    def predict(rows):
        points = {key: rows[column].to_numpy() for key, column in BASELINES.items()}
        points.update({key: fitted.predict(rows) for key, fitted in estimators.items()})
        points["ensemble"] = sum(weights[key] * points[key] for key in weights)
        return points

    selection = predict(split.selection.drop(columns="actual"))
    mae = {name: float(np.abs(split.selection.actual.to_numpy() - pred).mean()) for name, pred in selection.items()}
    winner = min(mae, key=mae.__getitem__)
    calibration = predict(split.calibration.drop(columns="actual"))
    quantiles = {name: np.quantile(split.calibration.actual.to_numpy() - pred, [.05, .95])
                 for name, pred in calibration.items()}
    progress({"stage": "Estimating holdout scores and computing explanations"})
    holdout = split.holdout.drop(columns="actual")
    observed = split.holdout.actual.to_numpy()
    predictions = predict(holdout)
    reference = predictions["persistence"]
    scale = (fit_y - fit_x.weekly_hour).abs().mean()
    comparison = {}
    for name, pred in predictions.items():
        low, high = quantiles[name]
        score = metrics(observed, pred, reference)
        if target != "price":
            score.pop("directional_accuracy")
        score.update(mase=score["mae"] / float(scale) if scale > 0 else None,
                     interval_coverage=float(((observed >= pred + low) & (observed <= pred + high)).mean()),
                     validation_mae=mae[name])
        comparison[name] = score
    final = predictions[winner]
    low, high = quantiles[winner]
    lower, upper = final + low, final + high
    groups, cutoffs = errors_by_group(holdout.index, observed, final, predictions["seasonal_naive"], lower, upper, fit_y)
    points = [{"timestamp": stamp.isoformat(), "actual": float(observed[i]), "prediction": float(final[i]),
               "lower": float(lower[i]), "upper": float(upper[i]), "baseline": float(predictions["seasonal_naive"][i]),
               "reference": float(reference[i]), "residual": float(observed[i] - final[i])}
              for i, stamp in enumerate(holdout.index)]
    future_index = pd.date_range(frame.index[-1] + pd.Timedelta(hours=1), periods=horizon, freq="h")
    future_x, _ = driver_features(frame.reindex(frame.index.union(future_index)), target, lead)
    future_x = future_x.loc[future_index].dropna()
    future = [{"timestamp": stamp.isoformat(), "prediction": float(pred), "lower": float(pred+low),
               "upper": float(pred+high)} for stamp, pred in zip(future_x.index, predict(future_x)[winner])] if len(future_x) else []
    try:
        xgb_version = version("xgboost-cpu")
    except PackageNotFoundError:
        xgb_version = version("xgboost")
    config = {"target": target, "lead": lead, "horizon": horizon, "trials_per_model": trials, "seed": seed,
              "observation_delay_hours": OBSERVATION_DELAY, "model_parameters": {
                  name: settings["parameters"] for name, settings in tuning.items()}, "ensemble_weights": weights,
              "default_candidate": {"tree_estimators": 100, "tree_depth": 4, "ridge_alpha": 10},
              "feature_columns": list(fit_x.columns), "estimator_versions": {
                  "xgboost": xgb_version, **{name: version(name) for name in ("lightgbm", "scikit-learn", "shap", "scipy")}},
              "optimized_cv_mae": {key: row["trials"][row["selected_trial"] - 1]["cv_mae"]
                                   for key, row in tuning.items()}}
    periods = {name: {"start": part.index[0].isoformat(), "end": part.index[-1].isoformat(), "rows": len(part)}
               for name, part in (("development", fit), ("selection", split.selection),
                                  ("calibration", split.calibration), ("holdout", split.holdout))}
    periods["rolling_folds"] = [{"train_end": fit.index[train[-1]].isoformat(),
                                "validation_start": fit.index[valid[0]].isoformat(),
                                "validation_end": fit.index[valid[-1]].isoformat()} for train, valid in folds]
    explanation = build_explanations(estimators, weights, fit_x, holdout, predictions, metadata, UNITS[target])
    return {
        "target": target, "model": winner, "recommended_model": winner, "lead_hours": lead,
        "observation_delay_hours": OBSERVATION_DELAY, "test_start": periods["holdout"]["start"],
        "metrics": comparison[winner], "baseline_metrics": comparison["seasonal_naive"],
        "comparison": [{"model": model, **score} for model, score in comparison.items()],
        "selection_rule": "Lowest MAE on the dedicated pre-holdout model-selection window.",
        "research_mode": BENCHMARK_LABEL, "evaluation_periods": periods, "training_configuration": config,
        "feature_metadata": metadata, "tuning": tuning, "ensemble_weights": weights, "rows": points,
        "future": future, "explanations": explanation, "errors_by_group": groups, "regime_cutoffs": cutoffs,
    }, {"estimators": estimators, "config": config, "metadata": metadata, "periods": periods,
        "winner": winner, "interval_offsets": {name: offsets.tolist() for name, offsets in quantiles.items()}}
