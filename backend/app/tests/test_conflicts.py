"""Unit tests for the conflict detector (services/conflicts.py, ARCHITECTURE §7.2 step 4).

Hand-built passages, no database. Similarity is injected (a fake cosine matrix) so the
0.6 gate can be tested without downloading the embedding model; the conftest sets
DISABLE_EMBEDDINGS=true, so the default similarity is "unavailable".
"""
import itertools
from datetime import date

import numpy as np
import pytest

from app.services import conflicts, embeddings
from app.services.conflicts import detect_conflicts, embedding_similarity, extract_mentions
from app.services.versions import _resolve_at

TODAY = date(2026, 6, 1)
_ids = itertools.count(1000)


def passage(doc_id, text, *, rank=1, chunk_id=None, family=None, title=None, version="1.0",
            effective_date="2025-01-01", status="Current", section="4. Meals"):
    family = family or f"FAM-{doc_id}"
    return {
        "chunk_id": chunk_id if chunk_id is not None else next(_ids),
        "doc_id": doc_id, "doc_title": title or family, "family": family, "version": version,
        "effective_date": effective_date, "status": status, "visibility": "internal",
        "section": section, "page_start": None, "page_end": None, "text": text,
        "score_bm25": 1.0, "score_vec": 0.5, "score_rrf": 1 / (60 + rank), "rank": rank,
    }


def similar(value):
    """Fake similarity function: every pair of passages has this cosine."""
    return lambda texts: np.full((len(texts), len(texts)), value, dtype=np.float32)


HIGH = similar(0.9)
LOW = similar(0.5)

# The real Nexora conflict (NX-FIN-002 §5 vs NX-FIN-003 §4), wording as in the dataset.
POLICY_MEALS = "Daily allowances in France:\n- Breakfast: €15\n- Lunch: €25\n- Dinner: €35\n"
GUIDE_FAQ = ("- How much can I spend on meals? Breakfast up to €15 when it is not included in the hotel rate, "
             "lunch up to €25 and dinner up to €30 per person.")


def only_conflicts(notes):
    return [n for n in notes if n["kind"] == "conflict"]


# ------------------------------------------------------------------ value + unit extraction
@pytest.mark.parametrize("text, unit, value", [
    ("Claims within 30 days of travel", "days", 30),
    ("a 30-day deadline", "days", 30),
    ("within 30 calendar days", "days", 30),
    ("paid within 10 business days", "working days", 10),
    ("within 5 working days", "working days", 5),
    ("reported within 24 hours", "hours", 24),
    ("a discount of 15% applies", "%", 15),
    ("a discount of 15 percent applies", "%", 15),
    ("meal limit INR 2,000 per day", "INR", 2000),
    ("meal limit ₹1,500 per day", "INR", 1500),
    ("limit USD 50", "USD", 50),
    ("limit $50", "USD", 50),
    ("limit EUR 35", "EUR", 35),
    ("limit 35 EUR", "EUR", 35),
    ("limit €35", "EUR", 35),
    ("limit 35 €", "EUR", 35),
    ("purchases above €50,000", "EUR", 50000),
])
def test_extracts_value_and_unit(text, unit, value):
    found = extract_mentions(text)
    assert [(m.unit, m.value) for m in found] == [(unit, value)]


def test_numbers_without_units_and_version_numbers_are_ignored():
    assert extract_mentions("Version 2.0 of NX-PUR-002 section 4 lists 3 approvers") == []


def test_each_value_keeps_its_own_describing_words():
    found = {m.value: m.context for m in extract_mentions(GUIDE_FAQ)}
    assert found[25.0] == {"lunch"}
    assert "dinner" in found[30.0] and "lunch" not in found[30.0]


# ------------------------------------------------------------------ core rules
def test_different_values_same_unit_is_a_conflict():
    a = passage(1, POLICY_MEALS, rank=1, title="Travel and Expense Policy", version="3.0", section="5. Meals")
    b = passage(2, GUIDE_FAQ, rank=2, title="Business Travel Booking Guide", version="1.1", section="4. FAQ")
    notes = detect_conflicts([a, b], similarity=HIGH)
    assert len(notes) == 1
    note = notes[0]
    assert set(note) == {"kind", "message", "doc_ids", "chunk_ids"}
    assert note["kind"] == "conflict"
    assert note["doc_ids"] == [1, 2]
    assert note["chunk_ids"] == [a["chunk_id"], b["chunk_id"]]
    assert "€35" in note["message"] and "€30" in note["message"]
    assert "Travel and Expense Policy v3.0, 5. Meals" in note["message"]
    assert "Business Travel Booking Guide v1.1, 4. FAQ" in note["message"]
    # only the dinner values disagree; breakfast and lunch agree and are not reported
    assert "€25" not in note["message"] and "€15" not in note["message"]


