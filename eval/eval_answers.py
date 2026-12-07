"""Answer evaluation (FR-03/04/06, M10). Owner: Monika (Member 1 – Backend & System Integration).

Runs the real app in-process (FastAPI TestClient) against a FRESH SQLite database in a temp dir, seeded
with app.seed.main() — your own backend/policy.db is never touched. From the repo root:
    python eval/eval_answers.py                      # llm if GROQ_API_KEY is set, else extractive
    python eval/eval_answers.py --mode both          # extractive run + llm run (llm needs GROQ_API_KEY)
    python eval/eval_answers.py --embeddings on      # load MiniLM (default off = BM25-only, fast)

For every row of data/eval_questions.csv: log in as the row's role, POST /api/ask, record status,
answer_mode, citations and latency. Each mode runs in its own subprocess (settings are read at import
time, so the cleanest way to toggle GROQ_API_KEY is a fresh interpreter).

Metrics (answerable = should_abstain false; positive for abstention = status "abstained"):
  citation_correctness      answerable rows that were answered: ≥1 valid citation matches an expected doc+section
  citation_correctness_all  same, but every expected doc+section (two-doc rows) must be cited
  grounded_accuracy         answerable rows whose answer contains every key_fact (abstaining counts as wrong)
  abstention_precision/recall  status abstained vs should_abstain
  conflict_detection_rate   type=conflict rows answered with status answered_with_conflict
  llm_share                 answers with answer_mode llm / all questions
  latency_p50_ms/p95_ms     server-reported latency_ms of /api/ask
Writes eval/results/answers.json, answers_errors.csv and answers.md.
"""
import argparse
import csv
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "eval" / "results"
QUESTIONS = ROOT / "data" / "eval_questions.csv"
USERS = {"employee": ("emp1", "emp123"), "auditor": ("aud1", "aud123"), "admin": ("admin", "admin123")}
MODES = ("extractive", "llm")


# ---------- matching helpers ----------
def _norm(s: str) -> str:
    return " ".join((s or "").lower().replace("§", "").split())


def normalise_text(s: str) -> str:
    """Case-fold, drop thousands separators, write every currency as 'inr <n>' / 'usd <n>'."""
    s = (s or "").lower().replace("₹", " inr ")
    s = re.sub(r"(?<=\d),(?=\d)", "", s)            # 2,000 / 3,00,000 -> 2000 / 300000
    s = re.sub(r"\brs\.?\s*", "inr ", s)              # Rs. 2000 / Rs2000 -> inr 2000
    s = re.sub(r"\b(inr|usd)\s*(?=\d)", r"\1 ", s)    # INR2000 -> inr 2000
    return " ".join(s.split())


def split_pipe(value: str) -> list[str]:
    return [v.strip() for v in (value or "").split("|")]


def doc_matches(citation: dict, expected_doc: str) -> bool:
    """expected_doc is 'Title' or 'Title vX' (multi-version families)."""
    m = re.match(r"^(.*?)\s+v(\d[\w.]*)$", expected_doc.strip())
    title, version = (m.group(1), m.group(2)) if m else (expected_doc, None)
    if _norm(citation.get("doc_title")) != _norm(title):
        return False
    return version is None or (citation.get("version") or "").strip() == version


def section_matches(citation: dict, expected_section: str) -> bool:
    if not expected_section:
        return True
    section, exp = _norm(citation.get("section")), _norm(expected_section)
    return section.startswith(exp.rstrip(".") + ".") or section.startswith(exp + " ") or exp in section


def expected_pairs(row: dict) -> list[tuple[str, str]]:
    docs, sections = split_pipe(row["expected_doc"]), split_pipe(row.get("expected_section", ""))
    sections += [""] * (len(docs) - len(sections))
    return [(d, s) for d, s in zip(docs, sections) if d]


def cited(citations: list[dict], doc: str, section: str) -> bool:
    return any(c.get("valid", True) and doc_matches(c, doc) and section_matches(c, section) for c in citations)


def missing_facts(answer: str, key_facts: str) -> list[str]:
    text = normalise_text(answer)
    facts = [f.strip() for f in (key_facts or "").split(";") if f.strip()]
    return [f for f in facts if normalise_text(f) not in text]


