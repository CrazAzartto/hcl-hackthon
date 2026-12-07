"""Conflict detector (FR-04, ARCHITECTURE §7.2 step 4). Called by versions.resolve().

Simple and explainable — no LLM decides anything here:

1. Take the top 5 passages (by rank) that come from CURRENT documents
   (the caller, versions.resolve, passes only those).
2. Look at every pair of passages from two DIFFERENT documents.
3. Topic gate: the two passages must be about the same thing.
   * Embeddings available -> cosine similarity of the two passages >= 0.6.
   * Embeddings disabled/unavailable (or a zero vector) -> no cosine is used at all
     (a zero vector is never read as "similar"); only the wording check of step 5
     decides, so fewer conflicts are found, never invented ones.
4. Pull out every number that has a unit: days, hours, %, INR/₹, USD/$, EUR/€ (and
   minutes, weeks, months, years). Each value remembers the words right around it
   ("dinner up to €30" -> {"dinner"}), so "dinner €35" is compared with "dinner €30",
   not with "lunch €25".
5. Same unit + matching surrounding words (content-word overlap >= 0.5, and each
   value is the other's best match) + different value -> conflict.
   Same value -> agreement, no conflict. Different units are never compared.
6. One "conflict" VersionNote per finding; the same pair of passages or the same
   values between the same two documents are never reported twice. The note carries
   both doc ids and both chunk ids so the evidence can be cited.
"""
import logging
import re
from collections.abc import Callable
from typing import NamedTuple

import numpy as np

from app.services import embeddings
from app.types import Passage, VersionNote

log = logging.getLogger("policylens.conflicts")

TOP_K = 5
MIN_COSINE = 0.6
# Wording check: Jaccard overlap of the content words around two values. 0.5 was the
# strictest value that still caught the known Nexora conflict (dinner €35 vs €30) when
# measured over every cross-document section pair of data/sample_documents_src.
MIN_CONTEXT_OVERLAP = 0.5
WINDOW_BEFORE = 8  # tokens before a value that describe it
WINDOW_AFTER = 4   # tokens after a value that describe it

SimilarityFn = Callable[[list[str]], "np.ndarray | None"]

# ---------------------------------------------------------------- value extraction
_NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_VALUE_RE = re.compile(
    rf"(?P<cur1>€|\$|₹|\b(?:EUR|USD|INR|Rs\.?))\s?(?P<n1>{_NUM})"
    rf"|(?<![\w.,])(?P<n2>{_NUM})\s?(?P<cur2>€|(?:EUR|USD|INR|euros?|dollars?|rupees?)\b)"
    rf"|(?<![\w.,])(?P<n3>{_NUM})\s?(?P<pct>%|percent\b|per\s?cent\b)"
    rf"|(?<![\w.,])(?P<n4>{_NUM})(?:\s|-)?(?P<qual>calendar\s|working\s|business\s)?"
    rf"(?P<tu>minutes?|hours?|days?|weeks?|months?|years?)\b",
    re.IGNORECASE,
)
_CURRENCY = {
    "€": "EUR", "eur": "EUR", "euro": "EUR", "euros": "EUR",
    "$": "USD", "usd": "USD", "dollar": "USD", "dollars": "USD",
    "₹": "INR", "inr": "INR", "rs": "INR", "rs.": "INR", "rupee": "INR", "rupees": "INR",
}
# Segment boundaries: sentence ends, blank lines, and new bullet / numbered list items.
_SEGMENT_RE = re.compile(r"(?<=[.!;])\s+|\n\s*\n|\n(?=\s*(?:[-•*]|\d+[.)]\s))")
_WORD_RE = re.compile(r"[a-zà-ÿ]+")
_STOPWORDS = frozenset("""
a an and are as at be been but by can could do does for from has have if in into is it its
may might must no not of on or our per shall should so such than that the their them then there
these they this to up upon was we were what when where which while who will with within without
you your more less least most maximum minimum max min over under above below after before
until about only also each any all other same both every than via
calendar working business minute minutes hour hours day days week weeks month months year years
eur euro euros usd dollar dollars inr rupee rupees percent cent
""".split())