def test_same_values_same_unit_is_not_a_conflict():
    a = passage(1, "Expense claims must be submitted within 30 days of travel.", rank=1)
    b = passage(2, "Submit expense claims within 30 days of travel.", rank=2)
    assert detect_conflicts([a, b], similarity=HIGH) == []


def test_different_units_are_not_compared():
    a = passage(1, "Expense claims must be submitted within 30 days of travel.", rank=1)
    b = passage(2, "Expense claims must be submitted within 48 hours of travel.", rank=2)
    c = passage(3, "Expense claims must be submitted within 30 working days of travel.", rank=3)
    assert detect_conflicts([a, b, c], similarity=HIGH) == []


def test_different_currencies_are_not_compared():
    a = passage(1, "The dinner allowance is €35 per person.", rank=1)
    b = passage(2, "The dinner allowance is USD 50 per person.", rank=2)
    assert detect_conflicts([a, b], similarity=HIGH) == []


def test_eur_and_euro_sign_are_the_same_unit():
    agree = [passage(1, "The dinner allowance is EUR 35 per person.", rank=1),
             passage(2, "The dinner allowance is €35 per person.", rank=2)]
    assert detect_conflicts(agree, similarity=HIGH) == []
    disagree = [passage(1, "The dinner allowance is 35 EUR per person.", rank=1),
                passage(2, "The dinner allowance is €30 per person.", rank=2)]
    notes = detect_conflicts(disagree, similarity=HIGH)
    assert len(notes) == 1 and notes[0]["doc_ids"] == [1, 2]


def test_inr_and_rupee_sign_conflict():
    a = passage(1, "Meal limit: INR 2,000 per day on business travel.", rank=1)
    b = passage(2, "Meal limit: ₹1,500 per day on business travel.", rank=2)
    notes = detect_conflicts([a, b], similarity=HIGH)
    assert len(notes) == 1
    assert "INR 2,000" in notes[0]["message"] and "₹1,500" in notes[0]["message"]


def test_percentage_conflict():
    a = passage(1, "The early payment discount is 2% of the invoice.", rank=1)
    b = passage(2, "The early payment discount is 3% of the invoice.", rank=2)
    assert len(detect_conflicts([a, b], similarity=HIGH)) == 1


def test_same_document_is_never_a_cross_document_conflict():
    a = passage(1, "The dinner allowance is €35 per person.", rank=1)
    b = passage(1, "The dinner allowance is €30 per person.", rank=2)
    assert detect_conflicts([a, b], similarity=HIGH) == []
    # with a third, unrelated document present, the same-document pair is still skipped
    other = passage(2, "Book flights at least 14 days before departure.", rank=3)
    assert detect_conflicts([a, b, other], similarity=HIGH) == []


def test_similar_passages_without_contradictory_values():
    # same topic, but each value describes something different (lunch vs dinner) or agrees
    a = passage(1, "- Lunch: €25\n- Breakfast: €15", rank=1)
    b = passage(2, GUIDE_FAQ, rank=2)
    assert detect_conflicts([a, b], similarity=HIGH) == []


def test_values_about_different_things_are_not_compared():
    a = passage(1, "Book flights at least 14 days before departure.", rank=1)
    b = passage(2, "Expense claims must be submitted within 30 days of travel.", rank=2)
    assert detect_conflicts([a, b], similarity=HIGH) == []


def test_similarity_below_threshold_blocks_the_conflict():
    a = passage(1, POLICY_MEALS, rank=1)
    b = passage(2, GUIDE_FAQ, rank=2)
    assert detect_conflicts([a, b], similarity=LOW) == []
    assert len(detect_conflicts([a, b], similarity=similar(0.6))) == 1  # threshold is inclusive


# ------------------------------------------------------------------ embeddings unavailable
def test_embeddings_disabled_similarity_is_unavailable():
    assert embeddings.available() is False  # conftest: DISABLE_EMBEDDINGS=true
    assert embedding_similarity(["a", "b"]) is None


def test_embeddings_disabled_uses_wording_check_only():
    a = passage(1, POLICY_MEALS, rank=1)
    b = passage(2, GUIDE_FAQ, rank=2)
    notes = detect_conflicts([a, b])  # default similarity -> unavailable
    assert len(notes) == 1 and "€35" in notes[0]["message"]
    unrelated = [passage(3, "Book flights at least 14 days before departure.", rank=1),
                 passage(4, "Expense claims must be submitted within 30 days of travel.", rank=2)]
    assert detect_conflicts(unrelated) == []


def test_zero_embeddings_are_never_read_as_similar(monkeypatch):
    monkeypatch.setattr(embeddings, "available", lambda: True)
    monkeypatch.setattr(embeddings, "encode", lambda texts: np.zeros((len(texts), embeddings.DIM), np.float32))
    assert embedding_similarity(["a", "b"]) is None
    unrelated = [passage(3, "Book flights at least 14 days before departure.", rank=1),
                 passage(4, "Expense claims must be submitted within 30 days of travel.", rank=2)]
    assert detect_conflicts(unrelated) == []


