"""Deterministic synthetic data for a clean checkout without external datasets."""

import numpy as np
import pandas as pd


def sample() -> pd.DataFrame:
    timestamp = pd.date_range("2025-01-01", periods=1440, freq="h", tz="UTC")
    rng = np.random.default_rng(4821)
    hour = timestamp.hour.to_numpy()
    elapsed = np.arange(len(timestamp))
    demand = 54000 + 6500 * np.sin((hour - 8) * np.pi / 12)
    demand = demand - 4500 * (timestamp.dayofweek >= 5) + rng.normal(0, 1000, len(timestamp))
    wind = 17000 + 8500 * np.sin(elapsed * np.pi / 70) + rng.normal(0, 1400, len(timestamp))
    solar = 14000 * np.maximum(0, np.sin((hour - 7) * np.pi / 11)) * ((hour >= 7) & (hour <= 18))
    solar = solar * rng.uniform(0.65, 1.1, len(timestamp))
    price = 20 + 0.0014 * (demand - wind - solar) + rng.normal(0, 4, len(timestamp))
    return pd.DataFrame({"timestamp": timestamp, "price": price, "demand": demand, "wind": wind, "solar": solar})
