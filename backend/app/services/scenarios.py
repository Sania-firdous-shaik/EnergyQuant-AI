import json

import numpy as np
import pandas as pd


def generate(frame, kind, hours=72, seed=42, robustness=False, severity=1.):
    if len(frame) < hours:
        raise ValueError("The source has fewer hours than the scenario.")
    rng = np.random.default_rng(seed)
    start = int(rng.integers(0, len(frame) - hours + 1))
    baseline = frame.iloc[start:start+hours].copy()
    output = baseline.copy()
    changes = {
        "heat": {"temperature": (1, 8), "demand": (1.08, 0)},
        "cold": {"temperature": (1, -8), "demand": (1.12, 0)},
        "low_wind": {"wind": (.3, 0), "wind_speed": (.4, 0)},
        "wind_drop": {"wind": (.45, 0)}, "demand_spike": {"demand": (1.2, 0)},
        "renewable_variability": {"solar": (.55, 0), "wind": (.65, 0)}, "price_shock": {"price": (1, 80)},
        "renewable_surplus": {"wind": (1.35, 0), "solar": (1.25, 0)},
        "negative_prices": {"price": (1, -60)},
        "outage": {"generation": (.75, 0)},
        "combined": {"demand": (1.15, 0), "wind": (.5, 0), "solar": (.75, 0)},
        "missing": {}, "delayed": {},
    }
    if kind not in changes:
        raise ValueError("Unknown scenario.")
    if changes[kind] and not set(changes[kind]).intersection(output):
        raise ValueError("The selected dataset has no fields for this scenario.")
    for field, (scale, shift) in changes[kind].items():
        if field in output:
            offset = hours//2 if kind in {"wind_drop", "demand_spike", "price_shock"} else 0
            multiplier = max(0., 1 + (scale - 1) * severity)
            output.iloc[offset:, output.columns.get_loc(field)] = (
                output[field].iloc[offset:] * multiplier + shift * severity
            )
    if kind == "missing":
        output.iloc[hours//3:hours//2, :] = np.nan
    if kind == "delayed":
        output = output.shift(6)
    rows = pd.DataFrame({"timestamp": output.index, "data_type": "synthetic"}).join(output.reset_index(drop=True))
    result = {"kind": kind, "data_type": "synthetic", "seed": seed, "severity": severity,
            "baseline_mean": json.loads(baseline.mean().to_json()),
            "synthetic_mean": json.loads(output.mean().to_json()),
            "rows": json.loads(rows.to_json(orient="records", date_format="iso"))}

    result["baseline_quantiles"] = json.loads(baseline.quantile([.05, .5, .95]).to_json())
    result["synthetic_quantiles"] = json.loads(output.quantile([.05, .5, .95]).to_json())
    result["baseline_correlation"] = json.loads(baseline.corr().to_json())
    result["synthetic_correlation"] = json.loads(output.corr().to_json())
    if robustness:
        if kind != "price_shock":
            raise ValueError("The optional forecast robustness comparison uses the price shock scenario.")
        result["robustness"] = price_robustness(frame, hours, 80. * severity)
    return result


def price_robustness(frame, hours, shock=80.):
    """Evaluate an artificial sustained price shock on an isolated holdout."""
    from app.forecasting.engine import features, model_instance

    if ("price" not in frame or len(frame) < 720 or frame.price.isna().any()
            or frame.index[1] - frame.index[0] != pd.Timedelta(hours=1)):
        raise ValueError("The price robustness comparison needs at least 720 complete hourly prices.")
    split = int(len(frame) * .8)
    fit = frame.iloc[:split - 60]
    if hours > len(fit) - 250:
        raise ValueError("The synthetic block is too long for the embargoed training window.")

    def pairs(series):
        table = features(series, "price", 36).join(series.price.rename("actual")).dropna()
        return table.drop(columns="actual"), table.actual

    base_x, base_y = pairs(fit)
    shift = fit.copy()
    shift.loc[shift.index[-hours:], "price"] += shock
    shock_x, shock_y = pairs(shift)
    matched = shock_x.index[-hours:]
    model = model_instance("xgboost", 50).fit(base_x, base_y)
    augmented = model_instance("xgboost", 50).fit(
        pd.concat([base_x, shock_x.loc[matched]]), pd.concat([base_y, shock_y.loc[matched]])
    )
    testing = frame.copy()
    test_range = testing.index[split:split+hours]
    testing.loc[test_range, "price"] += shock
    clean_x, clean_y = pairs(frame)
    stressed_x, stressed_y = pairs(testing)

    def mae(fitted, predictors, target):
        return float(np.abs(fitted.predict(predictors.loc[test_range]) - target.loc[test_range]).mean())

    return {"holdout_hours": len(test_range), "price_shock_eur_mwh": shock,
            "clean_mae_base": mae(model, clean_x, clean_y),
            "clean_mae_augmented": mae(augmented, clean_x, clean_y),
            "synthetic_mae_base": mae(model, stressed_x, stressed_y),
            "synthetic_mae_augmented": mae(augmented, stressed_x, stressed_y)}