def test_one_zero_vector_makes_only_its_pairs_unknown(monkeypatch):
    def encode(texts):
        vecs = np.zeros((len(texts), 4), np.float32)
        vecs[0] = [1, 0, 0, 0]
        vecs[1] = [1, 0, 0, 0]  # rows 0 and 1 identical, row 2 zero
        return vecs
    monkeypatch.setattr(embeddings, "available", lambda: True)
    monkeypatch.setattr(embeddings, "encode", encode)
    sims = embedding_similarity(["a", "b", "c"])
    assert sims[0, 1] == pytest.approx(1.0)
    assert np.isnan(sims[0, 2]) and np.isnan(sims[2, 1])


def test_real_embedding_matrix_gates_pairs(monkeypatch):
    def encode(texts):
        vecs = np.zeros((len(texts), 4), np.float32)
        vecs[:, 0] = 1.0
        vecs[2] = [0, 1, 0, 0]  # third passage is about something else (cosine 0)
        return vecs
    monkeypatch.setattr(embeddings, "available", lambda: True)
    monkeypatch.setattr(embeddings, "encode", encode)
    a = passage(1, "The dinner allowance is €35 per person.", rank=1)
    b = passage(2, "The dinner allowance is €30 per person.", rank=2)
    c = passage(3, "The dinner allowance is €40 per person.", rank=3)
    notes = detect_conflicts([a, b, c])
    assert [n["doc_ids"] for n in notes] == [[1, 2]]


# ------------------------------------------------------------------ duplicates + top-5
def test_same_passage_pair_reported_once():
    a = passage(1, "The dinner allowance is €35 per person.", rank=1, chunk_id=11)
    b = passage(2, "The dinner allowance is €30 per person.", rank=2, chunk_id=22)
    duplicate_b = dict(b, rank=3)  # the same chunk retrieved twice
    notes = detect_conflicts([a, b, duplicate_b], similarity=HIGH)
    assert len(notes) == 1
    assert notes[0]["chunk_ids"] == [11, 22]


def test_same_values_in_other_chunks_merge_into_one_note():
    a1 = passage(1, "The dinner allowance is €35 per person.", rank=1, chunk_id=11)
    b = passage(2, "The dinner allowance is €30 per person.", rank=2, chunk_id=22)
    a2 = passage(1, "Reminder: the dinner allowance is €35 per person.", rank=3, chunk_id=12)
    notes = detect_conflicts([a1, b, a2], similarity=HIGH)
    assert len(notes) == 1
    assert notes[0]["doc_ids"] == [1, 2]
    assert sorted(notes[0]["chunk_ids"]) == [11, 12, 22]


def test_only_top_five_passages_are_compared():
    filler = [passage(10 + i, f"Unrelated clause number {i}.", rank=i + 1) for i in range(4)]
    a = passage(1, "The dinner allowance is €35 per person.", rank=5)
    b = passage(2, "The dinner allowance is €30 per person.", rank=6)
    assert detect_conflicts(filler + [a, b], similarity=HIGH) == []
    b_top = dict(b, rank=4)
    assert len(detect_conflicts(filler[:3] + [a, b_top], similarity=HIGH)) == 1


def test_result_does_not_depend_on_input_order():
    ps = [passage(1, POLICY_MEALS, rank=1), passage(2, GUIDE_FAQ, rank=2),
          passage(3, "The dinner allowance is €40 per person.", rank=3)]
    expected = detect_conflicts(ps, similarity=HIGH)
    for perm in itertools.permutations(ps):
        assert detect_conflicts(list(perm), similarity=HIGH) == expected


# ------------------------------------------------------------------ via versions.resolve (current docs only)
def test_superseded_version_is_excluded_from_conflicts():
    old = passage(1, "The dinner allowance is €50 per person.", rank=1, family="Travel Policy",
                  version="1.0", effective_date="2023-01-01", status="Superseded")
    new = passage(2, "The dinner allowance is €35 per person.", rank=2, family="Travel Policy",
                  version="2.0", effective_date="2026-01-01", status="Current")
    guide = passage(3, "The dinner allowance is €35 per person.", rank=3, family="Booking Guide")
    kept, notes = _resolve_at([old, new, guide], TODAY, similarity=HIGH)
    assert [p["doc_id"] for p in kept] == [2, 3]
    assert only_conflicts(notes) == []  # v1.0's €50 is never compared
    assert [n["kind"] for n in notes] == ["newer_version_exists"]


