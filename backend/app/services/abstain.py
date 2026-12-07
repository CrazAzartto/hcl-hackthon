"""Evidence gate — decide to abstain BEFORE calling the LLM (FR-06, ARCHITECTURE §7.3 step 1). Owner: Sunny (Member 3 – RAG & AI Question Answering).

Why a gate before the LLM? An LLM given weak passages tends to "helpfully" answer anyway. Refusing
early, with a reason the user can act on, is safer for compliance than a confident wrong answer.

Checks, in order (first match wins):
  1. restricted_only      — nothing usable that the user may see, but restricted documents matched.
                            Answer gives NO titles or text (only that something is not available).
  2. ambiguous_question   — fewer than 3 content words ("what's the limit?") → clarifying question
                            listing the candidate topics found in the top passages.
  3. no_supporting_passage — no passage at all, or (embeddings on) top cosine < 0.35 and BM25 ≈ 0.
  4. weak_evidence        — the best of the top passages covers < 30 % of the question's content words.

BM25-only mode (DISABLE_EMBEDDINGS=true or model failed): every score_vec is 0, so the cosine rule is
skipped and we rely on BM25 + word coverage — otherwise every question would be refused.

The small text helpers (STOPWORDS, content_words, stem) live here and are reused by
extractive.py and citations.py so all three modules agree on what a "content word" is.
"""
import re

from app.types import Passage

# ---- thresholds (tune here; explained in ARCHITECTURE §7.3) ----
MIN_COSINE = 0.35  # below this the best passage is not semantically about the question
BM25_ZERO = 1e-6  # "BM25 ≈ 0": no keyword of the question occurs in the passage
MIN_COVERAGE = 0.30  # share of question content words that must appear in a top passage
# When restricted documents outrank everything the user can see, a visible passage must cover at least
# half of the question: otherwise it is a different topic that merely shares a few words (e.g. a data-breach
# rule answering a Sev-1 incident question). No answerable employee question in data/eval_questions.csv has
# any restricted match, so this only affects questions whose real answer is in a restricted document.
MIN_COVERAGE_IF_RESTRICTED = 0.50
MIN_CONTENT_WORDS = 3  # shorter questions are too vague to answer reliably
COVERAGE_TOP_N = 3  # check the best of the top 3, so a slightly mis-ranked passage doesn't trigger a refusal
MAX_TOPICS = 3  # candidate topics listed in a clarifying question

RESTRICTED_ANSWER = "I can't answer from documents available to you."

# One shared stop-word list: function words + question words that carry no evidence.
STOPWORDS = {
    "a", "about", "after", "all", "also", "am", "an", "and", "any", "are", "as", "at", "be", "been", "being",
    "but", "by", "can", "could", "did", "do", "does", "for", "from", "get", "had", "has", "have", "he", "her",
    "here", "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "know", "many", "may", "me",
    "much", "must", "my", "no", "not", "of", "on", "or", "our", "please", "s", "she", "should", "so", "t",
    "tell", "than", "that", "the", "their", "them", "then", "there", "these", "they", "this", "those", "to",
    "us", "was", "we", "were", "what", "whats", "when", "where", "which", "who", "whom", "why", "will",
    "with", "within", "would", "you", "your",
}
# Words found in almost every policy: they count as content words for "is the question specific
# enough?", but they are ignored when measuring evidence coverage (they prove nothing).
GENERIC_WORDS = {
    "policy", "policies", "company", "employee", "employees", "document", "documents", "rule", "rules",
    "procedure", "procedures", "guideline", "guidelines", "sop", "staff",
}

_TOKEN = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")


