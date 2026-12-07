"""Citation validator for LLM answers (ARCHITECTURE §7.3 step 3). Owner: Sunny (Member 3 – RAG & AI Question Answering).

The LLM is told to end every sentence with [S#]. We do NOT trust that it did so correctly:
  - a sentence with no marker is dropped (an unsupported claim);
  - a marker must point to a passage that was actually in the prompt (S1..S6);
  - the sentence must really be supported by the cited passage: content-word overlap ≥ 0.5,
    OR a number/date in the sentence appears in the passage ("15 days", "2025-04-01").
A sentence survives if at least one of its markers is supported. Unsupported extra markers in a kept
sentence stay visible but their citation gets valid=false. If no sentence survives, qa.py falls
back to the extractive answer.

This is a lexical check, not semantic entailment (known limit, ARCHITECTURE §13), but it catches
invented citations, uncited sentences and answers that drift away from the passages.
"""
import re

from app.services.abstain import content_words
from app.services.extractive import best_sentence, citation_for, looks_like_injection, split_sentences
from app.types import Passage

MIN_OVERLAP = 0.5

_MARKER_GROUP = re.compile(r"\[\s*(S\d+(?:\s*[,;]?\s*S?\d+)*)\s*\]", re.IGNORECASE)
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def parse_markers(sentence: str) -> list[int]:
    """'... 15 days [S1][S3].' → [1, 3]; also accepts '[S1, S3]'. Order kept, duplicates removed."""
    found: dict[int, None] = {}
    for group in _MARKER_GROUP.findall(sentence):
        for num in re.findall(r"\d+", group):
            found.setdefault(int(num), None)
    return list(found)


def strip_markers(sentence: str) -> str:
    return _MARKER_GROUP.sub("", sentence).strip()


def _numbers(text: str) -> set[str]:
    """Numbers and date parts, normalised ('2,000' → '2000'); dates match through their digits."""
    return {n.replace(",", "").rstrip(".") for n in _NUMBER.findall(text)}


def is_supported(sentence: str, passage: Passage) -> bool:
    """Lexical support test: overlap ≥ 0.5 of the sentence's content words, or a shared number/date."""
    claim = strip_markers(sentence)
    words = content_words(claim)
    if not words:
        return True  # e.g. "No [S1]." — nothing to check beyond the marker itself
    passage_words = set(content_words(f"{passage['doc_title']} {passage['section']} {passage['text']}"))
    if sum(w in passage_words for w in words) / len(words) >= MIN_OVERLAP:
        return True
    return bool(_numbers(claim) & _numbers(passage["text"]))


def validate(answer: str, passages: list[Passage]) -> tuple[str, list[dict], float]:
    """Validate an LLM answer against the passages it was given.

    Returns (cleaned answer text, citation dicts, validity rate = kept sentences / all sentences).
    """
    sentences = split_sentences(answer)
    kept: list[str] = []
    citing: dict[int, list[str]] = {}  # passage number → kept sentences that cite it
    supported: dict[int, bool] = {}
    for sentence in sentences:
        if looks_like_injection(sentence):
            continue  # the model echoed an instruction found inside a passage → never shown
        markers = [m for m in parse_markers(sentence) if 1 <= m <= len(passages)]
        ok = {m: is_supported(sentence, passages[m - 1]) for m in markers}
        if not any(ok.values()):
            continue  # uncited, cites a passage that doesn't exist, or not supported → drop
        kept.append(sentence)
        for m, good in ok.items():
            citing.setdefault(m, []).append(strip_markers(sentence))
            supported[m] = supported.get(m, False) or good

    citations = [
        citation_for(passages[m - 1], f"S{m}", best_sentence(passages[m - 1]["text"], " ".join(citing[m])),
                     valid=supported[m])
        for m in sorted(citing)
    ]
    rate = len(kept) / len(sentences) if sentences else 0.0
    return " ".join(kept), citations, rate
