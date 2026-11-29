from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import hashlib
import io
import json
import logging
import os
import re
from threading import Event, Lock, Semaphore, Thread
import time
from typing import Annotated, Literal
from uuid import uuid4
import xml.etree.ElementTree as ET

import jwt
import pandas as pd
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import func, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.workflow import execute
from app.core.auth import decode, hash_password, issue, verify
from app.forecasting.engine import compare, run
from app.forecasting.optimization import MODELS as OPTIMIZATION_MODELS, optimize_forecast
from app.pipelines.demo import sample as synthetic_sample
from app.pipelines.history import UNITS, merge_snapshots, normalize
from app.pipelines.sources import entsoe_prices, smard_csv, weather
from app.repositories.store import (
    Base, ConversationTurn, Dataset, Document, Run, User, engine, load_frame, store_dataset,
)
from app.services.knowledge import extract_answer
from app.services.reports import report_markdown, report_pdf
from app.services.scenarios import generate
from app.services.statistics import exploratory, r_analysis
from app.trading.backtest import STRATEGIES, simulate
from app.validation.evaluation import evaluate

LOG = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("DATA_DIRECTORY", ROOT / "datasets"))
MODEL_DIR = Path(os.getenv("MODEL_DIRECTORY", DATA_DIR / "processed"))
DEMO = "de-lu-historical"
WORKERS = min(4, max(1, int(os.getenv("ANALYSIS_WORKERS", "2"))))
JOB_SECONDS = max(30, int(os.getenv("ANALYSIS_LEASE_SECONDS", "240")))
POOL = ThreadPoolExecutor(max_workers=WORKERS, thread_name_prefix="analysis")
CAPACITY = Semaphore(WORKERS)
RATE_LOCK = Lock()
REQUESTS = defaultdict(deque)


@asynccontextmanager
async def lifespan(_app):
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(engine)
    snapshots = (
        (DEMO, "OPSD + Open-Meteo historical sample", DATA_DIR / "sample" / "history.csv",
         {"market": "https://doi.org/10.25832/time_series/2020-10-06",
          "weather": "https://open-meteo.com/en/docs/historical-weather-api",
          "weather_kind": "historical reanalysis", "market_zone": "DE-LU"}),
        ("de-lu-opsd-2020", "OPSD DE-LU | Oct 2018–Jun 2020", DATA_DIR / "benchmark" / "opsd-de-lu.csv",
         {"market": "https://doi.org/10.25832/time_series/2020-10-06", "market_zone": "DE-LU",
          "availability": "Archive has delivery timestamps; forecast issue vintages are unavailable."}),
    )
    with Session(engine) as db:
        for key, label, path, provenance in snapshots:
            existing = db.get(Dataset, key)
            if key == DEMO and existing and existing.quality.get("provenance", {}).get("synthetic") and path.is_file():
                key = "de-lu-opsd-weather-2020"
                existing = db.get(Dataset, key)
            if not existing and (path.is_file() or key == DEMO):
                if path.is_file():
                    frame, quality = normalize(pd.read_csv(path))
                else:
                    label = "Synthetic DE-LU-shaped demo"
                    provenance = {"market_zone": "DE-LU", "synthetic": True, "seed": 4821}
                    frame, quality = normalize(synthetic_sample())
                quality["provenance"] = provenance
                try:
                    store_dataset(db, "", label, frame, quality, key)
                except IntegrityError:
                    db.rollback()
                    if not db.get(Dataset, key):
                        raise
    stop = Event()
    dispatcher = Thread(target=dispatch, args=(stop,), daemon=True, name="analysis-dispatcher")
    dispatcher.start()
    try:
        yield
    finally:
        stop.set()
        dispatcher.join(3)


app = FastAPI(title="EnergyQuant AI", version="0.1.0", lifespan=lifespan)
origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
           if origin.strip()]
if os.getenv("APP_ENV") == "production" and any(not re.fullmatch(r"https://[^/?#\s*]+", origin) for origin in origins):
    raise RuntimeError("Production CORS requires exact HTTPS origins or an empty allowlist for same-origin use.")
app.add_middleware(CORSMiddleware, allow_origins=origins,
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["Authorization", "Content-Type"])
security = HTTPBearer(auto_error=False)


