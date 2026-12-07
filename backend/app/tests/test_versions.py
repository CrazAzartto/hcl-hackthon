"""Unit tests for the version resolver (services/versions.py, ARCHITECTURE §7.2 step 3).

Pure functions on hand-built Passage dicts — no database, no retrieval, no embeddings.
Date-dependent rules use versions._resolve_at(passages, today) with a fixed date.
Run from backend/:  python -m pytest tests/test_versions.py -q
"""
import copy
import itertools
from datetime import date, timedelta

import pytest

from app.services import versions
from app.services.versions import _resolve_at, normalise_status, resolve

TODAY = date(2026, 6, 1)

_chunk_ids = itertools.count(1)


def passage(doc_id, *, family="Travel Policy", title=None, version="1.0", effective_date="2025-01-01",
            status="approved", rank=1, chunk_id=None, text="Some clause text."):
    return {
        "chunk_id": chunk_id if chunk_id is not None else next(_chunk_ids),
        "doc_id": doc_id,
        "doc_title": title or family,
        "family": family,
        "version": version,
        "effective_date": effective_date,
        "status": status,
        "visibility": "internal",
        "section": "4. Claims submission",
        "page_start": 3,
        "page_end": 3,
        "text": text,
        "score_bm25": 1.0,
        "score_vec": 0.5,
        "score_rrf": 1 / (60 + rank),
        "rank": rank,
    }


def kinds(notes):
    return sorted(n["kind"] for n in notes)


def doc_ids(passages):
    return [p["doc_id"] for p in passages]


# ------------------------------------------------------------------ basics
def test_empty_passage_list():
    assert _resolve_at([], TODAY) == ([], [])
    assert resolve([]) == ([], [])


def test_public_resolve_uses_today(monkeypatch):
    class FixedDate(date):
        @classmethod
        def today(cls):
            return TODAY

    monkeypatch.setattr(versions, "date", FixedDate)
    future = passage(1, version="2.0", effective_date="2026-07-01", rank=1)
    kept, notes = resolve([future])
    assert kinds(notes) == ["not_yet_effective"]
    assert kept == [future]


def test_single_approved_current_version_passes_through_without_notes():
    ps = [passage(1, rank=1), passage(1, rank=2)]
    kept, notes = _resolve_at(ps, TODAY)
    assert kept == ps
    assert notes == []


def test_passages_are_not_mutated_and_ranks_preserved():
    ps = [passage(1, version="2.0", effective_date="2025-04-01", rank=2),
          passage(2, version="1.0", effective_date="2023-01-01", status="superseded", rank=1),
          passage(1, version="2.0", effective_date="2025-04-01", rank=5)]
    before = copy.deepcopy(ps)
    kept, _ = _resolve_at(ps, TODAY)
    assert ps == before
    assert [p["rank"] for p in kept] == [2, 5]  # original ranks, not renumbered
    assert all(p in before for p in kept)


# ------------------------------------------------------------------ superseded / newer
def test_superseded_dropped_when_current_version_present():
    old = passage(3, version="1.0", effective_date="2023-01-01", status="superseded", rank=1)
    new = passage(7, version="2.0", effective_date="2025-04-01", status="approved", rank=2)
    kept, notes = _resolve_at([old, new], TODAY)
    assert kept == [new]
    assert len(notes) == 1
    note = notes[0]
    assert note["kind"] == "newer_version_exists"
    assert note["doc_ids"] == [3, 7]
    assert note["chunk_ids"] == [old["chunk_id"]]
    assert "v1.0" in note["message"] and "v2.0" in note["message"]
    assert set(note) == {"kind", "message", "doc_ids", "chunk_ids"}


def test_superseded_used_when_no_current_version_retrieved():
    old = passage(3, version="1.0", effective_date="2023-01-01", status="superseded")
    kept, notes = _resolve_at([old], TODAY)
    assert kept == [old]
    assert kinds(notes) == ["superseded_used"]
    assert notes[0]["doc_ids"] == [3]
    assert notes[0]["chunk_ids"] == [old["chunk_id"]]