class Mention(NamedTuple):
    unit: str
    value: float
    raw: str
    context: frozenset[str]
    snippet: str


_CLAUSE_WORDS = {"and", "or", "but"}


def _clause_break(token: str) -> bool:
    """A token that ends the description of a value: a trailing comma/semicolon, and/or/but, or another number."""
    return token.endswith((",", ";")) or token.lower() in _CLAUSE_WORDS or any(c.isdigit() for c in token)


def extract_mentions(text: str) -> list[Mention]:
    """Every number-with-unit in the text, with the content words that describe it.

    The words are taken from just before the value (up to WINDOW_BEFORE tokens) and just
    after it (up to WINDOW_AFTER tokens), stopping at a comma, "and"/"or" or another
    number, so "lunch up to €25 and dinner up to €30" gives {lunch} and {dinner}.
    """
    mentions: list[Mention] = []
    for segment in _SEGMENT_RE.split(text or ""):
        for m in _VALUE_RE.finditer(segment):
            unit, number = _unit_and_number(m)
            if unit is None:
                continue
            before: list[str] = []
            for tok in reversed(segment[: m.start()].split()[-WINDOW_BEFORE:]):
                if _clause_break(tok):
                    break
                before.insert(0, tok)
            after: list[str] = []
            for tok in segment[m.end():].split()[:WINDOW_AFTER]:
                if _clause_break(tok) and not tok.endswith((",", ";")):
                    break
                after.append(tok)
                if tok.endswith((",", ";")):
                    break
            snippet = " ".join(before + [m.group(0).strip()] + after).strip(" ,;")
            mentions.append(Mention(unit, number, m.group(0).strip(), _content_words(" ".join(before + after)), snippet))
    return mentions


def _unit_and_number(m: re.Match) -> tuple[str | None, float]:
    if m.group("n1"):
        unit, num = _CURRENCY.get(m.group("cur1").lower().strip()), m.group("n1")
    elif m.group("n2"):
        unit, num = _CURRENCY.get(m.group("cur2").lower()), m.group("n2")
    elif m.group("n3"):
        unit, num = "%", m.group("n3")
    else:
        base = m.group("tu").lower().rstrip("s")
        qual = (m.group("qual") or "").strip().lower()
        unit = "working days" if base == "day" and qual in ("working", "business") else base + "s"
        num = m.group("n4")
    return unit, float(num.replace(",", ""))


def _content_words(text: str) -> frozenset[str]:
    words = set()
    for w in _WORD_RE.findall(text.lower()):
        if len(w) < 3 or w in _STOPWORDS:
            continue
        words.add(_stem(w))
    return frozenset(words)


_SUFFIXES = ("ations", "ation", "ings", "ing", "ed", "es", "al", "s", "e")


def _stem(word: str) -> str:
    """Very light stemming so claimed/claim, approval/approve, expenses/expense match."""
    for suffix in _SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


# ---------------------------------------------------------------- similarity
def embedding_similarity(texts: list[str]) -> np.ndarray | None:
    """Pairwise cosine of passage texts, or None when embeddings are unavailable.

    Rows that come back as zero vectors become NaN, so they are never read as "similar".
    """
    if not texts or not embeddings.available():
        return None
    vecs = np.asarray(embeddings.encode(texts), dtype=np.float32)
    norms = np.linalg.norm(vecs, axis=1)
    usable = norms > 1e-6
    if not usable.any():
        return None
    safe = np.where(usable[:, None], vecs / np.where(norms[:, None] > 0, norms[:, None], 1.0), 0.0)
    sims = safe @ safe.T
    sims[~usable, :] = np.nan
    sims[:, ~usable] = np.nan
    return sims