@app.middleware("http")
async def limit(request: Request, call_next):
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with RATE_LOCK:
        if len(REQUESTS) > 4096:
            for address in list(REQUESTS):
                if REQUESTS[address][-1] < now - 60:
                    del REQUESTS[address]
            if key not in REQUESTS and len(REQUESTS) > 4096:
                return JSONResponse({"detail": "Too many active clients."}, status_code=429, headers={"Retry-After": "60"})
        window = REQUESTS[key]
        while window and window[0] < now - 60:
            window.popleft()
        if len(window) >= 240:
            return JSONResponse({"detail": "Request rate exceeded. Try again in one minute."}, status_code=429, headers={"Retry-After": "60"})
        window.append(now)
    return await call_next(request)


def owner(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)]):
    if not credentials:
        return ""
    try:
        return decode(credentials.credentials)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(401, "Sign in again to continue.") from exc


def authenticated(user: Annotated[str, Depends(owner)]):
    if not user:
        raise HTTPException(401, "Sign in to save private datasets or reports.")
    return user


def get_db():
    with Session(engine) as db:
        yield db


DB = Annotated[Session, Depends(get_db)]
Owner = Annotated[str, Depends(owner)]
Private = Annotated[str, Depends(authenticated)]


def dataset(db, key, user):
    item = db.get(Dataset, key)
    if item is None or (item.owner and item.owner != user):
        raise HTTPException(404, "Dataset was not found.")
    return item


def owned_run(db, key, user):
    item = db.get(Run, key)
    if item is None or item.owner != user:
        raise HTTPException(404, "Analysis was not found.")
    return item


def domain_error(exc):
    return HTTPException(422, str(exc))


class Credentials(BaseModel):
    email: str = Field(min_length=5, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=12, max_length=128)


@app.post("/api/auth/register", status_code=201)
def register(body: Credentials, db: DB):
    email = body.email.lower()
    db.add(User(email=email, password=hash_password(body.password)))
    try:
        db.commit()
    except IntegrityError as exc:
        raise HTTPException(409, "This account already exists.") from exc
    return {"token": issue(email)}


@app.post("/api/auth/login")
def login(body: Credentials, db: DB):
    item = db.get(User, body.email.lower())
    if not item or not verify(body.password, item.password):
        raise HTTPException(401, "Email or password is incorrect.")
    return {"token": issue(item.email)}


@app.get("/api/health")
def health(db: DB):
    db.execute(text("select 1"))
    return {"status": "ok", "historical_sample": db.get(Dataset, DEMO) is not None}


@app.get("/api/settings")
def settings():
    import shutil
    return {"market": "DE-LU", "delivery_timezone": "UTC", "display_timezone": "Europe/Berlin",
            "entsoe_configured": bool(os.getenv("ENTSOE_API_KEY")), "rscript_available": bool(shutil.which("Rscript")),
            "assistant_mode": "Groq verified synthesis with extractive fallback"
            if os.getenv("GROQ_API_KEY") and os.getenv("GROQ_MODEL") else "retrieved excerpts", "groq_configured": bool(os.getenv("GROQ_API_KEY") and os.getenv("GROQ_MODEL")),
            "vector_retrieval_configured": bool(os.getenv("QDRANT_URL"))}


@app.get("/api/datasets")
def datasets(db: DB, user: Owner, limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0)):
    items = db.scalars(select(Dataset).where(Dataset.owner.in_(["", user])).order_by(Dataset.id).offset(offset).limit(limit))
    return [{"id": item.id, "source": item.source, "quality": item.quality} for item in items]


class MergeRequest(BaseModel):
    other_dataset_id: str = Field(min_length=1, max_length=64)


@app.post("/api/datasets/{key}/merge", status_code=201)
def merge(key: str, body: MergeRequest, db: DB, user: Private):
    if key == body.other_dataset_id:
        raise HTTPException(422, "Select a different dataset to merge.")
    left = dataset(db, key, user)
    right = dataset(db, body.other_dataset_id, user)
    if left.quality["cadence_minutes"] != right.quality["cadence_minutes"]:
        raise HTTPException(422, "Merge requires the same delivery cadence in both datasets.")
    try:
        frame, quality = merge_snapshots(load_frame(db, left), load_frame(db, right))
    except ValueError as exc:
        raise domain_error(exc) from exc
    quality["audit"].append("Merged source versions by UTC timestamp and field")
    quality["parents"] = [left.id, right.id]
    quality["provenance"] = {**left.quality.get("provenance", {}), **right.quality.get("provenance", {})}
    identifier = store_dataset(db, user, f"{left.source} + {right.source}"[:100], frame, quality)
    return {"id": identifier, "quality": quality}