def test_superseded_without_dates_is_still_treated_as_superseded():
    old = passage(3, version="1.0", effective_date=None, status="superseded", rank=1)
    new = passage(7, version="2.0", effective_date="2025-04-01", rank=2)
    kept, notes = _resolve_at([old, new], TODAY)
    assert kept == [new]
    assert kinds(notes) == ["newer_version_exists"]


def test_two_approved_versions_latest_effective_date_wins():
    v1 = passage(1, version="1.0", effective_date="2023-03-01", rank=1)
    v2 = passage(2, version="2.0", effective_date="2026-01-01", rank=2)
    kept, notes = _resolve_at([v1, v2], TODAY)
    assert kept == [v2]
    assert kinds(notes) == ["newer_version_exists"]
    assert notes[0]["doc_ids"] == [1, 2]
    assert "older approved version" in notes[0]["message"]


def test_same_effective_date_tie_broken_by_version_number_not_text():
    # "10.0" > "9.0" numerically (but not as text)
    v9 = passage(1, version="9.0", effective_date="2025-01-01", rank=1)
    v10 = passage(2, version="10.0", effective_date="2025-01-01", rank=2)
    kept, _ = _resolve_at([v9, v10], TODAY)
    assert doc_ids(kept) == [2]


# ------------------------------------------------------------------ future-effective
def test_future_approved_version_is_not_current():
    current = passage(11, family="Leave Policy", version="3.0", effective_date="2025-01-01", rank=2)
    future = passage(12, family="Leave Policy", version="4.0", effective_date="2027-01-01", rank=1)
    kept, notes = _resolve_at([future, current], TODAY)
    assert kept == [current]
    assert kinds(notes) == ["not_yet_effective"]
    assert notes[0]["doc_ids"] == [12, 11]
    assert "2027-01-01" in notes[0]["message"]


def test_future_version_alone_is_kept_but_flagged():
    future = passage(12, family="Leave Policy", version="4.0", effective_date="2027-01-01")
    kept, notes = _resolve_at([future], TODAY)
    assert kept == [future]
    assert kinds(notes) == ["not_yet_effective"]


def test_effective_today_counts_as_current():
    today_doc = passage(2, version="2.0", effective_date=TODAY.isoformat(), rank=2)
    older = passage(1, version="1.0", effective_date="2024-01-01", rank=1)
    kept, _ = _resolve_at([older, today_doc], TODAY)
    assert doc_ids(kept) == [2]
    tomorrow = TODAY + timedelta(days=1)
    kept, notes = _resolve_at([older, passage(2, version="2.0", effective_date=tomorrow.isoformat())], TODAY)
    assert doc_ids(kept) == [1]
    assert kinds(notes) == ["not_yet_effective"]


# ------------------------------------------------------------------ unknown / missing metadata
def test_unknown_status_and_version_flagged_and_kept():
    doc = passage(5, family="Remote Work Guidelines", version=None, effective_date=None, status="unknown")
    kept, notes = _resolve_at([doc], TODAY)
    assert kept == [doc]
    assert kinds(notes) == ["unknown_version"]
    assert "version" in notes[0]["message"] and "effective date" in notes[0]["message"]


def test_approved_without_effective_date_is_not_promoted():
    undated = passage(1, version="3.0", effective_date=None, rank=1)
    dated = passage(2, version="2.0", effective_date="2025-01-01", rank=2)
    kept, notes = _resolve_at([undated, dated], TODAY)
    # dated v2.0 is the current one; undated v3.0 can't be ordered, so it is kept and flagged
    assert doc_ids(kept) == [1, 2]
    assert kinds(notes) == ["unknown_version"]
    assert notes[0]["doc_ids"] == [1]


def test_approved_without_version_is_flagged():
    doc = passage(1, version="  ", effective_date="2025-01-01")
    kept, notes = _resolve_at([doc], TODAY)
    assert kept == [doc]
    assert kinds(notes) == ["unknown_version"]


