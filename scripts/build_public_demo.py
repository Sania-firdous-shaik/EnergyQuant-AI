"""Build public fixtures offline using the full research environment."""
import gzip
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.agents.workflow import execute
from app.forecasting.optimization import optimize_forecast
from app.pipelines.demo import sample
from app.pipelines.history import UNITS, normalize
from app.services.scenarios import generate
from app.services.statistics import exploratory
from app.trading.backtest import STRATEGIES, simulate

os.environ.pop("GROQ_API_KEY", None)
os.environ.pop("QDRANT_URL", None)
frame, quality = normalize(sample())
dataset = {"id": "de-lu-historical", "source": "Synthetic DE-LU demo (seed 4821)", "quality": quality}
forecast, _ = optimize_forecast(frame, trials=3, seed=42)
results = {
    "forecast": ({"model": "optimize", "target": "price", "trials": 3, "seed": 42}, forecast),
    "backtest": ({"strategy": "forecast"}, simulate(forecast, frame)),
    "scenario": ({"kind": "low_wind", "seed": 42}, generate(frame, "low_wind")),
    "workflow": ({"objective": "Evaluate historical trading risk"},
                 execute(frame, "Evaluate historical trading risk", quality)),
}
runs = {}
for kind, (config, result) in results.items():
    runs[kind] = {"id": kind, "dataset_id": dataset["id"], "state": "complete", "kind": kind,
                  "created_at": quality["latest"], "config": config, "result": result,
                  "events": ["Precomputed offline from deterministic synthetic data."]}
fixture = {"dataset": dataset, "runs": runs, "eda": exploratory(frame), "units": UNITS,
           "strategies": STRATEGIES,
           "rows": json.loads(frame.reset_index(names="timestamp").to_json(orient="records", date_format="iso"))}
Path("deployment/demo/research.json.gz").write_bytes(
    gzip.compress(json.dumps(fixture, allow_nan=False, separators=(",", ":")).encode(), mtime=0)
)