@app.post("/api/datasets/upload", status_code=201)
def upload(db: DB, user: Private, file: UploadFile = File(...), source: Literal["csv", "smard"] = "csv"):
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(415, "Upload a CSV file.")
    content = file.file.read(8_000_001)
    if len(content) > 8_000_000:
        raise HTTPException(413, "CSV uploads are limited to 8 MB.")
    try:
        raw = smard_csv(content) if source == "smard" else pd.read_csv(io.BytesIO(content))
        frame, quality = normalize(raw)
    except (ValueError, UnicodeError) as exc:
        raise domain_error(exc) from exc
    key = store_dataset(db, user, "SMARD export" if source == "smard" else "User CSV", frame, quality)
    return {"id": key, "quality": quality}


class ImportRequest(BaseModel):
    source: Literal["open_meteo", "entsoe"]
    start: date
    end: date


@app.post("/api/datasets/import", status_code=201)
def import_data(body: ImportRequest, db: DB, user: Private):
    try:
        raw = weather(body.start, body.end) if body.source == "open_meteo" else entsoe_prices(body.start, body.end)
        frame, quality = normalize(raw)
    except (ValueError, ET.ParseError) as exc:
        raise domain_error(exc) from exc
    quality["data_type"] = "weather reanalysis" if body.source == "open_meteo" else "market observations"
    quality["provenance"] = (
        {"weather": "https://open-meteo.com/en/docs/historical-weather-api", "weather_kind": "historical reanalysis"}
        if body.source == "open_meteo" else {"market": "https://transparency.entsoe.eu", "market_zone": "DE-LU"}
    )
    key = store_dataset(db, user, body.source, frame, quality)
    return {"id": key, "quality": quality}


@app.get("/api/weather/forecast")
def weather_forecast():
    try:
        frame, quality = normalize(weather(forecast=True))
    except ValueError as exc:
        raise domain_error(exc) from exc
    return {"data_type": "current model forecast fetched on request", "quality": quality,
            "rows": json.loads(frame.reset_index(names="timestamp").to_json(orient="records", date_format="iso"))}


@app.get("/api/datasets/{key}/market")
def market(key: str, db: DB, user: Owner, start: date | None = None, end: date | None = None,
           limit: int = Query(2000, ge=1, le=10000), offset: int = Query(0, ge=0), tail: bool = False):
    item = dataset(db, key, user)
    if start and end and start > end:
        raise HTTPException(422, "The start date must precede the end date.")
    frame = load_frame(db, item)
    if start:
        frame = frame.loc[str(start):]
    if end:
        frame = frame.loc[:str(end)]
    latest = {field: {"value": float(values.dropna().iloc[-1]), "timestamp": values.last_valid_index().isoformat()}
              for field, values in frame.items() if values.notna().any()}
    window = frame.tail(limit) if tail else frame.iloc[offset:offset+limit]
    rows = window.reset_index(names="timestamp")
    return {"rows": json.loads(rows.to_json(orient="records", date_format="iso")), "total": len(frame),
            "source": item.source, "quality": item.quality, "units": UNITS, "latest": latest}


@app.get("/api/datasets/{key}/eda")
def eda(key: str, db: DB, user: Owner, target: Literal["price", "demand", "wind", "solar"] = "price",
        runtime: Literal["python", "r"] = "python"):
    frame = load_frame(db, dataset(db, key, user))
    try:
        if target not in frame:
            raise ValueError("The selected target is unavailable.")
        return r_analysis(frame, target) if runtime == "r" else exploratory(frame, target)
    except ValueError as exc:
        raise domain_error(exc) from exc


class ForecastRequest(BaseModel):
    target: Literal["price", "demand", "wind", "solar"] = "price"
    model: Literal["seasonal_naive", "persistence", "xgboost", "lightgbm", "sarima", "r_arima",
                   "moving_average", "linear", "ridge", "ensemble", "compare", "optimize"] = "xgboost"
    lead: int = Field(36, ge=24, le=48)
    trees: int = Field(100, ge=10, le=400)
    horizon: int = Field(24, ge=1, le=48)
    extended: bool = False
    trials: int = Field(6, ge=3, le=12)
    seed: int = Field(42, ge=0, le=2**32-1)