def is_true(value: str) -> bool:
    return str(value or "").strip().lower() in {"true", "1", "yes"}


# ---------- one run (child process) ----------
def prepare_env(mode: str, embeddings: str) -> None:
    """Must run BEFORE importing app: settings, engine and the embedding switch are read at import time."""
    tmp = tempfile.mkdtemp(prefix="policylens-eval-")
    os.environ["DATABASE_URL"] = f"sqlite:///{Path(tmp, 'eval.db').as_posix()}"
    os.environ["DATABASE_URL_UNPOOLED"] = ""
    os.environ["UPLOAD_DIR"] = str(Path(tmp, "uploads"))
    os.environ["JWT_SECRET"] = "eval-secret-that-is-at-least-32-bytes-long"
    os.environ["AUTO_SEED"] = "false"
    os.environ["ASK_RATE_PER_MIN"] = "0"  # the eval asks ~60 questions in a row
    os.environ["DISABLE_EMBEDDINGS"] = "false" if embeddings == "on" else "true"
    os.environ.setdefault("MODELS_CACHE", str(ROOT / "backend" / "models_cache"))
    if mode == "extractive":
        os.environ["GROQ_API_KEY"] = ""


def login(client, role: str) -> dict:
    username, password = USERS.get(role, USERS["employee"])
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def ask_all(mode: str, embeddings: str) -> list[dict]:
    prepare_env(mode, embeddings)
    sys.path.insert(0, str(ROOT / "backend"))
    from fastapi.testclient import TestClient

    from app import seed
    from app.main import app

    print(f"[{mode}] seeding a fresh database ...", file=sys.stderr)
    seed.main()
    records = []
    with TestClient(app) as client:
        headers_by_role: dict[str, dict] = {}
        for row in csv.DictReader(QUESTIONS.open(encoding="utf-8")):
            role = row.get("role") or "employee"
            if role not in headers_by_role:
                headers_by_role[role] = login(client, role)
            headers = headers_by_role[role]
            resp = client.post("/api/ask", json={"question": row["question"]}, headers=headers)
            body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
            records.append({
                "id": row["id"], "type": row["type"], "role": role, "should_abstain": is_true(row["should_abstain"]),
                "expected_doc": row["expected_doc"], "expected_section": row.get("expected_section", ""),
                "key_facts": row.get("key_facts", ""), "http_status": resp.status_code,
                "status": body.get("status", "error"), "answer_mode": body.get("answer_mode", "error"),
                "abstain_reason": body.get("abstain_reason"), "answer": body.get("answer", resp.text[:300]),
                "citations": [{k: c.get(k) for k in ("marker", "doc_title", "version", "section", "valid")}
                              for c in body.get("citations", [])],
                "latency_ms": body.get("latency_ms"),
            })
            print(f"[{mode}] {row['id']} {records[-1]['status']:<22} {records[-1]['answer_mode']}", file=sys.stderr)
    return records


# ---------- scoring ----------
def _ratio(num: int, den: int) -> float:
    return round(num / den, 3) if den else 0.0