def test_unparseable_effective_date_treated_as_missing():
    doc = passage(1, effective_date="sometime in 2025")
    kept, notes = _resolve_at([doc], TODAY)
    assert kept == [doc]
    assert kinds(notes) == ["unknown_version"]


def test_unknown_doc_next_to_current_version_is_not_hidden():
    current = passage(1, version="2.0", effective_date="2025-01-01", rank=1)
    unknown = passage(2, version=None, effective_date=None, status="unknown", rank=2)
    kept, notes = _resolve_at([current, unknown], TODAY)
    assert doc_ids(kept) == [1, 2]
    assert kinds(notes) == ["unknown_version"]


# ------------------------------------------------------------------ drafts
def test_draft_never_promoted_over_current():
    current = passage(1, version="2.0", effective_date="2025-01-01", rank=2)
    draft = passage(2, version="3.0", effective_date="2025-06-01", status="draft", rank=1)
    kept, notes = _resolve_at([draft, current], TODAY)
    assert kept == [current]
    assert notes == []


def test_draft_alone_is_kept_but_not_current():
    draft = passage(2, version="3.0", effective_date="2025-06-01", status="draft")
    kept, notes = _resolve_at([draft], TODAY)
    assert kept == [draft]
    assert notes == []


# ------------------------------------------------------------------ several families
def test_multiple_families_resolved_independently():
    travel_v1 = passage(3, family="Travel Policy", version="1.0", effective_date="2023-01-01",
                        status="superseded", rank=1)
    travel_v2 = passage(7, family="Travel Policy", version="2.0", effective_date="2025-04-01", rank=2)
    leave_v3 = passage(11, family="Leave Policy", version="3.0", effective_date="2025-01-01", rank=3)
    leave_v4 = passage(12, family="Leave Policy", version="4.0", effective_date="2027-01-01", rank=4)
    remote = passage(20, family="Remote Work Guidelines", version=None, effective_date=None,
                     status="unknown", rank=5)
    pw_old = passage(30, family="NX-IT-002", title="Password Policy", version="1.0",
                     effective_date="2021-02-01", status="superseded", rank=6)

    kept, notes = _resolve_at([travel_v1, travel_v2, leave_v3, leave_v4, remote, pw_old], TODAY)

    assert doc_ids(kept) == [7, 11, 20, 30]
    assert [n["kind"] for n in notes] == [
        "newer_version_exists",  # travel v1 (rank 1)
        "not_yet_effective",     # leave v4 (rank 4)
        "unknown_version",       # remote (rank 5)
        "superseded_used",       # password v1 — its family has no current version here
    ]


def test_family_names_compared_case_insensitively():
    old = passage(1, family="Travel Policy", version="1.0", effective_date="2023-01-01", status="superseded")
    new = passage(2, family="travel policy ", version="2.0", effective_date="2025-04-01")
    kept, notes = _resolve_at([old, new], TODAY)
    assert doc_ids(kept) == [2]
    assert kinds(notes) == ["newer_version_exists"]


def test_missing_family_falls_back_to_document():
    a = passage(1, family="", version="1.0", effective_date="2023-01-01", rank=1)
    b = passage(2, family="", version="2.0", effective_date="2025-01-01", rank=2)
    kept, notes = _resolve_at([a, b], TODAY)
    assert doc_ids(kept) == [1, 2]  # unrelated docs: neither supersedes the other
    assert notes == []


