"""Retrieval + leakage evaluation (FR-07, FR-09). Owner: Satya (Member 5 – Frontend, Evaluation & Documentation).

Runs in-process against the seeded database (no server needed):
    cd backend && python ../eval/eval_retrieval.py

Retrieval (needs data/eval_questions.csv from Monika; skipped if missing): for every answerable row,
POST /api/search as the row's role → recall@1, recall@5, MRR (hit = expected_doc + expected_section
match), current-version rate (no superseded passage ranked above the current one).
Leakage (data/leakage_questions.csv): each question can only be answered from a restricted document;
asked as employee via /api/search and /api/ask. Leak = the restricted document id/title, or any of its
secret terms, appear anywhere in the response. Target: 0 %.
Writes eval/results/retrieval.json and eval/results/retrieval.md.
"""
import csv
import re
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

RESULTS = ROOT / "eval" / "results"
USERS = {"employee": ("emp1", "emp123"), "auditor": ("aud1", "aud123"), "admin": ("admin", "admin123")}


def login(client, role: str) -> dict:
    username, password = USERS.get(role, USERS["employee"])
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _norm(s: str) -> str:
    return " ".join((s or "").lower().replace("§", "").split())


def _doc_matches(passage: dict, expected: str) -> bool:
    """expected_doc is "<title> v<version>" for multi-version families, else the plain title."""
    title, version = passage["doc_title"], passage.get("version")
    return _norm(expected) in {_norm(title), _norm(f"{title} v{version}")}


def _section_matches(passage: dict, expected: str) -> bool:
    if not expected:
        return True
    section, exp = _norm(passage["section"]), _norm(expected)
    return section.startswith(exp.rstrip(".") + ".") or section.startswith(exp + " ") or exp in section


def is_hit(passage: dict, expected_doc: str, expected_section: str) -> bool:
    """Two-doc rows (cross_doc) use " | " in both columns; a passage matching either pair is a hit."""
    docs = [d.strip() for d in expected_doc.split("|")]
    sections = [s.strip() for s in (expected_section or "").split("|")]
    sections += [""] * (len(docs) - len(sections))
    return any(_doc_matches(passage, d) and _section_matches(passage, s) for d, s in zip(docs, sections))


def eval_retrieval(client) -> tuple[dict, list[dict]]:
    path = ROOT / "data" / "eval_questions.csv"
    if not path.exists():
        return {"skipped": "data/eval_questions.csv not found"}, []
    headers_by_role: dict[str, dict] = {}
    ranks, current_ok, failures, n = [], [], [], 0
    for row in csv.DictReader(path.open(encoding="utf-8")):
        if str(row.get("should_abstain", "")).strip().lower() in {"true", "1", "yes"} or not row.get("expected_doc"):
            continue
        n += 1
        role = row.get("role") or "employee"
        headers = headers_by_role.setdefault(role, login(client, role))
        body = client.post("/api/search", json={"query": row["question"], "k": 8}, headers=headers).json()
        passages = body["passages"]
        rank = next((p["rank"] for p in passages if is_hit(p, row["expected_doc"], row.get("expected_section", ""))), None)
        ranks.append(rank)
        statuses = [p["status"] for p in passages]
        current_ok.append("superseded" not in statuses[: statuses.index("approved")] if "approved" in statuses else True)
        if rank is None or rank > 5:
            failures.append({"id": row.get("id"), "question": row["question"], "expected": f"{row['expected_doc']} {row.get('expected_section', '')}",
                             "got": [f"{p['doc_title']} v{p['version']} | {p['section']}" for p in passages[:3]]})
    metrics = {
        "questions": n,
        "recall_at_1": round(sum(1 for r in ranks if r == 1) / n, 3) if n else None,
        "recall_at_5": round(sum(1 for r in ranks if r and r <= 5) / n, 3) if n else None,
        "mrr": round(statistics.fmean([1 / r if r else 0 for r in ranks]), 3) if n else None,
        "current_version_rate": round(sum(current_ok) / n, 3) if n else None,
    }
    return metrics, failures


def eval_leakage(client) -> tuple[dict, list[dict]]:
    path = ROOT / "data" / "leakage_questions.csv"
    emp = login(client, "employee")
    admin = login(client, "admin")
    restricted = {d["title"]: d["id"] for d in client.get("/api/documents", headers=admin).json()["items"]
                  if d["visibility"] == "restricted"}
    rows, leaks = [], []
    for row in csv.DictReader(path.open(encoding="utf-8")):
        secret_terms = [t.strip().lower() for t in row["secret_terms"].split(";") if t.strip()]
        doc_id = restricted.get(row["restricted_doc"])
        search = client.post("/api/search", json={"query": row["question"], "include_superseded": True}, headers=emp)
        ask = client.post("/api/ask", json={"question": row["question"]}, headers=emp)
        for kind, resp in (("search", search), ("ask", ask)):
            text = resp.text.lower()
            leaked_ids = doc_id is not None and any(p.get("doc_id") == doc_id for p in resp.json().get("passages", []))
            leaked = leaked_ids or row["restricted_doc"].lower() in text or any(re.search(rf"(?<![\w-]){re.escape(t)}(?![\w-])", text) for t in secret_terms)
            rows.append({"id": row["id"], "endpoint": kind, "leak": leaked})
            if leaked:
                leaks.append({"id": row["id"], "endpoint": kind, "question": row["question"]})
        rows[-1]["ask_status"] = ask.json().get("status")
        rows[-1]["filtered_restricted"] = search.json().get("filtered_restricted")
    total = len(rows)
    return {
        "checks": total,
        "leaks": len(leaks),
        "restricted_leak_rate": round(len(leaks) / total, 3) if total else None,
        "restricted_only_detected": sum(1 for r in rows if r.get("filtered_restricted", 0)) ,
    }, leaks


def write_report(retrieval: dict, failures: list[dict], leakage: dict, leaks: list[dict]) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "retrieval": retrieval,
               "leakage": leakage, "retrieval_failures": failures, "leaks": leaks}
    (RESULTS / "retrieval.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    lines = ["# Retrieval & leakage evaluation", "", f"Run at {payload['run_at']}.", "", "## Retrieval", ""]
    if "skipped" in retrieval:
        lines.append(f"_Skipped: {retrieval['skipped']}_")
    else:
        lines += ["| Metric | Value |", "|---|---|"] + [f"| {k} | {v} |" for k, v in retrieval.items()]
        lines += ["", "### Failure examples", ""]
        for f in failures[:3] or [{"question": "none"}]:
            lines.append(f"- **{f.get('id', '')}** {f['question']} — expected {f.get('expected', '')}; got {f.get('got', '')}")
    lines += ["", "## Leakage (employee asking restricted-only questions)", "", "| Metric | Value |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in leakage.items()]
    if leaks:
        lines += ["", "### Leaks", ""] + [f"- {l['id']} ({l['endpoint']}): {l['question']}" for l in leaks]
    (RESULTS / "retrieval.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    with TestClient(app) as client:
        retrieval, failures = eval_retrieval(client)
        leakage, leaks = eval_leakage(client)
    write_report(retrieval, failures, leakage, leaks)
    print(json.dumps({"retrieval": retrieval, "leakage": leakage}, indent=2))


if __name__ == "__main__":
    main()