class BacktestRequest(BaseModel):
    forecast_id: str
    strategy: Literal["forecast", "wind", "residual", "mean_reversion", "extreme_weather",
                      "momentum", "calendar_spread", "volatility"] = "forecast"
    capital: float = Field(10000, gt=0, le=100_000_000)
    quantity: float = Field(1, gt=0, le=1000)
    exposure: float = Field(5, gt=0, le=1000)
    cost: float = Field(.5, ge=0, le=100)
    slippage: float = Field(.25, ge=0, le=100)
    threshold: float = Field(2, ge=0, le=1000)
    confidence: float = Field(.95, gt=.5, lt=1)
    start: date | None = None
    end: date | None = None
    enforce_gate: bool = False


class Objective(BaseModel):
    objective: str = Field(min_length=3, max_length=1000)


class WorkflowRequest(Objective):
    require_approval: bool = False


class ScenarioRequest(BaseModel):
    kind: Literal["heat", "cold", "low_wind", "wind_drop", "demand_spike", "renewable_variability",
                  "price_shock", "missing", "delayed", "renewable_surplus", "negative_prices", "outage", "combined"]
    hours: int = Field(72, ge=24, le=336)
    seed: int = Field(42, ge=0, le=2**32-1)
    robustness: bool = False
    severity: float = Field(1, gt=0, le=3)


class LeaseLost(Exception):
    pass


def job(run_id, attempt):
    def persist(state=None, **changes):
        with Session(engine) as db:
            item = db.get(Run, run_id)
            payload = {**item.payload, **changes}
            if "event" in changes:
                payload["events"] = [*item.payload.get("events", []), payload.pop("event")]
            values = {"payload": payload}
            if state:
                values.update(state=state, active_key=None, lease_until=None)
            changed = db.execute(update(Run).execution_options(synchronize_session=False).where(
                Run.id == run_id, Run.state == "running", Run.attempts == attempt,
                Run.lease_until > datetime.now(timezone.utc),
            ).values(**values))
            if changed.rowcount != 1:
                raise LeaseLost
            db.commit()

    try:
        with Session(engine) as db:
            item = db.get(Run, run_id)
            source = db.get(Dataset, item.dataset_id)
            config = item.payload["config"].copy()
            kind, quality = item.kind, source.quality
            dataset_version = {"id": source.id, "source": source.source, "start": quality["start"],
                               "end": quality["latest"], "rows": quality["rows"]}
            frame = load_frame(db, source)
            previous = db.get(Run, config.pop("forecast_id")).payload["result"] if kind == "backtest" else None
        if kind == "forecast":
            persist(event="Building available features and evaluating models")
            model = config.pop("model")
            fitted = None
            if model == "optimize":
                config.pop("trees", None)
                config.pop("extended", None)

                def report_trial(progress):
                    if "stage" in progress:
                        persist(event=progress["stage"], optimization_progress=progress)
                    else:
                        completed = OPTIMIZATION_MODELS.index(progress["model"]) * progress["trials"] + progress["trial"]
                        total = len(OPTIMIZATION_MODELS) * progress["trials"]
                        message = (f'{progress["model"]} trial {progress["trial"]}/{progress["trials"]} '
                                   f'| best rolling MAE {progress["best_cv_mae"]:.4g}')
                        persist(event=message, optimization_progress={**progress, "completed": completed, "total": total})

                result, fitted = optimize_forecast(frame, progress=report_trial, **config)
                result["dataset_version"] = dataset_version
                fitted["dataset_version"] = dataset_version
            elif model == "compare":
                result = compare(frame, **config)
            else:
                result, fitted = run(frame, model=model, **config)
            if fitted is not None:
                import joblib
                MODEL_DIR.mkdir(parents=True, exist_ok=True)
                filename = f"{run_id}-{attempt}.joblib"
                joblib.dump(fitted, MODEL_DIR / filename)
                result["artifact"] = filename
        elif kind == "backtest":
            result = simulate(previous, frame, **config)
        elif kind == "workflow":
            result = execute(frame, config["objective"], quality, lambda event: persist(event=event))
        else:
            result = generate(frame, **config)
        if kind == "forecast" and model == "optimize":
            persist("complete", result=result, optimization_progress={"stage": "Optimization and explanations complete"})
        else:
            persist("complete", result=result)
    except LeaseLost:
        LOG.info("Analysis %s no longer holds its lease", run_id)
    except Exception as exc:
        LOG.exception("Analysis %s failed", run_id)
        try:
            persist("failed", error=str(exc) if isinstance(exc, ValueError) else
                    "Analysis failed. See application logs for details.")
        except LeaseLost:
            pass
    finally:
        CAPACITY.release()