# ---------------------------------------------------------------- detection
def detect_conflicts(current_passages: list[Passage], similarity: SimilarityFn | None = None) -> list[VersionNote]:
    """Conflict notes among the top-5 passages of current documents (caller filters to current)."""
    top = sorted(current_passages, key=lambda p: (p["rank"], p["chunk_id"]))[:TOP_K]
    if len(top) < 2 or len({p["doc_id"] for p in top}) < 2:
        return []

    sims = (similarity or embedding_similarity)([p["text"] for p in top])
    if sims is None:
        log.debug("embeddings unavailable: conflict detection uses the wording check only")
    mentions = [extract_mentions(p["text"]) for p in top]

    notes: list[VersionNote] = []
    seen_pairs: set[tuple[int, int]] = set()
    seen_findings: dict[tuple, VersionNote] = {}
    for i in range(len(top)):
        for j in range(i + 1, len(top)):
            a, b = top[i], top[j]
            if a["doc_id"] == b["doc_id"]:
                continue  # same document: not a cross-document conflict
            pair = tuple(sorted((a["chunk_id"], b["chunk_id"])))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)

            cosine = _pair_similarity(sims, i, j)
            if cosine is not None and cosine < MIN_COSINE:
                continue
            findings = _compare_mentions(mentions[i], mentions[j])
            new_findings = []
            for ma, mb in findings:
                key = (frozenset((a["doc_id"], b["doc_id"])), ma.unit,
                       frozenset({(a["doc_id"], ma.value), (b["doc_id"], mb.value)}))
                if key in seen_findings:  # same values, same two documents, other chunks
                    note = seen_findings[key]
                    note["chunk_ids"].extend(c for c in (a["chunk_id"], b["chunk_id"]) if c not in note["chunk_ids"])
                    continue
                new_findings.append((key, ma, mb))
            if not new_findings:
                continue
            note = VersionNote(
                kind="conflict",
                message=_message(a, b, [(ma, mb) for _, ma, mb in new_findings]),
                doc_ids=[a["doc_id"], b["doc_id"]],
                chunk_ids=[a["chunk_id"], b["chunk_id"]],
            )
            for key, _, _ in new_findings:
                seen_findings[key] = note
            notes.append(note)
    return notes


def _pair_similarity(sims: np.ndarray | None, i: int, j: int) -> float | None:
    if sims is None:
        return None
    value = float(sims[i, j])
    return None if np.isnan(value) else value


def _overlap(a: frozenset[str], b: frozenset[str]) -> float:
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def _compare_mentions(ma_list: list[Mention], mb_list: list[Mention]) -> list[tuple[Mention, Mention]]:
    """Values that describe the same thing (mutual best wording match) but differ."""

    def matches(m: Mention, others: list[Mention]) -> list[Mention]:
        """Same-unit values in `others` whose wording best matches m (ties kept)."""
        scored = [(_overlap(m.context, o.context), o) for o in others if o.unit == m.unit]
        scored = [(s, o) for s, o in scored if s >= MIN_CONTEXT_OVERLAP]
        if not scored:
            return []
        best = max(s for s, _ in scored)
        return [o for s, o in scored if s == best]

    findings: list[tuple[Mention, Mention]] = []
    seen: set[tuple] = set()
    for ma in ma_list:
        best_b = matches(ma, mb_list)
        if not best_b or any(_same_value(ma, mb) for mb in best_b):
            continue  # nothing comparable, or the documents agree
        for mb in best_b:
            if ma not in matches(mb, ma_list):
                continue  # not each other's best match: probably about different things
            if any(_same_value(mb, other) for other in matches(mb, ma_list)):
                continue
            key = (ma.unit, ma.value, mb.value)
            if key not in seen:
                seen.add(key)
                findings.append((ma, mb))
    return findings


def _same_value(a: Mention, b: Mention) -> bool:
    return abs(a.value - b.value) < 1e-9


def _label(p: Passage) -> str:
    version = (p.get("version") or "").strip()
    name = f"{p['doc_title']} v{version}" if version else p["doc_title"]
    return f"{name}, {p['section']}" if p.get("section") else name


def _message(a: Passage, b: Passage, findings: list[tuple[Mention, Mention]]) -> str:
    parts = [f'{_label(a)} says "{ma.snippet}" but {_label(b)} says "{mb.snippet}"' for ma, mb in findings]
    return "Possible conflict between current documents: " + "; ".join(parts) + ". Both sources are cited; check with the policy owner."