def test_superseded_without_current_is_kept_but_not_compared():
    old = passage(1, "The dinner allowance is €50 per person.", rank=1, family="Travel Policy",
                  version="1.0", effective_date="2023-01-01", status="Superseded")
    guide = passage(3, "The dinner allowance is €35 per person.", rank=2, family="Booking Guide")
    kept, notes = _resolve_at([old, guide], TODAY, similarity=HIGH)
    assert [p["doc_id"] for p in kept] == [1, 3]
    assert [n["kind"] for n in notes] == ["superseded_used"]


@pytest.mark.parametrize("status, effective_date, version", [
    ("draft", "2025-01-01", "2.0"),
    ("unknown", None, None),
    ("Pending review", "2025-01-01", "2.0"),
    ("approved", "2027-01-01", "2.0"),  # not yet effective
])
def test_non_current_documents_are_excluded_from_conflicts(status, effective_date, version):
    other = passage(1, "The dinner allowance is €50 per person.", rank=1, family="Other Policy",
                    version=version, effective_date=effective_date, status=status)
    guide = passage(3, "The dinner allowance is €35 per person.", rank=2, family="Booking Guide")
    _, notes = _resolve_at([other, guide], TODAY, similarity=HIGH)
    assert only_conflicts(notes) == []


def test_resolve_reports_conflict_between_current_documents_after_version_notes():
    old = passage(1, "Claims within 60 days.", rank=1, family="Travel Policy", version="1.0",
                  effective_date="2023-01-01", status="Superseded")
    policy = passage(2, POLICY_MEALS, rank=2, family="NX-FIN-002", title="Travel and Expense Policy",
                     version="3.0", effective_date="2026-01-01", status="Current")
    travel_v2 = passage(4, "Claims within 30 days.", rank=4, family="Travel Policy", version="2.0",
                        effective_date="2025-01-01", status="Current")
    guide = passage(3, GUIDE_FAQ, rank=3, family="NX-FIN-003", title="Business Travel Booking Guide",
                    version="1.1", effective_date="2024-05-01", status="Current")
    kept, notes = _resolve_at([old, policy, guide, travel_v2], TODAY, similarity=HIGH)
    assert [n["kind"] for n in notes] == ["newer_version_exists", "conflict"]
    conflict = notes[1]
    assert conflict["doc_ids"] == [2, 3]
    assert conflict["chunk_ids"] == [policy["chunk_id"], guide["chunk_id"]]
    assert {conflict["chunk_ids"][0], conflict["chunk_ids"][1]} <= {p["chunk_id"] for p in kept}


def test_constants_match_architecture():
    assert conflicts.TOP_K == 5
    assert conflicts.MIN_COSINE == 0.6


# ------------------------------------------------------------------ end to end with the QA service
QA_QUESTION = "What is the maximum dinner allowance per person on a business trip in France?"


def _qa_passages():
    policy = passage(2, POLICY_MEALS, rank=1, family="NX-FIN-002", title="Travel and Expense Policy",
                     version="3.0", effective_date="2026-01-01", status="Current", section="5. Meals")
    guide = passage(3, GUIDE_FAQ, rank=2, family="NX-FIN-003", title="Business Travel Booking Guide",
                    version="1.1", effective_date="2024-05-01", status="Current", section="4. FAQ")
    return policy, guide


@pytest.mark.parametrize("mode", ["embeddings_disabled", "embeddings_enabled"])
def test_conflict_reaches_qa_as_answered_with_conflict(monkeypatch, mode):
    from app.services import qa

    if mode == "embeddings_enabled":
        monkeypatch.setattr(embeddings, "available", lambda: True)
        monkeypatch.setattr(embeddings, "encode", lambda texts: np.ones((len(texts), 4), np.float32))
    policy, guide = _qa_passages()
    kept, notes = _resolve_at([policy, guide], TODAY)  # default similarity: real embedding path
    result = qa.answer(QA_QUESTION, kept, notes)
    assert result["status"] == "answered_with_conflict"
    assert result["conflicts"] and set(result["conflicts"][0]["chunk_ids"]) == {policy["chunk_id"], guide["chunk_id"]}
    cited = {c["chunk_id"] for c in result["citations"]}
    assert {policy["chunk_id"], guide["chunk_id"]} <= cited  # both sides cited, never merged


def test_embeddings_say_unrelated_so_qa_answers_without_conflict(monkeypatch):
    from app.services import qa

    def encode(texts):
        vecs = np.zeros((len(texts), 4), np.float32)
        for i in range(len(texts)):
            vecs[i, i % 4] = 1.0  # orthogonal: cosine 0
        return vecs

    monkeypatch.setattr(embeddings, "available", lambda: True)
    monkeypatch.setattr(embeddings, "encode", encode)
    policy, guide = _qa_passages()
    kept, notes = _resolve_at([policy, guide], TODAY)
    assert only_conflicts(notes) == []
    assert qa.answer(QA_QUESTION, kept, notes)["status"] == "answered"
