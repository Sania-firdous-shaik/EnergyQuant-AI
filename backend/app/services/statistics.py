import json
from pathlib import Path
import subprocess

import pandas as pd
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import acf, pacf


def parse_r_output(stdout, required):
    try:
        result = json.loads(stdout)
        if not isinstance(result, dict) or not set(required) <= result.keys():
            raise ValueError("Missing fields")
    except ValueError as exc:
        raise ValueError("R returned an incomplete or malformed analysis result.") from exc
    return result


def safe_json(frame):
    return json.loads(frame.to_json(date_format="iso"))


def exploratory(frame, target="price"):
    if target not in frame or frame[target].notna().sum() < 3:
        raise ValueError("The target needs at least three observations.")
    series = frame[target]
    local = series.index.tz_convert("Europe/Berlin")
    result = {
        "statistics": safe_json(frame.describe(percentiles=[.01, .25, .5, .75, .99]).T),
        "variance": safe_json(frame.var()), "correlations": safe_json(frame.corr()),
        "hourly": safe_json(series.groupby(local.hour).mean()),
        "weekly": safe_json(series.groupby(local.day_name()).mean()),
        "monthly": safe_json(series.groupby(local.strftime("%Y-%m")).mean()),
        "extremes": safe_json(series.loc[series.abs().nlargest(10).index]),
        "rolling": safe_json(series.rolling(24).agg(["mean", "std"]).tail(336)),
    }
    if not series.isna().any() and len(series) >= 72 and series.std() > 0:
        result["acf"] = acf(series, nlags=24).tolist()
        result["pacf"] = pacf(series, nlags=24).tolist()
        period = 24 * int(pd.Timedelta(hours=1) / (series.index[1] - series.index[0]))
        if len(series) >= 3 * period:
            fit = STL(series, period=period, robust=True).fit()
            components = pd.DataFrame({"trend": fit.trend, "seasonal": fit.seasonal, "residual": fit.resid})
            result["decomposition"] = safe_json(components.tail(336))
    return result


def r_analysis(frame, target):
    executable = Path(__file__).resolve().parents[3] / "analytics-r" / "analyse.R"
    series = frame[target]
    if len(series) < 72 or frame.index[1] - frame.index[0] != pd.Timedelta(hours=1):
        raise ValueError("R analysis needs at least 72 hourly observations.")
    periods = series.notna()
    blocks = periods.ne(periods.shift()).cumsum()
    complete = [segment.tail(2000) for _, segment in frame[periods].groupby(blocks[periods])]
    window = next((block for block in reversed(complete) if len(block) >= 72 and block[target].std() > 0), None)
    if window is None:
        raise ValueError("R analysis needs at least 72 uninterrupted hourly observations with nonzero variance.")
    try:
        result = subprocess.run(
            ["Rscript", str(executable)], input=window[[target, *[field for field in window if field != target]]].to_csv(index_label="timestamp"),
            text=True, capture_output=True, timeout=90, check=True,
        )
    except (FileNotFoundError, subprocess.SubprocessError) as exc:
        raise ValueError("R analysis requires Rscript and the packages listed in analytics-r/README.md.") from exc
    parsed = parse_r_output(result.stdout, ("aic", "arima_forecast", "plot_data"))
    return {**parsed, "window_intervals": len(window), "window_start": window.index[0].isoformat(),
            "window_end": window.index[-1].isoformat()}


def r_forecast(series, training_end, positions, gap):
    script = Path(__file__).resolve().parents[3] / "analytics-r" / "forecast.R"
    payload = {"values": safe_json(series.reset_index(drop=True)), "training_end": training_end,
               "positions": positions, "gap": gap}
    payload["values"] = list(payload["values"].values())
    try:
        result = subprocess.run(
            ["Rscript", str(script)], input=json.dumps(payload), text=True,
            capture_output=True, timeout=140, check=True,
        )
    except FileNotFoundError as exc:
        raise ValueError("R ARIMA requires Rscript and the packages listed in analytics-r/README.md.") from exc
    except subprocess.SubprocessError as exc:
        raise ValueError("R ARIMA could not fit the selected series within its execution budget.") from exc
    parsed = parse_r_output(result.stdout, ("predictions", "coefficients"))
    if len(parsed["predictions"]) != len(positions):
        raise ValueError("R returned a forecast with the wrong number of delivery positions.")
    return parsed
