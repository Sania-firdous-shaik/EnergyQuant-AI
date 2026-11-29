"""Bounded additive explanations for regression models in prediction units."""

import numpy as np


def contribution_values(model, estimator, rows):
    if model == "ridge":
        scaler, ridge = estimator.steps[0][1], estimator.steps[1][1]
        return float(ridge.intercept_), scaler.transform(rows) * ridge.coef_
    import shap

    explainer = shap.TreeExplainer(estimator, feature_perturbation="tree_path_dependent")
    values = explainer.shap_values(rows, check_additivity=False)
    return float(np.asarray(explainer.expected_value).item()), np.asarray(values)


def build_explanations(estimators, weights, fit_rows, holdout_rows, holdout_predictions, metadata, units):
    positions = np.linspace(0, len(holdout_rows) - 1, min(96, len(holdout_rows)), dtype=int)
    rows = holdout_rows.iloc[positions]
    names = list(rows.columns)
    computed = {model: contribution_values(model, estimator, rows) for model, estimator in estimators.items()}
    ensemble_base, ensemble_values = 0., np.zeros(rows.shape)
    for model, weight in weights.items():
        if model in computed:
            base, values = computed[model]
        else:
            feature = {"seasonal_naive": "weekly_hour", "persistence": "available_last"}[model]
            base = float(fit_rows[feature].mean())
            values = np.zeros(rows.shape)
            values[:, names.index(feature)] = rows[feature].to_numpy() - base
        ensemble_base += weight * base
        ensemble_values += weight * values
    computed["ensemble"] = ensemble_base, ensemble_values
    explanations = {}
    for model, (base, values) in computed.items():
        predicted = holdout_predictions[model][positions]
        if not np.allclose(base + values.sum(axis=1), predicted, rtol=1e-4, atol=1e-3):
            raise ValueError(f"Additivity check failed for {model} explanations.")
        importance = np.abs(values).mean(axis=0)
        ranked = np.argsort(-importance, kind="stable")
        groups = {}
        for j, name in enumerate(names):
            group = metadata[name]["group"]
            groups[group] = groups.get(group, np.zeros(len(rows))) + values[:, j]
        effects = [{"group": name, "mean_absolute_shift": float(np.abs(shifts).mean()),
                    "mean_signed_shift": float(shifts.mean()), "positive_share": float((shifts > 0).mean())}
                   for name, shifts in groups.items()]
        explanations[model] = {
            "method": {"ridge": "Exact linear SHAP with training means",
                       "ensemble": "Validation-weighted additive component explanations"}.get(model, "SHAP TreeExplainer"),
            "unit": units,
            "baseline": base,
            "group_effects": sorted(effects, key=lambda item: -item["mean_absolute_shift"]),
            "global": [{"feature": names[j], "mean_abs": float(importance[j]),
                        "group": metadata[names[j]]["group"]} for j in ranked],
            "summary": [{"timestamp": stamp.isoformat(), "prediction": float(predicted[i]),
                         "contributions": dict(zip(names, map(float, values[i]))),
                         "feature_values": dict(zip(names, map(float, rows.iloc[i])))}
                        for i, stamp in enumerate(rows.index)],
        }
    return explanations
