"""Grounded question answering (FR-03/06). Owner: Sunny (Member 3 – RAG & AI Question Answering).

S0 STUB — abstains with no passages, otherwise quotes passage 1 (extractive).
Monika replaces the body (evidence gate → LLM → citation validator → extractive fallback).
Keep the signature exactly (ARCHITECTURE §4.1).
"""
from app.types import AnswerResult, Passage, VersionNote


def answer(
    question: str,
    passages: list[Passage],
    notes: list[VersionNote],
    filtered_restricted: int = 0,
) -> AnswerResult:
    if not passages:
        restricted_only = filtered_restricted > 0
        return AnswerResult(
            status="abstained",
            answer_mode="abstained",
            answer=(
                "I can't answer from documents available to you."
                if restricted_only
                else "The supplied documents do not answer this question."
            ),
            abstain_reason="restricted_only" if restricted_only else "no_supporting_passage",
            missing_evidence=None if restricted_only else "No passage matched the question.",
            clarifying_question=None,
            citations=[],
            confidence=0.0,
            version_notes=notes,
            conflicts=[],
            model=None,
        )
    top = passages[0]
    quote = top["text"][:200]
    return AnswerResult(
        status="answered",
        answer_mode="extractive",
        answer=f"{quote} [S1]",
        citations=[
            {
                "marker": "S1",
                "chunk_id": top["chunk_id"],
                "doc_id": top["doc_id"],
                "doc_title": top["doc_title"],
                "version": top["version"],
                "effective_date": top["effective_date"],
                "section": top["section"],
                "page": top["page_start"],
                "quote": quote,
                "valid": True,
            }
        ],
        confidence=0.5,
        version_notes=notes,
        conflicts=[],
        model=None,
    )
