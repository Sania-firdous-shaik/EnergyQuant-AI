"""Run the frozen benchmark against the local Market Assistant and save actual responses."""

import argparse
import json
from pathlib import Path
import sys
import time

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.validation.evaluation import evaluate  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pace", type=float, default=4.)
    args = parser.parse_args()
    with httpx.Client(base_url=args.url, timeout=60) as client:
        client.get("/api/health").raise_for_status()
        last_start = 0.

        def ask(question):
            nonlocal last_start
            time.sleep(max(0., args.pace - (time.monotonic() - last_start)))
            last_start = time.monotonic()
            response = client.post("/api/assistant", json={"objective": question})
            response.raise_for_status()
            result = response.json()
            result.setdefault("diagnostics", {})["http_ms"] = response.elapsed.total_seconds() * 1000
            print(result["mode"], question, file=sys.stderr, flush=True)
            return result

        result = evaluate(use_vectors=True, query=ask, include_answers=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"metrics": result["metrics"], "modes": result["modes"]}, indent=2))


if __name__ == "__main__":
    main()
