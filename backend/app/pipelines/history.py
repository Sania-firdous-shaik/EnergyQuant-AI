"""Normalize explicitly offset delivery intervals without imputing observations."""

import numpy as np
import pandas as pd

FIELDS = (
    "price", "demand", "wind", "solar", "generation", "temperature",
    "humidity", "precipitation", "wind_speed", "wind_direction", "radiation", "demand_forecast",
)
UNITS = dict(zip(FIELDS, ("EUR/MWh", "MW", "MW", "MW", "MW", "°C", "%", "mm", "m/s", "°", "W/m²", "MW")))


def normalize(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    if "timestamp" not in raw or raw.empty:
        raise ValueError("CSV requires at least one row and a timestamp column.")
    columns = [field for field in FIELDS if field in raw]
    if not columns:
        raise ValueError("CSV requires at least one recognized market or weather field.")
    timestamps = raw.timestamp.astype(str)
    if not timestamps.str.contains(r"(?:Z|[+-]\d{2}:?\d{2})$", regex=True).all():
        raise ValueError("Every timestamp requires Z or an explicit UTC offset.")
    index = pd.DatetimeIndex(pd.to_datetime(timestamps, format="mixed", utc=True))
    frame = pd.DataFrame(index=index)
    for field in columns:
        values = pd.to_numeric(raw[field], errors="coerce")
        if (raw[field].notna() & ~np.isfinite(values)).any():
            raise ValueError(f"{field} contains invalid numeric values.")
        frame[field] = values.to_numpy()
    duplicates = int(frame.index.duplicated().sum())
    if duplicates and (frame.groupby(level=0).nunique(dropna=False) > 1).any().any():
        raise ValueError("Conflicting observations share a UTC timestamp.")
    frame = frame[~frame.index.duplicated()].sort_index()
    if not frame.notna().any().any():
        raise ValueError("Every observation is missing.")
    if len(frame) > 1:
        gaps = np.diff(frame.index.asi8)
        step = pd.Timedelta(int(np.gcd.reduce(gaps)), unit="ns")
    else:
        step = pd.Timedelta(hours=1)
    if step not in [pd.Timedelta(minutes=n) for n in (15, 30, 60)]:
        raise ValueError("Expected a 15-, 30- or 60-minute source cadence.")
    if (frame.index.max() - frame.index.min()) / step >= 350_000:
        raise ValueError("Dataset exceeds the coverage limit.")
    grid = pd.date_range(frame.index.min(), frame.index.max(), freq=step)
    if not frame.index.isin(grid).all():
        raise ValueError("Dataset exceeds the coverage limit or contains misaligned timestamps.")
    expanded = frame.reindex(grid)
    q1, q3 = expanded.quantile(.25), expanded.quantile(.75)
    spread = q3 - q1
    quality = {
        "rows": len(frame), "missing_intervals": len(grid) - len(frame),
        "duplicates": duplicates, "cadence_minutes": int(step.total_seconds() / 60),
        "start": grid[0].isoformat(), "latest": grid[-1].isoformat(),
        "missing_percent": (100 * expanded.isna().mean()).to_dict(),
        "anomalies": ((expanded.lt(q1 - 3 * spread) | expanded.gt(q3 + 3 * spread)).sum()).to_dict(),
        "audit": ["Normalized offsets to UTC", "Removed exact duplicates", "Exposed gaps without imputation",
                  "Flagged extreme values without deletion"],
    }
    return expanded, quality



def merge_snapshots(left, right):
    """Preserve both sources and reject differing values for a shared observation."""
    left, right = left.align(right, join="outer")
    conflicting = left.notna() & right.notna() & ~np.isclose(left, right, rtol=1e-9, equal_nan=True)
    if conflicting.any().any():
        fields = ", ".join(conflicting.columns[conflicting.any()])
        raise ValueError(f"Source values conflict in {fields}. Import a corrected source before merging.")
    merged = left.combine_first(right)
    return normalize(merged.reset_index(names="timestamp"))
