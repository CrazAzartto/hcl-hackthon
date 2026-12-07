"""GET /api/metrics (§6.15): role check, live counters after /ask calls, eval + baseline files."""
import json

import pytest

from app.routers import metrics as metrics_router
from app.tests.conftest import login
from app.tests.test_ask_api import ask, ensure_corpus


@pytest.fixture(scope="module")
def corpus(client, admin):
    ensure_corpus(client, admin)


@pytest.fixture
def no_files(tmp_path, monkeypatch):
    """Point the metrics endpoint at an empty folder: no eval results, no manual baseline."""
    monkeypatch.setattr(metrics_router, "EVAL_DIR", tmp_path / "results")
    monkeypatch.setattr(metrics_router, "BASELINE_FILE", tmp_path / "manual_baseline.json")
    return tmp_path


def _get(client, headers) -> dict:
    r = client.get("/api/metrics", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_employee_gets_403(client, emp):
    r = client.get("/api/metrics", headers=emp)
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"


def test_auditor_sees_live_counters(client, emp, corpus, no_files):
    aud = login(client, "aud1", "aud123")
    before = _get(client, aud)
    ask(client, emp, "When must travel expense claims be submitted?")
    ask(client, emp, "What colour should the spaceship hangar doors be painted?")
    body = _get(client, aud)

    assert set(body) == {"usage", "modes", "feedback", "latency", "time_to_answer", "offline_eval"}
    assert set(body["usage"]) == {"questions", "answered", "abstained", "with_conflict", "compare"}
    assert body["usage"]["questions"] == before["usage"]["questions"] + 2
    assert body["usage"]["answered"] >= before["usage"]["answered"] + 1
    assert body["usage"]["abstained"] >= before["usage"]["abstained"] + 1
    assert body["modes"]["extractive"] >= 1 and body["modes"]["llm"] == 0  # no key in tests
    assert body["latency"]["p95_ms"] >= body["latency"]["median_ms"] >= 0
    assert abs(body["time_to_answer"]["assisted_median_s"] - body["latency"]["median_ms"] / 1000) < 0.01
    assert body["time_to_answer"]["manual_baseline_median_s"] is None
    assert body["offline_eval"] is None


def test_feedback_counts_and_helpful_rate(client, emp, corpus, no_files):
    query_id = ask(client, emp, "When must travel expense claims be submitted?")["query_id"]
    before = _get(client, login(client, "admin", "admin123"))["feedback"]
    for rating in ("up", "up", "down"):
        r = client.post(f"/api/queries/{query_id}/feedback", json={"rating": rating}, headers=emp)
        assert r.status_code == 201
    fb = _get(client, login(client, "admin", "admin123"))["feedback"]
    assert fb["up"] == before["up"] + 2 and fb["down"] == before["down"] + 1
    assert fb["helpful_rate"] == round(fb["up"] / (fb["up"] + fb["down"]), 2)


def test_eval_files_and_baseline_are_merged(client, corpus, no_files):
    results = no_files / "results"
    results.mkdir()
    (results / "retrieval.json").write_text(json.dumps({
        "run_at": "2026-12-07T07:15:25+00:00",
        "retrieval": {"recall_at_1": 0.7, "recall_at_5": 0.92, "mrr": 0.81, "current_version_rate": 0.95},
        "leakage": {"checks": 20, "restricted_leak_rate": 0.0},
    }), encoding="utf-8")
    (results / "answers.json").write_text(json.dumps({
        "run_at": "2026-12-07T09:00:00+00:00",
        "summary": {"citation_correctness": 0.9, "grounded_accuracy": 0.85, "abstention_precision": 0.9},
    }), encoding="utf-8")
    (no_files / "manual_baseline.json").write_text(json.dumps({"samples_s": [120, 140], "median_s": 130}),
                                                    encoding="utf-8")

    body = _get(client, login(client, "aud1", "aud123"))
    ev = body["offline_eval"]
    assert ev["run_at"] == "2026-12-07T09:00:00+00:00"  # the later of the two runs
    assert ev["recall_at_5"] == 0.92 and ev["mrr"] == 0.81 and ev["current_version_rate"] == 0.95
    assert ev["restricted_leak_rate"] == 0.0 and ev["citation_correctness"] == 0.9
    assert ev["abstention_recall"] is None  # key missing → null, not an error
    assert body["time_to_answer"]["manual_baseline_median_s"] == 130


def test_skipped_retrieval_eval_gives_nulls(client, no_files):
    results = no_files / "results"
    results.mkdir()
    (results / "retrieval.json").write_text(json.dumps({
        "run_at": "2026-12-07T07:15:25+00:00", "retrieval": {"skipped": "no questions"},
        "leakage": {"restricted_leak_rate": 0.0},
    }), encoding="utf-8")
    (no_files / "manual_baseline.json").write_text("{not json", encoding="utf-8")

    body = _get(client, login(client, "admin", "admin123"))
    ev = body["offline_eval"]
    assert ev["run_at"] == "2026-12-07T07:15:25+00:00"
    assert ev["recall_at_5"] is None and ev["mrr"] is None and ev["grounded_accuracy"] is None
    assert ev["restricted_leak_rate"] == 0.0
    assert body["time_to_answer"]["manual_baseline_median_s"] is None


def test_p95_nearest_rank():
    assert metrics_router.p95([]) == 0
    assert metrics_router.p95([100]) == 100
    assert metrics_router.p95(list(range(1, 101))) == 95
    assert metrics_router.p95([10, 20, 30, 1000]) == 1000
