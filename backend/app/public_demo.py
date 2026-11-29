"""Read-only portfolio API. All research artifacts are computed offline."""

from collections import Counter, defaultdict, deque
from datetime import date
import asyncio
import csv
import gzip
import io
import json
from math import sqrt
import os
from pathlib import Path
import time

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

from app.services.knowledge import WORD, extract_answer
from app.services.reports import report_markdown, report_pdf

ROOT = Path(__file__).resolve().parents[2]
with gzip.open(ROOT / "deployment/demo/research.json.gz", "rt") as file:
    fixture = json.load(file)
dataset = fixture["dataset"]
runs = fixture["runs"]
label = "Precomputed offline from deterministic synthetic data"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
origins = [origin.strip() for origin in os.getenv("DEMO_ORIGINS", "http://localhost:5173").split(",") if origin.strip()]
if "*" in "".join(origins):
    raise RuntimeError("DEMO_ORIGINS must list exact frontend origins")
windows = defaultdict(deque)
global_window = deque()
daily_window = deque()
assistant_slot = asyncio.Lock()
limit_per_minute = int(os.getenv("DEMO_ASSISTANT_PER_MINUTE", "12"))
if not 1 <= limit_per_minute <= 30:
    raise RuntimeError("DEMO_ASSISTANT_PER_MINUTE must be in 1–30")


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST" and request.url.path == "/api/assistant":
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            return JSONResponse({"detail": "Send JSON."}, 415)
        chunks = bytearray()
        async for chunk in request.stream():
            if len(chunks) + len(chunk) > 4096:
                return JSONResponse({"detail": "Maximum request body is 4 KiB."}, 413)
            chunks.extend(chunk)
        request._body = bytes(chunks)
        now = time.monotonic()
        for key in list(windows):
            if windows[key][-1] <= now - 60:
                del windows[key]
        peer = request.client.host if request.client else "unknown"
        window = windows.get(peer, deque())
        for bucket in (window, global_window):
            while bucket and bucket[0] <= now - 60:
                bucket.popleft()
        while daily_window and daily_window[0] <= now - 86400:
            daily_window.popleft()
        if len(window) >= 3 or len(global_window) >= limit_per_minute or len(daily_window) >= 100 or assistant_slot.locked():
            return JSONResponse({"detail": "Assistant busy or request limit reached."}, 429,
                                headers={"Retry-After": "60"})
        windows[peer] = window
        window.append(now)
        global_window.append(now)
        daily_window.append(now)
        async with assistant_slot:
            return await call_next(request)
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        return JSONResponse({"detail": "Public demo is read-only. Open a precomputed run."}, 403)
    return await call_next(request)


app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["Content-Type"], expose_headers=["Retry-After"])


@app.get("/api/health")
def health():
    return {"status": "ok", "historical_sample": True, "public_demo": True}


@app.get("/api/settings")
def settings():
    return {"public_demo": True, "research_results": label, "accounts": False, "uploads": False,
            "rscript_available": False, "vector_retrieval_configured": False,
            "groq_configured": bool(os.getenv("GROQ_API_KEY") and os.getenv("GROQ_MODEL"))}


@app.get("/api/datasets")
def datasets():
    return [dataset]


def check_dataset(key):
    if key != dataset["id"]:
        raise HTTPException(404, "Dataset unavailable.")


@app.get("/api/datasets/{key}/market")
def market(key: str, start: date | None = None, end: date | None = None,
           limit: int = Query(2000, ge=1, le=10000), offset: int = Query(0, ge=0), tail: bool = False):
    check_dataset(key)
    if start and end and start > end:
        raise HTTPException(422, "The start date must precede the end date.")
    rows = [row for row in fixture["rows"] if (not start or row["timestamp"][:10] >= start.isoformat())
            and (not end or row["timestamp"][:10] <= end.isoformat())]
    latest = {field: {"value": rows[-1][field], "timestamp": rows[-1]["timestamp"]}
              for field in rows[-1] if field != "timestamp"} if rows else {}
    return {**dataset, "rows": rows[-limit:] if tail else rows[offset:offset + limit],
            "total": len(rows), "units": fixture["units"], "latest": latest}


@app.get("/api/datasets/{key}/eda")
def eda(key: str, runtime: str = "python"):
    check_dataset(key)
    if runtime != "python":
        raise HTTPException(403, "R diagnostics are available in the local research workspace.")
    return fixture["eda"]


@app.get("/api/strategies")
def strategies():
    return fixture["strategies"]


@app.get("/api/runs")
def list_runs():
    return [{key: value for key, value in run.items() if key != "result"} for run in runs.values()]


@app.get("/api/runs/{key}")
def detail(key: str):
    if key not in runs:
        raise HTTPException(404, "Demo run unavailable.")
    return runs[key]


@app.get("/api/runs/{key}/report")
def report(key: str, format: str = "md"):
    run = detail(key)
    result = run["result"]
    if format == "json":
        return {"provenance": label, "run": run, "dataset": dataset}
    if format == "csv":
        rows = result.get("trades") or result.get("rows") or fixture["eda"].get("statistics", [])
        if not isinstance(rows, list) or not rows:
            raise HTTPException(404, "Tabular export unavailable for this run.")
        rows = [{"provenance": label, **row} for row in rows]
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=list(dict.fromkeys(field for row in rows for field in row)))
        writer.writeheader()
        writer.writerows(rows)
        return PlainTextResponse(output.getvalue(), media_type="text/csv")
    from types import SimpleNamespace
    markdown = f"# {label}\n\n" + report_markdown(run, SimpleNamespace(**dataset), result)
    if format == "pdf":
        return Response(report_pdf(markdown), media_type="application/pdf")
    if format == "md":
        return PlainTextResponse(markdown, media_type="text/markdown")
    raise HTTPException(422, "Unknown format.")


@app.get("/api/assistant/history")
@app.get("/api/knowledge")
def empty():
    return []


class Question(BaseModel):
    objective: str = Field(min_length=3, max_length=500)
    previous_question: str | None = Field(default=None, max_length=500)


def demo_scores(strings, query):
    stop = set("a an and are as at be by can do for from how in is it of on or that the this to what when where which who why with".split())
    terms = Counter(word for word in WORD.findall(query.lower()) if word not in stop)
    query_norm = sqrt(sum(count ** 2 for count in terms.values())) or 1
    scores = []
    for text in strings:
        words = Counter(word for word in WORD.findall(text.lower()) if word not in stop)
        norm = sqrt(sum(count ** 2 for count in words.values())) or 1
        scores.append(sum(count * words[word] for word, count in terms.items()) / (norm * query_norm))
    return scores


@app.post("/api/assistant")
def ask(body: Question, dataset_id: str = "de-lu-historical"):
    check_dataset(dataset_id)
    history = (body.previous_question,) if body.previous_question else ()
    return extract_answer(body.objective, history=history, generate=True, use_vectors=False, score=demo_scores,
                          reviewed_fallback=bool(os.getenv("GROQ_API_KEY") and os.getenv("GROQ_MODEL")))