def stem(word: str) -> str:
    """Very light plural folding ('claims' → 'claim', 'policies' → 'policy') so matching is fairer."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def content_words(text: str) -> list[str]:
    """Lowercased, stemmed words that carry meaning (stop words and 1-letter tokens removed).

    Numbers are kept whole ("INR 2,000" → "2000"). Order is preserved; duplicates removed.
    """
    seen: dict[str, None] = {}
    for token in _TOKEN.findall(text.lower().replace("'", "")):
        token = token.replace(",", "")
        if token in STOPWORDS or (len(token) < 2 and not token.isdigit()):
            continue
        seen.setdefault(stem(token), None)
    return list(seen)


# ---- the gate ----
def _decision(reason: str, answer: str, missing: str | None = None, clarifying: str | None = None) -> dict:
    return {"abstain_reason": reason, "answer": answer, "missing_evidence": missing, "clarifying_question": clarifying}


def _label(p: Passage) -> str:
    version = f" v{p['version']}" if p["version"] else ""
    return f"{p['doc_title']}{version} §{p['section']}"


def _coverage(question_words: list[str], p: Passage) -> tuple[float, list[str]]:
    """Share of the question's (non-generic) content words found in a passage, plus the missing words."""
    wanted = [w for w in question_words if w not in GENERIC_WORDS] or question_words
    if not wanted:
        return 0.0, []
    have = set(content_words(f"{p['doc_title']} {p['section']} {p['text']}"))
    missing = [w for w in wanted if w not in have]
    return 1 - len(missing) / len(wanted), missing


def best_coverage(question: str, passages: list[Passage]) -> tuple[float, Passage | None, list[str]]:
    """Best coverage among the top passages → (coverage, that passage, words it is missing)."""
    words = content_words(question)
    best: tuple[float, Passage | None, list[str]] = (0.0, None, words)
    for p in passages[:COVERAGE_TOP_N]:
        cov, missing = _coverage(words, p)
        if best[1] is None or cov > best[0]:
            best = (cov, p, missing)
    return best


def embeddings_used(passages: list[Passage]) -> bool:
    """False in BM25-only mode: retrieval then reports score_vec = 0 for every passage."""
    return any(p.get("score_vec", 0.0) for p in passages)


def _no_support(passages: list[Passage]) -> bool:
    """§7.3: top cosine < 0.35 AND top BM25 ≈ 0. Only meaningful when embeddings are on."""
    if not passages:
        return True
    if not embeddings_used(passages):
        return max(p["score_bm25"] for p in passages) <= BM25_ZERO
    top_cos = max(p["score_vec"] for p in passages)
    top_bm25 = max(p["score_bm25"] for p in passages)
    return top_cos < MIN_COSINE and top_bm25 <= BM25_ZERO


def _clarifying_question(passages: list[Passage]) -> str:
    topics: list[str] = []
    for p in passages:
        label = _label(p)
        if label not in topics:
            topics.append(label)
        if len(topics) == MAX_TOPICS:
            break
    if not topics:
        return "Could you add more detail — which policy, and which rule or amount you mean?"
    return f"Which topic do you mean: {'; '.join(topics)}? Please add more detail (policy, situation or amount)."


def gate(question: str, passages: list[Passage], filtered_restricted: int = 0) -> dict | None:
    """Return an abstain decision dict, or None when the evidence is good enough to answer.

    Decision keys: abstain_reason, answer, missing_evidence, clarifying_question.
    """
    coverage, best, missing_words = best_coverage(question, passages)
    visible_is_weak = _no_support(passages) or coverage < MIN_COVERAGE_IF_RESTRICTED

    if filtered_restricted > 0 and visible_is_weak:
        return _decision("restricted_only", RESTRICTED_ANSWER)

    if len(content_words(question)) < MIN_CONTENT_WORDS:
        return _decision(
            "ambiguous_question",
            "Your question is too short to answer reliably from the policy documents.",
            missing="The question does not say which policy, situation or rule it is about.",
            clarifying=_clarifying_question(passages),
        )

    if _no_support(passages):
        return _decision(
            "no_supporting_passage",
            "The supplied documents do not answer this question.",
            missing="No passage in the documents available to you matches the question.",
        )

    if coverage < MIN_COVERAGE:
        return _decision(
            "weak_evidence",
            "The supplied documents do not clearly answer this question.",
            missing=f"The closest passage ({_label(best)}) does not mention: {', '.join(missing_words[:6])}.",
        )
    return None
