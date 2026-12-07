"""Evidence gate (§7.3 step 1): restricted_only, ambiguous, no support, weak evidence, BM25-only mode."""
from app.services import abstain


def make_passage(chunk_id=1, text="Claims must be submitted within 15 days of trip completion.", *,
                 title="Travel Policy", version="2.0", section="4. Claims Submission", page=3,
                 bm25=5.0, vec=0.0, rrf=0.03, rank=1, doc_id=7, family=None, status="approved"):
    """Passage dict as retrieval.search returns it. vec=0.0 mimics BM25-only mode (DISABLE_EMBEDDINGS)."""
    return {"chunk_id": chunk_id, "doc_id": doc_id, "doc_title": title, "family": family or title,
            "version": version, "effective_date": "2025-04-01", "status": status, "visibility": "internal",
            "section": section, "page_start": page, "page_end": page, "text": text,
            "score_bm25": bm25, "score_vec": vec, "score_rrf": rrf, "rank": rank}


QUESTION = "When must travel expense claims be submitted?"


def test_content_words_drop_stopwords_and_fold_plurals():
    assert abstain.content_words("What's the limit?") == ["limit"]
    assert abstain.content_words("When must travel claims be submitted?") == ["travel", "claim", "submitted"]
    assert "2000" in abstain.content_words("up to INR 2,000 per day")


def test_good_evidence_passes_in_bm25_only_mode():
    assert abstain.gate(QUESTION, [make_passage()], 0) is None


def test_good_evidence_passes_with_embeddings():
    assert abstain.gate(QUESTION, [make_passage(vec=0.62)], 0) is None


def test_no_passages_abstains():
    d = abstain.gate(QUESTION, [], 0)
    assert d["abstain_reason"] == "no_supporting_passage" and d["missing_evidence"]


def test_low_cosine_and_zero_bm25_abstains():
    d = abstain.gate(QUESTION, [make_passage(vec=0.2, bm25=0.0)], 0)
    assert d["abstain_reason"] == "no_supporting_passage"


def test_low_cosine_but_keyword_match_is_not_refused():
    """§7.3 rule is cosine < 0.35 AND BM25 ≈ 0 — a strong keyword match alone still counts."""
    assert abstain.gate(QUESTION, [make_passage(vec=0.2, bm25=6.0)], 0) is None


def test_weak_coverage_abstains_and_names_missing_words():
    p = make_passage(text="Hotel bookings must stay within city limits.", title="Booking Guide", section="3. Hotels")
    d = abstain.gate("How do I request reimbursement for international conference tickets?", [p], 0)
    assert d["abstain_reason"] == "weak_evidence"
    assert "Booking Guide" in d["missing_evidence"] and "conference" in d["missing_evidence"]


def test_ambiguous_question_lists_candidate_topics():
    passages = [make_passage(1, section="6. Meals and Allowances"),
                make_passage(2, title="Expense Reimbursement SOP", version="1.2", section="3. Meal Limits")]
    d = abstain.gate("what's the limit?", passages, 0)
    assert d["abstain_reason"] == "ambiguous_question"
    assert "Meals and Allowances" in d["clarifying_question"] and "Meal Limits" in d["clarifying_question"]


def test_restricted_only_when_nothing_visible():
    d = abstain.gate("How fast are zorblax incidents escalated?", [], filtered_restricted=2)
    assert d["abstain_reason"] == "restricted_only"
    assert d["answer"] == abstain.RESTRICTED_ANSWER
    assert d["missing_evidence"] is None and d["clarifying_question"] is None


def test_restricted_only_when_visible_evidence_is_weak():
    weak = make_passage(text="Laptops must be locked when unattended.", title="IT Policy", section="2. Devices")
    d = abstain.gate("How fast are zorblax incidents escalated to the CISO?", [weak], filtered_restricted=1)
    assert d["abstain_reason"] == "restricted_only"


def test_partial_visible_match_with_restricted_matches_abstains():
    # Real demo bug: the employee's Sev-1 question matched a data-breach rule on 2 of 6 words (33 %),
    # enough for weak_evidence (30 %) but the real answer is in a restricted SOP.
    breach = make_passage(text="Any suspected personal data breach must be reported within 24 hours; "
                               "the officer decides whether regulators must be notified.",
                          title="Data Protection Policy", section="4. Data Breaches")
    q = "Who must be notified within 1 hour of a Sev-1 security incident?"
    assert abstain.gate(q, [breach], filtered_restricted=0) is None  # without restricted matches: unchanged
    assert abstain.gate(q, [breach], filtered_restricted=6)["abstain_reason"] == "restricted_only"


def test_strong_visible_evidence_beats_restricted_count():
    assert abstain.gate(QUESTION, [make_passage()], filtered_restricted=1) is None