# ------------------------------------------------------------------ order independence
def test_result_is_stable_for_any_input_order():
    ps = [
        passage(3, version="1.0", effective_date="2023-01-01", status="superseded", rank=1),
        passage(7, version="2.0", effective_date="2025-04-01", rank=2),
        passage(7, version="2.0", effective_date="2025-04-01", rank=3),
        passage(8, version="3.0", effective_date="2027-01-01", rank=4),
        passage(9, version="2.5", effective_date="2025-06-01", status="draft", rank=5),
        passage(11, family="Leave Policy", version=None, effective_date=None, status="unknown", rank=6),
        passage(12, family="Leave Policy", version="1.0", effective_date="2022-01-01", status="superseded", rank=7),
    ]
    expected = _resolve_at(ps, TODAY)
    for perm in itertools.permutations(ps):
        assert _resolve_at(list(perm), TODAY) == expected
    kept, notes = expected
    assert [p["rank"] for p in kept] == [2, 3, 6, 7]
    assert [n["kind"] for n in notes] == ["newer_version_exists", "not_yet_effective",
                                          "unknown_version", "superseded_used"]


# ------------------------------------------------------------------ status normalisation (Nexora dataset)
# Exact strings from data/sample_documents_src/*.md headers: "Current" (30 docs), "Superseded" (1 doc);
# ARCHITECTURE §5 / Sunny's manifest use approved | draft | superseded | unknown.
@pytest.mark.parametrize("raw, expected", [
    ("Current", "approved"),
    ("Superseded", "superseded"),
    ("approved", "approved"),
    ("draft", "draft"),
    ("superseded", "superseded"),
    ("unknown", "unknown"),
    ("  CURRENT ", "approved"),
    ("Approved", "approved"),
])
def test_normalise_status_known_values(raw, expected):
    assert normalise_status(raw) == expected


@pytest.mark.parametrize("raw", ["Pending review", "Withdrawn", "Archived", "active", "", "   ", None])
def test_normalise_status_never_promotes_unrecognised_values(raw):
    assert normalise_status(raw) == "unknown"


def test_nexora_superseded_v1_and_current_v2_selects_v2():
    # NX-PUR-002 Delegation of Authority for Purchasing, as in the dataset headers
    v1 = passage(21, family="NX-PUR-002", title="Delegation of Authority for Purchasing", version="1.0",
                 effective_date="2023-03-01", status="Superseded", rank=1)
    v1_more = passage(21, family="NX-PUR-002", title="Delegation of Authority for Purchasing", version="1.0",
                      effective_date="2023-03-01", status="Superseded", rank=3)
    v2 = passage(22, family="NX-PUR-002", title="Delegation of Authority for Purchasing", version="2.0",
                 effective_date="2026-01-01", status="Current", rank=2)
    kept, notes = _resolve_at([v1, v2, v1_more], TODAY)
    assert kept == [v2]
    assert 21 not in doc_ids(kept)
    assert [n["kind"] for n in notes] == ["newer_version_exists"]
    assert notes[0]["doc_ids"] == [21, 22]
    assert notes[0]["chunk_ids"] == [v1["chunk_id"], v1_more["chunk_id"]]
    assert "superseded" in notes[0]["message"]
    assert kept[0]["status"] == "Current"  # passage metadata untouched


def test_nexora_two_current_versions_latest_wins():
    # NX-IT-002: the 2021 policy is still labelled "Current" in its header although v2.0 replaces it
    old = passage(31, family="NX-IT-002", title="Password Policy", version="1.0",
                  effective_date="2021-02-01", status="Current", rank=1)
    new = passage(32, family="NX-IT-002", title="Password and Account Security Standard", version="2.0",
                  effective_date="2025-09-01", status="Current", rank=2)
    kept, notes = _resolve_at([old, new], TODAY)
    assert kept == [new]
    assert kinds(notes) == ["newer_version_exists"]
    assert notes[0]["doc_ids"] == [31, 32]


def test_single_current_document_has_no_notes():
    doc = passage(40, family="NX-HR-001", version="2.1", effective_date="2026-01-01", status="Current")
    assert _resolve_at([doc], TODAY) == ([doc], [])