def claim_job(db):
    now = datetime.now(timezone.utc)
    db.execute(update(Run).execution_options(synchronize_session=False).where(Run.state == "running", Run.attempts >= 2,
                                Run.lease_until <= now).values(state="failed", active_key=None, lease_until=None))
    expired = or_(Run.lease_until.is_(None), Run.lease_until <= now)
    available = or_(Run.state == "queued", (Run.state == "running") & (Run.attempts < 2) & expired)
    query = select(Run).where(available).order_by(Run.created_at).limit(1)
    if engine.dialect.name == "postgresql":
        query = query.with_for_update(skip_locked=True)
    item = db.scalar(query)
    if item is None:
        db.commit()
        return None
    new_attempt = item.attempts + 1
    payload = {**item.payload, "events": [*item.payload.get("events", []), f"Worker attempt {new_attempt}"]}
    changed = db.execute(update(Run).execution_options(synchronize_session=False).where(Run.id == item.id, available, Run.attempts == item.attempts)
                         .values(state="running", lease_until=now + timedelta(seconds=JOB_SECONDS),
                                 attempts=new_attempt, payload=payload))
    result = (item.id, new_attempt) if changed.rowcount == 1 else None
    db.commit()
    return result


def dispatch(stop):
    while not stop.is_set():
        if CAPACITY.acquire(blocking=False):
            submitted = False
            try:
                with Session(engine) as db:
                    claimed = claim_job(db)
                if claimed:
                    POOL.submit(job, *claimed)
                    submitted = True
            except Exception:
                LOG.exception("Unable to dispatch analysis")
            finally:
                if not submitted:
                    CAPACITY.release()
        stop.wait(.2)


def enqueue(db, key, user, kind, config):
    dataset(db, key, user)
    fingerprint = hashlib.sha256(json.dumps([key, user, kind, config], sort_keys=True).encode()).hexdigest()
    if db.scalar(select(func.count()).select_from(Run).where(Run.state.in_(["queued", "running"]))) >= 32:
        raise HTTPException(503, "Analysis queue is full. Try again when a run finishes.")
    item = Run(id=str(uuid4()), owner=user, dataset_id=key, kind=kind, state="queued", active_key=fingerprint,
               payload={"config": config, "events": []})
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Run).where(Run.active_key == fingerprint))
        if existing is None:
            raise
        return {"id": existing.id, "state": existing.state}
    return {"id": item.id, "state": item.state}


@app.post("/api/runs/{key}/cancel")
def cancel_run(key: str, db: DB, user: Owner):
    item = owned_run(db, key, user)
    payload = {**item.payload, "events": [*item.payload.get("events", []), "Cancelled by requester"]}
    changed = db.execute(update(Run).execution_options(synchronize_session=False).where(Run.id == key, Run.state.in_(["queued", "running", "awaiting_approval"]))
                         .values(state="cancelled", active_key=None, lease_until=None, payload=payload))
    if changed.rowcount != 1:
        raise HTTPException(409, "This run is already finished.")
    db.commit()
    return {"id": key, "state": "cancelled"}


@app.post("/api/datasets/{key}/forecast", status_code=202)
def forecast(key: str, body: ForecastRequest, db: DB, user: Owner):
    excludes = {"trees", "extended"} if body.model == "optimize" else {"trials", "seed"}
    return enqueue(db, key, user, "forecast", body.model_dump(exclude=excludes))


@app.get("/api/strategies")
def strategies():
    return STRATEGIES


@app.post("/api/datasets/{key}/backtest", status_code=202)
def backtest(key: str, body: BacktestRequest, db: DB, user: Owner):
    previous = owned_run(db, body.forecast_id, user)
    if previous.dataset_id != key or previous.kind != "forecast" or previous.state != "complete":
        raise HTTPException(422, "Select a completed forecast for this dataset.")
    if body.start and body.end and body.start > body.end:
        raise HTTPException(422, "The start date must precede the end date.")
    return enqueue(db, key, user, "backtest", body.model_dump(mode="json"))


