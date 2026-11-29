import numpy as np
import pandas as pd
import pytest

from app.forecasting.explanations import contribution_values
from app.forecasting.optimization import (
    candidate_model, driver_features, ensemble_weights, optimize_forecast, rolling_origins, split_windows,
)


def fixture():
    rng = np.random.default_rng(81)
    t = np.arange(1200)
    index = pd.date_range("2023-01-01", periods=len(t), freq="h", tz="UTC")
    wind = 15000 + 5000 * np.sin(t / 52)
    solar = np.maximum(0, 5000 * np.sin(t / 24 * 2 * np.pi))
    demand = 40000 + 8000 * np.cos(t / 24 * 2 * np.pi)
    price = (demand - wind - solar) / 500 + rng.normal(size=len(t))
    return pd.DataFrame({"price": price, "wind": wind, "solar": solar, "demand": demand}, index=index)


def test_split_and_rolling_origins_follow_wall_clock_embargo():
    frame = fixture()
    features, _ = driver_features(frame, "price", 36)
    aligned = features.join(frame.price.rename("actual")).dropna().drop(features.index[450:467])
    windows = split_windows(aligned, 60)
    parts = (windows.development, windows.selection, windows.calibration, windows.holdout)
    for left, right in zip(parts, parts[1:]):
        assert left.index[-1] + pd.Timedelta(hours=60) < right.index[0]
    for fit, validation in rolling_origins(windows.development.index, 60):
        index = windows.development.index
        assert index[fit[-1]] + pd.Timedelta(hours=60) < index[validation[0]]


def test_driver_features_ignore_market_data_newer_than_observation_cutoff():
    frame = fixture()
    expected, meta = driver_features(frame, "price", 36)
    changed = frame.copy()
    changed.iloc[841:, :] *= 999
    actual, _ = driver_features(changed, "price", 36)
    pd.testing.assert_frame_equal(expected.iloc[:901], actual.iloc[:901])
    assert not expected.iloc[901].equals(actual.iloc[901])
    assert {"Demand", "Wind", "Solar", "Residual load", "Historical prices", "Calendar"} <= {
        field["group"] for field in meta.values()
    }


def test_ensemble_learns_simplex_weights_from_validation_only():
    target = np.array([3., 5., 8.])
    weights = ensemble_weights({"perfect": target, "bad": target + 7}, target)
    assert weights == {"perfect": 1., "bad": 0.}


@pytest.mark.parametrize("name", ("xgboost", "lightgbm", "ridge"))
def test_explanations_reconstruct_predictions(name):
    frame = fixture()
    predictors, _ = driver_features(frame, "price", 36)
    predictors = predictors.dropna()
    x = predictors.iloc[:250]
    model = candidate_model(name, 50, {}).fit(x, frame.price.loc[x.index])
    sample = predictors.iloc[300:332]
    base, values = contribution_values(name, model, sample)
    assert values.shape == sample.shape
    assert np.allclose(base + values.sum(axis=1), model.predict(sample), rtol=1e-4, atol=1e-3)


def test_tuning_recommendation_and_intervals_ignore_holdout_targets():
    frame = fixture()
    result, artifact = optimize_forecast(frame, trials=3, seed=19)
    altered = frame.copy()
    altered.loc[result["test_start"]:, "price"] += 10000.
    repeated, _ = optimize_forecast(altered, trials=3, seed=19)
    for key in ("tuning", "ensemble_weights", "recommended_model", "evaluation_periods"):
        assert result[key] == repeated[key]
    first, new = result["rows"][0], repeated["rows"][0]
    assert first["prediction"] == new["prediction"]
    assert first["lower"] == new["lower"] and first["upper"] == new["upper"]
    assert first["actual"] != new["actual"]
    assert result["recommended_model"] == min(result["comparison"], key=lambda row: row["validation_mae"])["model"]
    assert {name for name in artifact["estimators"]} == {"xgboost", "lightgbm", "ridge"}
    for detail in result["tuning"].values():
        assert len(detail["trials"]) == 3
        assert detail["trials"][detail["selected_trial"] - 1]["cv_mae"] == min(
            trial["cv_mae"] for trial in detail["trials"]
        )
    for key in ("hour", "weekday", "season", "regime"):
        assert sum(row["count"] for row in result["errors_by_group"][key]) == len(result["rows"])
