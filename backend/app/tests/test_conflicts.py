"""Conflict detector (versions.detect_conflicts) in BM25-only mode, as the tests and Vercel run it. Owner: Nisarg (Member 4 – Version Management & Compliance)."""
from app.services import versions


def passage(chunk_id, doc_id, title, section, text):
    return {"chunk_id": chunk_id, "doc_id": doc_id, "doc_title": title, "family": title, "version": "1.0",
            "effective_date": "2024-01-01", "status": "approved", "visibility": "internal", "section": section,
            "page_start": 1, "page_end": 1, "text": text, "score_bm25": 5.0, "score_vec": 0.0, "score_rrf": 0.03,
            "rank": chunk_id}


def test_same_rule_different_values_is_a_conflict():
    a = passage(1, 1, "Expense SOP", "3. Meal Limits",
                "Meal expenses are reimbursed up to INR 1,500 per day per employee during business travel.")
    b = passage(2, 2, "Travel Policy", "6. Meals and Allowances",
                "Meal expenses during business travel are reimbursed up to INR 2,000 per day per employee.")
    notes = versions.detect_conflicts([a, b])
    assert len(notes) == 1 and "INR 1,500 vs INR 2,000" in notes[0]["message"]


def test_different_rules_sharing_a_unit_are_not_a_conflict():
    # Real false positive in BM25-only mode: both mention "working days" but are about different things.
    a = passage(1, 1, "Expense SOP", "4. Submission Process",
                "Employees must submit the expense report within 5 working days and the manager approves it.")
    b = passage(2, 2, "Leave Policy", "5. Applying for Leave",
                "Employees must submit the leave request 2 working days ahead and the manager approves it.")
    assert versions.detect_conflicts([a, b]) == []
