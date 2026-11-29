import pytest
from fastapi.testclient import TestClient

from app import public_demo


@pytest.fixture
def client():
    public_demo.windows.clear()
    public_demo.global_window.clear()
    public_demo.daily_window.clear()
    with TestClient(public_demo.app) as instance:
        yield instance


def test_dashboards_and_precomputed_runs(client):
    assert client.get("/api/health").json()["public_demo"]
    market = client.get("/api/datasets/de-lu-historical/market?limit=10&tail=true").json()
    assert market["total"] == 1440 and len(market["rows"]) == 10
    assert client.get("/api/datasets/de-lu-historical/eda").status_code == 200
    assert {run["kind"] for run in client.get("/api/runs").json()} == {"forecast", "backtest", "workflow", "scenario"}
    forecast = client.get("/api/runs/forecast").json()
    assert forecast["result"]["explanations"]["xgboost"]["summary"]
    assert "Precomputed" in forecast["events"][0]
    assert client.get("/api/runs/backtest").json()["result"]["risk"]
    for fmt in ("md", "json", "csv", "pdf"):
        assert client.get("/api/runs/forecast/report", params={"format": fmt}).status_code == 200


def test_public_restrictions_and_quota(client, monkeypatch):
    for path in ("/api/auth/register", "/api/datasets/upload", "/api/datasets/import",
                 "/api/knowledge/upload", "/api/datasets/de-lu-historical/forecast", "/api/runs/forecast/cancel"):
        assert client.post(path).status_code == 403
    assert client.get("/docs").status_code == 404
    assert client.get("/api/datasets/de-lu-historical/eda?runtime=r").status_code == 403
    assert client.post("/api/assistant", content="hello").status_code == 415
    assert client.post("/api/assistant", json={"objective": "a" * 4096}).status_code == 413
    monkeypatch.setattr(public_demo, "limit_per_minute", 2)
    monkeypatch.setattr(public_demo, "extract_answer", lambda *args, **kwargs: {"citations": [{"id": 1}]})
    for _ in range(2):
        assert client.post("/api/assistant", json={"objective": "What is residual load?"}).json()["citations"]
    response = client.post("/api/assistant", json={"objective": "What is residual load?"})
    assert response.status_code == 429 and response.headers["retry-after"] == "60"