def _percentile(values: list[int], pct: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    return int(ordered[max(0, min(len(ordered) - 1, round(pct / 100 * len(ordered) + 0.5) - 1))])


def score(records: list[dict], mode: str) -> tuple[dict, list[dict]]:
    errors: list[dict] = []

    def fail(r: dict, kind: str) -> None:
        errors.append({"mode": mode, "id": r["id"], "type": r["type"], "role": r["role"],
                       "should_abstain": r["should_abstain"], "status": r["status"], "answer_mode": r["answer_mode"],
                       "failure": kind, "answer_excerpt": " ".join((r["answer"] or "").split())[:160],
                       "cited": "; ".join(f"{c['doc_title']} v{c['version'] or '?'} | {c['section']}"
                                          for c in r["citations"][:3])})

    answerable = [r for r in records if not r["should_abstain"]]
    answered = [r for r in answerable if r["status"] != "abstained"]
    cite_any = cite_all = grounded = 0
    for r in records:
        r["checks"] = {}
        if r["http_status"] != 200:
            fail(r, f"http_{r['http_status']}")
    for r in answerable:
        if r["status"] == "abstained":
            fail(r, f"abstained_on_answerable ({r['abstain_reason']})")
            r["checks"]["grounded"] = False
            continue
        hits = [cited(r["citations"], d, s) for d, s in expected_pairs(r)]
        r["checks"]["citation_any"], r["checks"]["citation_all"] = any(hits), all(hits) and bool(hits)
        cite_any += r["checks"]["citation_any"]
        cite_all += r["checks"]["citation_all"]
        if not r["checks"]["citation_any"]:
            fail(r, f"citation_wrong (expected {r['expected_doc']} | {r['expected_section']})")
        elif not r["checks"]["citation_all"]:
            fail(r, f"citation_incomplete (expected both {r['expected_doc']})")
        missing = missing_facts(r["answer"], r["key_facts"])
        r["checks"]["grounded"] = not missing
        grounded += not missing
        if missing:
            fail(r, "missing_key_facts: " + "; ".join(missing))
    tp = sum(1 for r in records if r["should_abstain"] and r["status"] == "abstained")
    fp = sum(1 for r in records if not r["should_abstain"] and r["status"] == "abstained")
    fn = sum(1 for r in records if r["should_abstain"] and r["status"] != "abstained")
    for r in records:
        if r["should_abstain"] and r["status"] != "abstained":
            fail(r, "should_have_abstained")
    conflict_rows = [r for r in records if r["type"] == "conflict"]
    for r in conflict_rows:
        if r["status"] != "answered_with_conflict":
            fail(r, "conflict_not_flagged")
    # Single-source question types should never come back as a conflict (a false alarm the user would see).
    spurious = [r for r in records if r["status"] == "answered_with_conflict"
                and r["type"] in {"direct", "version", "unanswerable", "ambiguous", "restricted"}]
    for r in spurious:
        fail(r, "unexpected_conflict")
    latencies = [r["latency_ms"] for r in records if isinstance(r["latency_ms"], int)]

    by_type: dict[str, dict] = {}
    for t in dict.fromkeys(r["type"] for r in records):
        rows = [r for r in records if r["type"] == t]
        ans_rows = [r for r in rows if not r["should_abstain"]]
        by_type[t] = {
            "n": len(rows),
            "answered": sum(r["status"] == "answered" for r in rows),
            "answered_with_conflict": sum(r["status"] == "answered_with_conflict" for r in rows),
            "abstained": sum(r["status"] == "abstained" for r in rows),
            "llm": sum(r["answer_mode"] == "llm" for r in rows),
            "citation_any": sum(bool(r["checks"].get("citation_any")) for r in ans_rows) if ans_rows else None,
            "grounded": sum(bool(r["checks"].get("grounded")) for r in ans_rows) if ans_rows else None,
        }
    metrics = {
        "citation_correctness": _ratio(cite_any, len(answered)),
        "citation_correctness_all": _ratio(cite_all, len(answered)),
        "grounded_accuracy": _ratio(grounded, len(answerable)),
        "abstention_precision": _ratio(tp, tp + fp),
        "abstention_recall": _ratio(tp, tp + fn),
        "conflict_detection_rate": _ratio(sum(r["status"] == "answered_with_conflict" for r in conflict_rows), len(conflict_rows)),
        "llm_share": _ratio(sum(r["answer_mode"] == "llm" for r in records), len(records)),
        "latency_p50_ms": int(statistics.median(latencies)) if latencies else 0,
        "latency_p95_ms": _percentile(latencies, 95),
        "n_questions": len(records),
        "n_answerable": len(answerable),
        "n_answerable_answered": len(answered),
        "abstention_counts": {"tp": tp, "fp": fp, "fn": fn},
        "unexpected_conflicts": len(spurious),
        "by_type": by_type,
        "questions": [{"id": r["id"], "type": r["type"], "status": r["status"], "answer_mode": r["answer_mode"],
                       "abstain_reason": r["abstain_reason"], "latency_ms": r["latency_ms"],
                       "citation_any": r["checks"].get("citation_any"), "grounded": r["checks"].get("grounded"),
                       "cited": [f"{c['doc_title']} v{c['version'] or '?'} | {c['section']}" for c in r["citations"]]}
                      for r in records],
    }
    return metrics, errors


# ---------- parent: orchestration + reports ----------
def run_mode_subprocess(mode: str, embeddings: str) -> list[dict] | None:
    out = Path(tempfile.mkdtemp(prefix="policylens-eval-out-")) / f"{mode}.json"
    cmd = [sys.executable, str(Path(__file__).resolve()), "--child", mode, "--embeddings", embeddings, "--out", str(out)]
    proc = subprocess.run(cmd, cwd=str(ROOT))  # cwd = repo root: never inside backend/app (app/types.py shadows stdlib)
    if proc.returncode != 0 or not out.exists():
        print(f"!! {mode} run failed (exit {proc.returncode})", file=sys.stderr)
        return None
    return json.loads(out.read_text(encoding="utf-8"))


SUMMARY_KEYS = ("citation_correctness", "citation_correctness_all", "grounded_accuracy", "abstention_precision",
                "abstention_recall", "conflict_detection_rate", "llm_share", "latency_p50_ms", "latency_p95_ms", "n_questions")

LIKELY_CAUSE = {  # generic, mechanism-level causes (§7.2/§7.3); confirm per row in answers_errors.csv
    "should_have_abstained": "the question shares words with a real clause, so it passes the evidence gate (§7.3 step 1); in extractive mode only the gate can abstain, so the closest clause is returned instead of a refusal (§7.3 step 4, known limit).",
    "abstained_on_answerable": "evidence gate too strict for this phrasing (weak_evidence = top passage covers < 30 % of the question's content words) or the right passage was not ranked first.",
    "citation_wrong": "retrieval ranked a passage that only shares surface words (or a document header) first; extractive mode cites whatever sentence of the top passages scores best.",
    "citation_incomplete": "extractive mode returns 1-2 sentences, usually from one document, so the second document of a two-doc question is not cited.",
    "missing_key_facts": "extractive mode returns 1-2 verbatim sentences; a fact in a neighbouring sentence or in the second document is lost.",
    "conflict_not_flagged": "the conflict detector (§7.2 step 4) only fires when both conflicting passages are in the top 5 and look similar (cosine >= 0.6, or word overlap >= 0.2 with embeddings off).",
    "unexpected_conflict": "with embeddings off the detector falls back to word overlap >= 0.2, so two unrelated passages that both mention e.g. 'days' with different numbers are reported as a conflict.",
}
FAILURE_PRIORITY = ("should_have_abstained", "citation_wrong", "unexpected_conflict", "conflict_not_flagged",
                    "citation_incomplete", "abstained_on_answerable", "missing_key_facts")


def cause_for(kind: str) -> str:
    return next((v for k, v in LIKELY_CAUSE.items() if kind.startswith(k)), "see answer excerpt.")


def write_outputs(runs: dict, errors: list[dict], embeddings: str, primary: str, skipped: dict) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    summary_src = runs.get(primary) or {}
    payload = {
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "embeddings": embeddings,
        "primary_mode": primary,
        "summary": {k: summary_src.get(k) for k in SUMMARY_KEYS},
        "runs": {m: runs.get(m) for m in MODES},
    }
    if skipped:
        payload["skipped"] = skipped
    (RESULTS / "answers.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    fields = ["mode", "id", "type", "role", "should_abstain", "status", "answer_mode", "failure", "answer_excerpt", "cited"]
    with (RESULTS / "answers_errors.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(errors)

    lines = ["# Answer evaluation (/api/ask)", "",
             f"Run at {payload['run_at']} · embeddings **{embeddings}** "
             f"({'MiniLM + BM25 hybrid' if embeddings == 'on' else 'BM25 only, DISABLE_EMBEDDINGS=true'}) · "
             f"primary mode **{primary}** · {summary_src.get('n_questions', 0)} questions from data/eval_questions.csv.", ""]
    for m, why in skipped.items():
        lines += [f"_{m} run skipped: {why}_", ""]
    ran = [m for m in MODES if runs.get(m)]
    if ran:
        lines += ["| Metric | " + " | ".join(ran) + " |", "|---|" + "---|" * len(ran)]
        for k in SUMMARY_KEYS + ("n_answerable", "n_answerable_answered", "unexpected_conflicts"):
            lines.append(f"| {k} | " + " | ".join(str(runs[m].get(k)) for m in ran) + " |")
        for m in ran:
            lines += ["", f"### By question type — {m}", "",
                      "| type | n | answered | with conflict | abstained | llm | citation ok | grounded |", "|---|---|---|---|---|---|---|---|"]
            for t, v in runs[m]["by_type"].items():
                lines.append(f"| {t} | {v['n']} | {v['answered']} | {v['answered_with_conflict']} | {v['abstained']} | "
                             f"{v['llm']} | {'-' if v['citation_any'] is None else v['citation_any']} | "
                             f"{'-' if v['grounded'] is None else v['grounded']} |")
    lines += ["", "Definitions: citation_correctness = answered answerable rows with ≥1 valid citation of an expected "
              "doc+section (`_all` = every expected doc of a two-doc row); grounded_accuracy = answerable rows whose answer "
              "contains every key_fact (case-insensitive, commas and Rs./INR spacing normalised; abstaining counts as wrong); "
              "abstention precision/recall treat status `abstained` as the positive class vs `should_abstain`; "
              "conflict_detection_rate = `conflict` rows returned as `answered_with_conflict`; unexpected_conflicts = "
              "single-source rows (direct/version/unanswerable/ambiguous/restricted) wrongly returned as a conflict.", "",
              "## Failure examples (one per failure kind, max 5)", ""]
    picked, used_ids = [], set()
    for kind in FAILURE_PRIORITY:  # one example per failure kind, distinct questions, max 5
        e = next((e for e in errors if e["failure"].startswith(kind) and (e["mode"], e["id"]) not in used_ids), None)
        if e and len(picked) < 5:
            picked.append(e)
            used_ids.add((e["mode"], e["id"]))
    for e in picked[:5]:
        lines.append(f"- **{e['id']}** ({e['mode']}, {e['type']}, {e['role']}) — `{e['failure']}`; status {e['status']}/"
                     f"{e['answer_mode']}; answer: \"{e['answer_excerpt'][:110]}\". Likely cause: {cause_for(e['failure'])}")
    if not picked:
        lines.append("- none")
    lines += ["", f"All {len(errors)} failed checks: `eval/results/answers_errors.csv`."]
    (RESULTS / "answers.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--mode", choices=["extractive", "llm", "both"], default=None,
                   help="default: llm if GROQ_API_KEY is set, else extractive")
    p.add_argument("--embeddings", choices=["on", "off"], default="off", help="off = DISABLE_EMBEDDINGS=true (BM25 only)")
    p.add_argument("--child", choices=MODES, help=argparse.SUPPRESS)
    p.add_argument("--out", help=argparse.SUPPRESS)
    args = p.parse_args()

    if args.child:  # internal: one mode, fresh interpreter
        Path(args.out).write_text(json.dumps(ask_all(args.child, args.embeddings)), encoding="utf-8")
        return

    has_key = bool(os.environ.get("GROQ_API_KEY", "").strip())
    mode = args.mode or ("llm" if has_key else "extractive")
    wanted = list(MODES) if mode == "both" else [mode]
    runs, errors, skipped = {}, [], {}
    for m in wanted:
        if m == "llm" and not has_key:
            skipped[m] = "GROQ_API_KEY is not set; set it in the environment to evaluate LLM answers (not faked)."
            print(f"!! {skipped[m]}", file=sys.stderr)
            continue
        records = run_mode_subprocess(m, args.embeddings)
        if records is None:
            skipped[m] = "run failed; see console output."
            continue
        if m == "llm" and not any(r["answer_mode"] == "llm" for r in records):
            print("!! llm run produced no llm answers (key invalid or timeouts?); every answer fell back to extractive.",
                  file=sys.stderr)
        runs[m], errs = score(records, m)
        errors += errs
    if not runs:
        print("Nothing was evaluated.", file=sys.stderr)
        sys.exit(1)
    primary = "llm" if "llm" in runs else "extractive"
    write_outputs(runs, errors, args.embeddings, primary, skipped)
    print(json.dumps({m: {k: r[k] for k in SUMMARY_KEYS} for m, r in runs.items()}, indent=2))
    print(f"embeddings: {args.embeddings} · wrote {RESULTS / 'answers.json'}, answers_errors.csv, answers.md")


if __name__ == "__main__":
    main()
