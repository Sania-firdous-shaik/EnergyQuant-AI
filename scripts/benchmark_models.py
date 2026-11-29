"""Evaluate fixed candidate models on the pinned DE-LU dataset."""

import argparse
import json
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.forecasting.engine import compare  # noqa: E402
from app.pipelines.history import normalize  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--extended", action="store_true")
    args = parser.parse_args()
    frame, quality = normalize(pd.read_csv(args.csv))
    report = {"coverage": quality, "experiments": {}}
    for target in ("price", "demand", "wind", "solar"):
        if target in frame and frame[target].notna().sum() >= 720:
            run = compare(frame, target=target, extended=args.extended)
            report["experiments"][target] = {
                "recommended": run["recommended_model"], "test_start": run["test_start"],
                "test_end": run["rows"][-1]["timestamp"], "holdout_rows": len(run["rows"]),
                "selection_rule": run["selection_rule"], "models": run["comparison"],
            }
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
