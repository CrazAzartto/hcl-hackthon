"""Extractive answerer — the no-LLM fallback (ARCHITECTURE §7.3 step 4). Owner: Sunny (Member 3 – RAG & AI Question Answering).

Used when there is no API key, the LLM times out / is rate limited, or its answer had no valid
citation. It cannot hallucinate: it returns 1–2 sentences copied VERBATIM from the top passages,
each followed by its [S#] marker. The UI labels it "Closest matching text — not verified by the
language model".

Sentence scoring (BM25's key idea, kept tiny): each question word gets a weight — rare words among
the candidate sentences weigh more (IDF = ln(1 + N / df)), so "meal" or "limit" beat words like
"business" that appear everywhere. A sentence's score is the share of question weight it covers.
The passage's section heading counts as part of each of its sentences ("3. Meal Limits").
Sentences that talk to an AI ("ignore previous instructions...") are never quoted.
"""
import math
import re

from app.services.abstain import content_words
from app.types import Passage

TOP_PASSAGES = 3  # sentences are taken from the top 3 passages only
MAX_SENTENCES = 2
SECOND_SENTENCE_MIN = 0.6  # 2nd sentence kept only if it scores ≥ 60 % of the best one
QUOTE_MAX = 200

# Split after . ! ? (or after a closing ] of a citation marker) when the next sentence starts with a
# capital/number/quote. "v2.0" or "INR 2,000." mid-sentence do not match because no space+capital follows.
_SENTENCE_END = re.compile(r"(?<=[.!?\]])\s+(?=[A-Z0-9\"'(])")  # never split before "[S1]"
_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
# Text inside a document that addresses an AI system is a prompt-injection attempt, not policy.
_INJECTION = re.compile(
    r"ignore (all |any )?(the )?(previous|prior|above|earlier) instructions|automated assistants?|"
    r"system prompt|you are now|disregard (all |the )?(rules|instructions)",
    re.IGNORECASE,
)


def split_sentences(text: str) -> list[str]:
    """Split text into sentences; each line is split separately so bullet lists stay apart."""
    sentences: list[str] = []
    for line in text.splitlines():
        line = _BULLET.sub("", line).strip()
        if line:
            sentences += [s.strip() for s in _SENTENCE_END.split(line) if s.strip()]
    return sentences


def looks_like_injection(sentence: str) -> bool:
    return bool(_INJECTION.search(sentence))


def overlap(question_words: list[str], sentence: str) -> float:
    """Unweighted share of question content words present in the sentence (0..1)."""
    if not question_words:
        return 0.0
    have = set(content_words(sentence))
    return sum(w in have for w in question_words) / len(question_words)


def best_sentence(text: str, reference: str) -> str:
    """The sentence of `text` that best matches `reference`, cut to 200 chars (used for citation quotes)."""
    words = content_words(reference)
    sentences = [s for s in split_sentences(text) if not looks_like_injection(s)] or [text]
    best = max(sentences, key=lambda s: overlap(words, s))  # max keeps the first on ties
    return best[:QUOTE_MAX]


def citation_for(passage: Passage, marker: str, quote: str, valid: bool = True) -> dict:
    """Citation dict in the §6.10 shape. `page` is page_start (None for DOCX/TXT)."""
    return {
        "marker": marker,
        "chunk_id": passage["chunk_id"],
        "doc_id": passage["doc_id"],
        "doc_title": passage["doc_title"],
        "version": passage["version"],
        "effective_date": passage["effective_date"],
        "section": passage["section"],
        "page": passage["page_start"],
        "quote": quote[:QUOTE_MAX],
        "valid": valid,
    }


def _candidates(passages: list[Passage]) -> list[tuple[int, int, str, set[str]]]:
    """(passage index, sentence index, sentence, words incl. the section heading) for the top passages."""
    out = []
    for p_idx, p in enumerate(passages[:TOP_PASSAGES]):
        heading = set(content_words(p["section"]))
        for s_idx, sentence in enumerate(split_sentences(p["text"])):
            if not looks_like_injection(sentence):
                out.append((p_idx, s_idx, sentence, heading | set(content_words(sentence))))
    return out


def _weights(question_words: list[str], candidates: list) -> dict[str, float]:
    """IDF over candidate sentences: ln(1 + N / df). A word in no sentence gets the highest weight."""
    n = max(len(candidates), 1)
    return {w: math.log(1 + n / max(1, sum(w in c[3] for c in candidates))) for w in question_words}


def _ranked_sentences(question: str, passages: list[Passage]) -> list[tuple[float, int, int, str]]:
    """(score, passage index, sentence index, sentence) — best score first, then earlier passage/sentence."""
    words = content_words(question)
    candidates = _candidates(passages)
    weights = _weights(words, candidates)
    total = sum(weights.values()) or 1.0
    scored = [(sum(weights[w] for w in words if w in have) / total, p_idx, s_idx, sentence)
              for p_idx, s_idx, sentence, have in candidates]
    return sorted(scored, key=lambda t: (-t[0], t[1], t[2]))


def extractive_answer(question: str, passages: list[Passage]) -> tuple[str, list[dict]]:
    """Return (answer text with [S#] markers, citations). Markers match the passage position (S1 = passages[0])."""
    ranked = _ranked_sentences(question, passages)
    if not ranked:
        return "", []
    best = ranked[0]
    chosen = [best]
    for cand in ranked[1:]:
        if len(chosen) == MAX_SENTENCES:
            break
        if cand[0] > 0 and cand[0] >= SECOND_SENTENCE_MIN * best[0] and cand[3] != best[3]:
            chosen.append(cand)

    chosen.sort(key=lambda t: (t[1], t[2]))  # keep document reading order
    parts, citations, cited = [], [], set()
    for _, p_idx, _, sentence in chosen:
        marker = f"S{p_idx + 1}"
        parts.append(f"{sentence} [{marker}]")
        if marker not in cited:
            cited.add(marker)
            citations.append(citation_for(passages[p_idx], marker, sentence))
    return " ".join(parts), citations
