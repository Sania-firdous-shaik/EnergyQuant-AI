from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from app.risk.metrics import risk_summary

STRATEGIES = {
    "forecast": "Price model forecasts a spread relative to the prior-week delivery price.",
    "wind": "Lower available wind production can signal higher prices.",
    "residual": "Higher available load net of wind and solar can signal higher prices.",
    "mean_reversion": "The prior available price may revert toward its rolling mean.",
    "momentum": "Directional change over the prior 24 available delivery hours.",
    "calendar_spread": "Spread between the most recent available price and its own prior-week level.",
    "volatility": "Forecast deviation is traded only during an elevated historical volatility regime.",
    "extreme_weather": "Recent cold, heat or low wind can increase scarcity pressure.",
}


def gate_close(delivery):
    berlin = ZoneInfo("Europe/Berlin")
    delivery_day = delivery.tz_convert(berlin).date()
    return pd.Timestamp(datetime.combine(delivery_day - timedelta(days=1), time(12), berlin))


def simulate(forecast, frame, *, strategy="forecast", capital=10000, quantity=1, exposure=5,
             cost=.5, slippage=.25, threshold=2., confidence=.95, start=None, end=None, enforce_gate=False):
    if forecast["target"] != "price":
        raise ValueError("Backtesting requires a price forecast.")
    reference = frame.shift(forecast["lead_hours"] + forecast["observation_delay_hours"])
    signals = {
        "forecast": None,
        "momentum": lambda: reference.price.diff(24),
        "calendar_spread": lambda: reference.price.diff(168),
        "volatility": None,
        "mean_reversion": lambda: (reference.price.rolling(24).mean() - reference.price) /
                                  reference.price.rolling(24).std().replace(0, np.nan),
        "wind": lambda: -reference.wind.diff() / 1000,
        "residual": lambda: (reference.demand - reference.wind - reference.solar).diff() / 1000,
        "extreme_weather": lambda: ((reference.temperature < 0) | (reference.temperature > 30) |
                                     (reference.wind_speed < 2)).astype(float).mul(3).where(
                                         reference.temperature.notna() & reference.wind_speed.notna()),
    }
    try:
        signal = signals[strategy]() if signals[strategy] else None
    except AttributeError as exc:
        raise ValueError("The selected strategy requires additional historical fields.") from exc
    equity, benchmark = capital, capital
    trades, curve = [], []
    daily = {}
    size = min(quantity, exposure)
    sensitivity = dict.fromkeys(sorted({threshold * .5, threshold, threshold * 1.5}), 0.)
    skipped = late_decisions = 0
    volatility = reference.price.rolling(24).std()
    high_volatility = volatility > volatility.rolling(168).median()
    for row in forecast["rows"]:
        stamp = pd.Timestamp(row["timestamp"])
        day = stamp.date().isoformat()
        if (start and day < str(start)) or (end and day > str(end)):
            continue
        decision = stamp - pd.Timedelta(hours=forecast["lead_hours"])
        gate = gate_close(stamp)
        late = decision >= gate
        late_decisions += late
        if late and enforce_gate:
            continue
        score = row["prediction"] - row["baseline"] if signal is None else signal.get(stamp, np.nan)
        if strategy == "volatility" and not high_volatility.get(stamp, False):
            score = 0.
        if not np.isfinite(score):
            skipped += 1
            continue
        direction = int(score > threshold) - int(score < -threshold)
        spread = row["actual"] - row["baseline"]
        friction = 2 * (cost + slippage) * size
        pnl = direction * spread * size - friction if direction else 0.
        for level in sensitivity:
            trial = int(score > level) - int(score < -level)
            if trial:
                sensitivity[level] += trial * spread * size - friction
        if direction:
            trades.append({"timestamp": row["timestamp"], "side": "long" if direction > 0 else "short",
                           "mwh": size, "strike": row["baseline"], "settlement": row["actual"],
                           "signal": float(score), "friction": friction, "pnl": pnl,
                           "decision_utc": decision.isoformat(), "gate_close_utc": gate.tz_convert("UTC").isoformat()})
        daily[day] = daily.get(day, 0.) + pnl
        equity += pnl
        benchmark += spread * size - friction
        curve.append({"timestamp": row["timestamp"], "equity": equity, "benchmark": benchmark})
    if not curve:
        raise ValueError("The selected window has no usable held-out settlements.")
    pnl_values = [row["pnl"] for row in trades]
    risk = risk_summary([capital] + [row["equity"] for row in curve], list(daily.values()), pnl_values, confidence)
    if skipped:
        risk["warnings"].append(f"{skipped} settlements were skipped because the signal was unavailable.")
    long_exposure = sum(t["mwh"] for t in trades if t["side"] == "long")
    gross_exposure = sum(t["mwh"] for t in trades)
    risk["long_exposure_share"] = long_exposure / gross_exposure if gross_exposure else None
    risk["side_concentration_hhi"] = (risk["long_exposure_share"] ** 2 +
                                      (1 - risk["long_exposure_share"]) ** 2) if gross_exposure else None
    result = {"strategy": strategy, "hypothesis": STRATEGIES[strategy], "pnl_eur": equity - capital,
              "threshold_sensitivity": {str(key): value for key, value in sensitivity.items()},
              "evaluation_type": "retrospective weather reanalysis" if strategy == "extreme_weather"
                                 else "chronological historical research",
              "trades": trades, "curve": curve, "risk": risk, "starting_capital": capital,
              "monthly_pnl": pd.Series(daily).groupby(lambda key: key[:7]).sum().to_dict(),
              "side_pnl": {side: sum(t["pnl"] for t in trades if t["side"] == side) for side in ("long", "short")},
              "execution": {"product": "Hypothetical one-hour cash-settled spread against the prior-week price",
                            "cost_per_side_eur_mwh": cost, "slippage_per_side_eur_mwh": slippage,
                            "max_mwh": exposure, "threshold": threshold, "max_trade_mwh": size,
                            "gate_filter_enabled": enforce_gate, "decisions_at_or_after_gate": int(late_decisions),
                            "gross_exposure_mwh": sum(t["mwh"] for t in trades),
                            "maximum_settled_exposure_mwh": max((t["mwh"] for t in trades), default=0.)},
              "stress": {f"{shock:+} EUR/MWh": float(sum(
                  t["pnl"] + (1 if t["side"] == "long" else -1) * t["mwh"] * shock for t in trades))
                  for shock in (-50, -20, 20, 50)}}
    return result