def test_current_with_future_date_is_not_yet_effective():
    now = passage(41, family="NX-PUR-008", version="1.1", effective_date="2025-04-01", status="Current", rank=2)
    later = passage(42, family="NX-PUR-008", version="1.2", effective_date="2026-09-01", status="Current", rank=1)
    kept, notes = _resolve_at([later, now], TODAY)
    assert kept == [now]
    assert kinds(notes) == ["not_yet_effective"]


def test_unrecognised_status_is_flagged_not_promoted():
    current = passage(50, family="NX-FIN-002", version="3.0", effective_date="2026-01-01", status="Current", rank=2)
    odd = passage(51, family="NX-FIN-002", version="4.0", effective_date="2026-03-01", status="Pending review", rank=1)
    kept, notes = _resolve_at([odd, current], TODAY)
    # the newer-dated doc with an unrecognised status does not replace the Current one
    assert doc_ids(kept) == [51, 50]
    assert [n["kind"] for n in notes] == ["unknown_version"]
    assert notes[0]["doc_ids"] == [51]
    assert "'Pending review'" in notes[0]["message"]


def test_unrecognised_status_alone_is_flagged():
    odd = passage(52, family="NX-FIN-002", version="4.0", effective_date="2026-03-01", status="Withdrawn")
    kept, notes = _resolve_at([odd], TODAY)
    assert kept == [odd]
    assert kinds(notes) == ["unknown_version"]


# ------------------------------------------------------------------ drop_superseded=False (/search with include_superseded)
def test_keep_superseded_when_asked_but_still_flag_it():
    old = passage(21, family="NX-PUR-002", version="1.0", effective_date="2023-03-01", status="Superseded", rank=1)
    new = passage(22, family="NX-PUR-002", version="2.0", effective_date="2026-01-01", status="Current", rank=2)
    kept, notes = _resolve_at([old, new], TODAY, drop_superseded=False)
    assert kept == [old, new]  # both versions returned, original ranks kept
    assert [n["kind"] for n in notes] == ["newer_version_exists"]
    assert notes[0]["doc_ids"] == [21, 22]


def test_keep_future_older_and_draft_when_asked():
    current = passage(1, version="2.0", effective_date="2025-01-01", rank=1)
    older = passage(2, version="1.0", effective_date="2023-01-01", rank=2)
    future = passage(3, version="3.0", effective_date="2027-01-01", rank=3)
    draft = passage(4, version="2.5", effective_date="2025-06-01", status="draft", rank=4)
    kept, notes = _resolve_at([current, older, future, draft], TODAY, drop_superseded=False)
    assert doc_ids(kept) == [1, 2, 3, 4]
    assert [n["kind"] for n in notes] == ["newer_version_exists", "not_yet_effective"]


def test_default_still_drops_outdated_passages():
    old = passage(21, version="1.0", effective_date="2023-03-01", status="Superseded", rank=1)
    new = passage(22, version="2.0", effective_date="2026-01-01", status="Current", rank=2)
    assert _resolve_at([old, new], TODAY)[0] == [new]
    assert resolve([old, new], drop_superseded=False)[0] == [old, new]


def test_kept_older_versions_are_not_compared_for_conflicts():
    # with drop_superseded=False an older approved version stays in the results,
    # but conflicts are only checked between each family's CURRENT version
    import numpy as np

    high = lambda texts: np.full((len(texts), len(texts)), 0.9, dtype=np.float32)  # noqa: E731
    old = passage(1, family="Travel", version="1.0", effective_date="2023-01-01", rank=1,
                  text="The dinner allowance is €50 per person.")
    new = passage(2, family="Travel", version="2.0", effective_date="2025-01-01", rank=2,
                  text="The dinner allowance is €35 per person.")
    guide = passage(3, family="Guide", version="1.0", effective_date="2024-01-01", rank=3,
                    text="The dinner allowance is €35 per person.")
    kept, notes = _resolve_at([old, new, guide], TODAY, similarity=high, drop_superseded=False)
    assert doc_ids(kept) == [1, 2, 3]
    assert [n["kind"] for n in notes] == ["newer_version_exists"]  # no conflict: €50 is from the old version
