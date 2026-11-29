"""Run the credential-free research workflow against a running EnergyQuant API."""

import argparse
import json
import time
from pathlib import Path

import httpx


def follow(client, kind, body):
    submitted = client.post(f"/api/datasets/de-lu-historical/{kind}", json=body)
    submitted.raise_for_status()
    identifier = submitted.json()["id"]
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        response = client.get(f"/api/runs/{identifier}")
        response.raise_for_status()
        item = response.json()
        if item["state"] == "complete":
            return identifier, item["result"]
        if item["state"] == "failed":
            raise RuntimeError(item["error"])
        time.sleep(.5)
    raise TimeoutError(f"{kind} exceeded the demo time budget")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--report", type=Path)
    options = parser.parse_args()
    with httpx.Client(base_url=options.url, timeout=20) as client:
        health = client.get("/api/health")
        health.raise_for_status()
        if not health.json()["historical_sample"]:
            raise RuntimeError("The running application does not have a demo dataset.")
        eda = client.get("/api/datasets/de-lu-historical/eda")
        eda.raise_for_status()
        baseline, _ = follow(client, "forecast", {"model": "seasonal_naive"})
        forecast_id, forecast = follow(client, "forecast", {"model": "xgboost"})
        _, research = follow(client, "backtest", {"forecast_id": forecast_id})
        workflow, report = follow(client, "workflow", {"objective": "Evaluate historical trading risk"})
        if report["failures"]:
            raise RuntimeError("The workflow produced inconsistent numerical claims.")
        if options.report:
            options.report.write_text(report["markdown"], encoding="utf-8")
        print(json.dumps({"baseline_run": baseline, "xgboost_run": forecast_id, "workflow": workflow,
                          "test_rows": len(forecast["rows"]), "xgboost_mae": forecast["metrics"]["mae"],
                          "seasonal_mae": forecast["baseline_metrics"]["mae"],
                          "simulated_net_pnl_eur": research["pnl_eur"],
                          "validated_claim_count": len(report["claims"])}, indent=2))


if __name__ == "__main__":
    main()