@app.post("/api/datasets/{key}/scenario", status_code=202)
def scenario(key: str, body: ScenarioRequest, db: DB, user: Owner):
    return enqueue(db, key, user, "scenario", body.model_dump())


@app.post("/api/datasets/{key}/workflow", status_code=202)
def workflow(key: str, body: WorkflowRequest, db: DB, user: Owner):
    config = {"objective": body.objective}
    if not body.require_approval:
        return enqueue(db, key, user, "workflow", config)
    dataset(db, key, user)
    run_id = str(uuid4())
    db.add(Run(id=run_id, owner=user, dataset_id=key, kind="workflow", state="awaiting_approval",
               payload={"config": config, "events": ["Workflow waiting for user approval"]}))
    db.commit()
    return {"id": run_id, "state": "awaiting_approval"}


class Approval(BaseModel):
    approve: bool


@app.post("/api/runs/{key}/approval")
def approval(key: str, body: Approval, db: DB, user: Owner):
    item = owned_run(db, key, user)
    if item.state != "awaiting_approval":
        raise HTTPException(409, "This workflow is no longer awaiting approval.")
    accepted = body.approve
    state = "queued" if accepted else "cancelled"
    event = "User approved execution" if accepted else "User declined execution"
    payload = {**item.payload, "events": [*item.payload["events"], event]}
    result = db.execute(update(Run).execution_options(synchronize_session=False).where(Run.id == key, Run.state == "awaiting_approval")
                        .values(state=state, payload=payload))
    if result.rowcount != 1:
        raise HTTPException(409, "A decision has already been recorded.")
    db.commit()
    return {"id": key, "state": state}


def run_summary(item):
    return {"id": item.id, "dataset_id": item.dataset_id, "kind": item.kind, "state": item.state,
            "created_at": item.created_at.isoformat(), "config": item.payload["config"]}


@app.get("/api/runs")
def runs(db: DB, user: Owner, limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0)):
    if not user:
        return []
    return [run_summary(item) for item in db.scalars(select(Run).where(Run.owner == user)
            .order_by(Run.created_at.desc()).limit(limit).offset(offset))]


@app.get("/api/runs/{key}")
def run_detail(key: str, db: DB, user: Owner):
    item = owned_run(db, key, user)
    return {**run_summary(item), **item.payload}


