from datetime import datetime, timedelta, timezone
import io

import pandas as pd
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.forecasting.engine import compare, features
from app.main import app, claim_job
from app.repositories.store import Base, Run, engine
from app.validation.evaluation import WIND_DEMAND_QUESTION
from app.services.knowledge import extract_answer
from test_research import sample_series, wait


def test_original_question_has_market_and_wind_evidence():
    result = extract_answer(WIND_DEMAND_QUESTION, use_vectors=False)
    assert any("wiki-article/5884/5840" in c["source"] for c in result["citations"])
    assert "expected wind" in result["answer"] and "electricity demand" in result["answer"]


def test_extended_residual_respects_availability():
    frame = sample_series().assign(demand=60000, wind=12000, solar=8000, temperature=4.)
    predictors = features(frame, "price", 36, extended=True)
    decision = 800
    frame.iloc[decision - 59:, frame.columns.get_loc("wind")] = 40000
    frame.iloc[decision - 59:, frame.columns.get_loc("temperature")] = -20
    changed = features(frame, "price", 36, extended=True)
    pd.testing.assert_frame_equal(predictors.iloc[:decision+1], changed.iloc[:decision+1])


def test_compare_recommends_using_calibration_only():
    frame = sample_series()
    result = compare(frame, trees=10)
    assert len(result["comparison"]) == 7
    assert result["recommended_model"] == min(result["comparison"], key=lambda row: row["calibration_mae"])["model"]
    assert 0 <= result["metrics"]["interval_coverage"] <= 1


def test_expired_job_is_reclaimed_once():
    Base.metadata.create_all(engine)
    when = datetime.now(timezone.utc) - timedelta(seconds=1)
    with Session(engine) as db:
        db.add(Run(id="recovery-regression", owner="", dataset_id="de-lu-historical", kind="forecast",
                   state="running", attempts=1, lease_until=when, payload={"config": {}, "events": []}))
        db.commit()
        assert claim_job(db) == ("recovery-regression", 2)
        item = db.get(Run, "recovery-regression")
        item.lease_until = when
        db.commit()
        assert claim_job(db) is None
        assert db.get(Run, "recovery-regression").state == "failed"


def test_full_graph_pdf_and_cancel(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("QDRANT_URL", raising=False)
    with TestClient(app) as client:
        path = "/api/datasets/de-lu-historical/workflow"
        objective = "Analyze price drivers, compare forecasting models and generate a strategy risk report."
        pending = client.post(path, json={"objective": objective, "require_approval": True}).json()["id"]
        assert client.post(f"/api/runs/{pending}/cancel").json()["state"] == "cancelled"
        run_id = client.post(path, json={"objective": objective}).json()["id"]
        result = wait(client, run_id)
        assert result["market_sources"] and result["comparisons"] and result["settlement"]["risk"]
        assert not result["failures"]
        pdf = client.get(f"/api/runs/{run_id}/report?format=pdf")
        assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
        content = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf.content)).pages)
        assert "EnergyQuant AI" in content and "Dataset and quality" in content and "Source" in content


def test_gate_filter_uses_local_previous_day_and_excludes_late_decisions():
    from app.trading.backtest import gate_close, simulate

    winter = pd.Timestamp("2020-01-10T22:00:00Z")
    summer = pd.Timestamp("2020-07-10T22:00:00Z")
    assert gate_close(winter).tz_convert("UTC").hour == 11
    assert gate_close(summer).tz_convert("UTC") == pd.Timestamp("2020-07-10T10:00:00Z")
    result = {"target": "price", "lead_hours": 24, "observation_delay_hours": 24, "rows": [
        {"timestamp": "2020-01-10T01:00:00Z", "prediction": 10., "actual": 10., "baseline": 0.},
        {"timestamp": winter.isoformat(), "prediction": 10., "actual": 10., "baseline": 0.},
    ]}
    filtered = simulate(result, sample_series(), enforce_gate=True)
    assert len(filtered["trades"]) == 1
    assert filtered["execution"]["decisions_at_or_after_gate"] == 1
