"""Record one exploratory optimized evaluation per target against the running app."""

import argparse
import json
from pathlib import Path
import time

import httpx

TARGETS = ("price", "demand", "wind", "solar")


def completed(client, run_id):
    deadline = time.monotonic() + 235
    while time.monotonic() < deadline:
        response = client.get(f"/api/runs/{run_id}")
        response.raise_for_status()
        payload = response.json()
        if payload["state"] == "complete":
            return payload
        if payload["state"] in {"failed", "cancelled"}:
            raise RuntimeError(f'{run_id} ended in {payload["state"]}: {payload.get("error", "")}')
        time.sleep(.75)
    raise TimeoutError(f"{run_id} did not complete within the evaluation budget.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--dataset", default="de-lu-opsd-2020")
    parser.add_argument("--trials", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--existing-price-run", help="Reuse a completed price run from Forecasting Lab.")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    rows = {}
    with httpx.Client(base_url=args.url, timeout=20) as client:
        for target in TARGETS:
            if target == "price" and args.existing_price_run:
                run_id = args.existing_price_run
            else:
                body = {"target": target, "model": "optimize", "trials": args.trials,
                        "seed": args.seed, "lead": 36, "horizon": 24}
                submitted = client.post(f"/api/datasets/{args.dataset}/forecast", json=body)
                submitted.raise_for_status()
                run_id = submitted.json()["id"]
            run = completed(client, run_id)
            result = run["result"]
            if (run["dataset_id"] != args.dataset or result["target"] != target
                    or run["config"].get("model") != "optimize"
                    or run["config"].get("trials") != args.trials or run["config"].get("seed") != args.seed
                    or run["config"].get("lead") != 36 or run["config"].get("horizon") != 24):
                raise ValueError(f"Run {run_id} does not match the frozen evaluation settings.")
            rows[target] = {key: result[key] for key in ("dataset_version", "research_mode", "evaluation_periods",
                            "training_configuration", "recommended_model", "selection_rule", "comparison",
                            "ensemble_weights", "tuning", "errors_by_group", "regime_cutoffs", "feature_metadata")}
            rows[target]["run_id"] = run_id
            rows[target]["artifact"] = result["artifact"]
            rows[target]["explanation_counts"] = {
                model: len(explanation["summary"]) for model, explanation in result["explanations"].items()
            }
            rows[target]["group_effects"] = {
                model: explanation["group_effects"] for model, explanation in result["explanations"].items()
            }
            print(f'{target}: {run_id}, recommended {result["recommended_model"]}, '
                  f'MAE {result["metrics"]["mae"]:.4f}', flush=True)
    args.output.write_text(json.dumps(rows, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