@app.get("/api/runs/{key}/report")
def report(key: str, db: DB, user: Owner, format: Literal["md", "csv", "json", "pdf"] = "md"):
    item = owned_run(db, key, user)
    result = item.payload.get("result")
    if item.state != "complete" or result is None:
        raise HTTPException(409, "The analysis must complete before it can be exported.")
    if format == "csv":
        rows = result.get("trades", result.get("rows", result.get("comparison")))
        if rows is None:
            rows = [{"evidence_id": key, **value} for key, value in result.get("evidence", {}).items()]
        return PlainTextResponse(pd.DataFrame(rows).to_csv(index=False), media_type="text/csv")
    source = dataset(db, item.dataset_id, user)
    metadata = run_summary(item)
    if format == "json":
        return {"run": metadata, "dataset": {"source": source.source, "quality": source.quality}, "result": result}
    markdown = report_markdown(metadata, source, result)
    if format == "pdf":
        return Response(report_pdf(markdown), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="energyquant-{key}.pdf"'})
    return PlainTextResponse(markdown, media_type="text/markdown")


class KnowledgeDocument(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    source: HttpUrl
    body: str = Field(min_length=40, max_length=50000)


@app.get("/api/knowledge")
def knowledge_documents(db: DB, user: Private):
    items = db.scalars(select(Document).where(Document.owner == user).order_by(Document.title, Document.id).limit(100))
    return [{"id": item.id, "title": item.title, "source": item.source, "characters": len(item.body)} for item in items]


@app.delete("/api/knowledge/{key}", status_code=204)
def delete_knowledge(key: str, db: DB, user: Private):
    item = db.get(Document, key)
    if item is None or item.owner != user:
        raise HTTPException(404, "Document was not found.")
    db.delete(item)
    db.commit()
    return Response(status_code=204)


@app.post("/api/knowledge", status_code=201)
def ingest_knowledge(body: KnowledgeDocument, db: DB, user: Private):
    if db.scalar(select(func.count()).select_from(Document).where(Document.owner == user)) >= 100:
        raise HTTPException(409, "This account has reached the 100-document limit.")
    item = Document(id=str(uuid4()), owner=user, title=body.title, source=str(body.source), body=body.body)
    db.add(item)
    db.commit()
    return {"id": item.id}


@app.post("/api/knowledge/upload", status_code=201)
def upload_knowledge(db: DB, user: Private, file: UploadFile = File(...),
                     title: str = Form(..., min_length=3, max_length=180), source: HttpUrl = Form(...)):
    content = file.file.read(2_000_001)
    if len(content) > 2_000_000:
        raise HTTPException(413, "Knowledge uploads are limited to 2 MB.")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in (".pdf", ".md", ".txt"):
        raise HTTPException(415, "Upload a PDF, Markdown or plain text document.")
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        if suffix == ".pdf":
            reader = PdfReader(io.BytesIO(content))
            if len(reader.pages) > 30:
                raise ValueError("Upload a text PDF of up to 30 pages.")
            chunks, characters = [], 0
            for page in reader.pages:
                part = page.extract_text() or ""
                characters += len(part)
                if characters > 50_000:
                    raise ValueError("Extracted text exceeds 50,000 characters.")
                chunks.append(part)
            body = "\n".join(chunks)
        else:
            body = content.decode("utf-8-sig")
        validated = KnowledgeDocument(title=title, source=source, body=body)
    except (PdfReadError, ValueError) as exc:
        raise HTTPException(422, "Supply 40–50,000 extractable characters in a readable document.") from exc
    return ingest_knowledge(validated, db, user)


class AssistantQuestion(Objective):
    previous_question: str | None = Field(None, max_length=1000)


FOLLOW_UP = re.compile(r"^(?:and|also|what about|how about)\b|\b(?:it|that|they|those|this|you said)\b", re.I)


def answer_question(body, db, user, dataset_id):
    question = body.objective.lower()
    if re.fullmatch(r"(?:what is |show me )?(?:the )?latest (?:available )?(?:day-ahead )?(?:electricity )?price[?. ]*", question):
        source = dataset(db, dataset_id, user)
        frame = load_frame(db, source)
        if "price" in frame and frame.price.notna().any():
            values = frame.price.dropna()
            return {"answer": f"The last available delivery price is {values.iloc[-1]:.2f} EUR/MWh at "
                              f"{values.index[-1].isoformat()} [1].",
                    "mode": "database observation",
                    "citations": [{"id": 1, "title": source.source, "source": source.quality.get(
                        "provenance", {}).get("market"), "excerpt": f"Dataset {source.id}, field price"}]}
    documents = db.scalars(select(Document).where(Document.owner == user).limit(100)) if user else []
    history, local_only = [], False
    if FOLLOW_UP.search(body.objective):
        if user:
            previous = db.scalars(select(ConversationTurn).where(
                ConversationTurn.owner == user, ConversationTurn.dataset_id == dataset_id,
            ).order_by(ConversationTurn.created_at.desc(), ConversationTurn.id.desc()).limit(2)).all()
            for turn in reversed(previous):
                history.append(turn.question[:350])
                citations = turn.response.get("citations", [])
                if not citations or any(citation.get("private") or not citation.get("source") for citation in citations):
                    local_only = True
        elif body.previous_question:
            history.append(body.previous_question[:350])
    return extract_answer(body.objective, ((doc.title, doc.source, doc.body) for doc in documents),
                          generate=True, history=history, local_only=local_only, use_vectors=not local_only)


@app.post("/api/assistant")
def assistant(body: AssistantQuestion, db: DB, user: Owner, dataset_id: str = DEMO):
    if user:
        dataset(db, dataset_id, user)
    result = answer_question(body, db, user, dataset_id)
    if user:
        db.add(ConversationTurn(id=str(uuid4()), owner=user, dataset_id=dataset_id,
                                question=body.objective, response=result))
        db.commit()
    return result


@app.get("/api/assistant/history")
def assistant_history(db: DB, user: Owner, dataset_id: str = DEMO, limit: int = Query(30, ge=1, le=100)):
    if not user:
        return []
    dataset(db, dataset_id, user)
    items = db.scalars(select(ConversationTurn).where(
        ConversationTurn.owner == user, ConversationTurn.dataset_id == dataset_id,
    ).order_by(ConversationTurn.created_at.desc()).limit(limit))
    return [{"question": item.question, **item.response} for item in items]


@app.get("/api/evaluation")
def evaluation(use_vectors: bool = False):
    return evaluate(use_vectors)
