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


def test_rejected_prose_can_return_reviewed_public_excerpts(client, monkeypatch):
    from app.rag import generation
    from app.services import knowledge
    from app.validation.rag_cases import WIND_DEMAND_QUESTION

    monkeypatch.setenv("GROQ_API_KEY", "test-placeholder")
    monkeypatch.setenv("GROQ_MODEL", "test-placeholder")
    monkeypatch.setattr(knowledge, "synthesize", lambda *_: generation.Synthesis("verification_rejected"))

    def review(_prompt, payload, schema):
        assert schema is generation.ExtractSelection
        if payload["question"] == WIND_DEMAND_QUESTION:
            return schema(passage_ids=[next(c["id"] for c in payload["passages"] if
                                            "Higher expected electricity demand" in c["text"])])
        return schema(passage_ids=[])

    monkeypatch.setattr(generation, "completion", review)
    answer = client.post("/api/assistant", json={"objective": WIND_DEMAND_QUESTION}).json()
    assert answer["mode"] == "extractive fallback"
    assert answer["diagnostics"]["verification"] == "verification_rejected"
    assert answer["claims"] == []
    citation, = answer["citations"]
    assert answer["answer"] == citation["excerpt"] + " [1]"
    assert "5884/5840" in citation["source"]
    unsupported = client.post("/api/assistant", json={
        "objective": "Which specific generating unit set the German day-ahead clearing price on 24 March 2031?",
    }).json()
    assert unsupported["mode"] == "abstained" and not unsupported["citations"]


def test_excerpt_selector_fails_closed(monkeypatch):
    from app.rag import generation

    citation = {"id": 1, "excerpt": "Public source text.", "private": False}
    for value in (None, generation.ExtractSelection(passage_ids=[99])):
        monkeypatch.setattr(generation, "completion", lambda *_: value)
        assert not generation.select_excerpts("Question about the market", [citation])
