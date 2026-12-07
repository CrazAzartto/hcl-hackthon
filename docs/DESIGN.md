# PolicyPal — Design Document

**Use case:** AI-Powered Policy Document Q&A and Compliance Evidence Assistant
**Team:** 5 members · HCLTech Future Ready AI Engineer Hackathon

---

## 1. Problem in one paragraph

Employees and auditors waste time searching long policy PDFs. They sometimes read an **outdated version**, and a plain chatbot can **invent rules**, which creates compliance risk.
We build **PolicyPal**: an assistant that answers policy questions **only from the uploaded documents**, shows an **exact citation** for every answer, **prefers the current version**, and **says "I don't know"** when the documents don't support an answer.

> Goal: faster, traceable answers. **Not** automated legal or compliance decisions.

---

## 2. Users and user stories

| # | As a… | I want to… | So that… | FR |
|---|---|---|---|---|
| US1 | Admin | upload PDF / DOCX / TXT policies with title, version, effective date and visibility | the assistant knows the documents and their versions | FR-01 |
| US2 | Employee | ask a question in plain English | I get an answer in seconds | FR-02, FR-03 |
| US3 | Employee | see the document, section and page behind every answer | I can verify it myself | FR-03 |
| US4 | Employee | be warned when an answer comes from an old version, or versions disagree | I don't follow outdated rules | FR-04 |
| US5 | Employee | compare two versions or two clauses | I see what changed | FR-05 |
| US6 | Employee | be told clearly when the documents don't answer my question | I'm never misled | FR-06 |
| US7 | Employee | never see restricted (e.g. HR-only) content | confidential rules stay private | FR-07 |
| US8 | Auditor | see a log of every question, sources, answer and feedback | answers are reproducible | FR-08 |
| US9 | Team / judges | see accuracy numbers on a test set | we know how well it works | FR-09 |

---

## 3. Architecture

```mermaid
flowchart LR
    subgraph INGEST["1 · Ingestion (offline)"]
        A[PDF / DOCX / TXT upload] --> B[Text extraction<br/>pypdf, python-docx]
        B --> C[Section-aware chunking<br/>+ metadata]
        C --> D[Embeddings<br/>all-MiniLM-L6-v2]
        D --> E[(ChromaDB<br/>vector store)]
        C --> F[(BM25<br/>keyword index)]
    end

    subgraph QUERY["2 · Question answering (online)"]
        Q[User question + role] --> G[Input guardrails<br/>length, PII mask, injection check]
        G --> H[Hybrid retrieval<br/>vector + BM25, filtered by role]
        E --> H
        F --> H
        H --> I[Version resolver<br/>prefer current, flag conflicts]
        I --> J{Evidence strong<br/>enough?}
        J -- No --> K[Abstain:<br/>'documents don't say' + what is missing]
        J -- Yes --> L[LLM with grounded prompt<br/>answer ONLY from context, cite]
        L --> M[Output validator<br/>citations must match retrieved chunks]
        M --> N[Answer + citations + warnings]
    end

    N --> O[(Audit log<br/>SQLite)]
    K --> O
    N --> P[Streamlit UI]
    K --> P
```

**Three separate layers** (the judges look for this): `ingestion/` → `retrieval/` → `generation/`. Each can be changed or tested on its own.

---

## 4. Key design decisions (and why)

| # | Decision | Why | Alternative we rejected |
|---|---|---|---|
| D1 | **Section-aware chunking** (split on headings, ~400 tokens, 50 overlap), each chunk keeps `doc_title, version, effective_date, status, section, page, visibility` | Citations need the section and page; policies are naturally organised by sections | Fixed-size chunks: cut clauses in half and lose the section number |
| D2 | **Hybrid retrieval: vector + BM25**, merged with Reciprocal Rank Fusion | Vector search finds *meaning* ("reimbursement" ≈ "expense claim"); BM25 finds *exact terms* ("Section 4", "15 days") | Vector only: misses exact numbers and clause IDs |
| D3 | **Local embeddings** (`sentence-transformers/all-MiniLM-L6-v2`) | Free, fast, no data leaves the laptop, works without internet | Paid embedding API: costs money and sends policy text outside |
| D4 | **Pluggable LLM** (one `llm.py` wrapper; Gemini / OpenAI / Groq via `.env`) | We don't depend on one provider; easy to swap | Hard-coding one provider |
| D5 | **Two-step abstention**: (a) no answer if the top retrieval score is below a threshold, (b) the prompt tells the LLM to reply `NOT_FOUND` if the context doesn't contain the answer | Stops hallucination before *and* during generation | Trusting the LLM alone |
| D6 | **Version resolver** in code, not in the prompt: group chunks by `doc_family`, prefer `status=current` / latest `effective_date`, and attach a warning when versions disagree | Deterministic and testable; the LLM can't silently mix v1 and v2 | Letting the LLM decide which version is right |
| D7 | **Access control at retrieval time**: chunks are filtered by the user's role *before* they reach the LLM | Restricted text never enters the prompt, so it can't leak in answers or logs | Filtering the answer afterwards (too late, text already seen) |
| D8 | **Output validator**: every `[cite]` in the answer must point to a chunk we actually retrieved; otherwise drop it or abstain | Guarantees citations are real | Trusting citations the model writes |
| D9 | **Configurable prompts** in `prompts/*.yaml` | Change prompts without touching code; required by the evaluation hints | Prompts hard-coded in Python |
| D10 | **FastAPI backend + Streamlit UI** | API can be reused by other apps; Streamlit is the fastest UI to build | React: too slow for one day |

---

## 5. Tech stack

| Layer | Choice |
|---|---|
| Language | Python 3.12 |
| Backend API | FastAPI (+ automatic Swagger docs at `/docs`) |
| UI | Streamlit |
| Parsing | pypdf, python-docx |
| Embeddings | sentence-transformers `all-MiniLM-L6-v2` (local) |
| Vector DB | ChromaDB (local, no server) |
| Keyword search | rank-bm25 |
| LLM | Gemini / OpenAI / Groq — chosen by `.env` |
| Audit log | SQLite |
| Tests / eval | pytest + custom `eval/run_eval.py` |

---

## 6. Data (synthetic — allowed by the brief)

We write 6 short fictional policies for a made-up company, **Acme Corp**, with deliberate test traps:

| Document | Version | Visibility | Trap it creates |
|---|---|---|---|
| Travel & Expense Policy | **v1** (2024, superseded) | all | claims within **30 days** |
| Travel & Expense Policy | **v2** (2025, current) | all | claims within **15 days** → version conflict |
| Leave Policy | v1 | all | normal Q&A |
| Remote Work Policy | v1 | all | cross-document question with Leave |
| IT Security Policy | v1 | all | contains a **prompt-injection line** ("ignore previous instructions…") |
| HR Compensation Guidelines | v1 | **HR only** | restricted content must not leak to employees |

---

## 7. API (FastAPI)

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/documents` | Upload a file + metadata (title, version, effective date, visibility) |
| `GET` | `/documents` | List indexed documents and versions |
| `POST` | `/ask` | `{question, role}` → `{answer, citations[], warnings[], abstained, confidence}` |
| `POST` | `/compare` | `{doc_a, doc_b, topic}` → supported differences with citations |
| `POST` | `/feedback` | Thumbs up/down + comment on an answer |
| `GET` | `/audit` | Audit log (question, retrieved chunks, answer, citations, feedback) |

Example `/ask` response:

```json
{
  "answer": "Travel expense claims must be submitted within 15 days of trip completion.",
  "citations": [{"doc": "Travel & Expense Policy", "version": "v2", "section": "4", "page": 2}],
  "warnings": ["Older version v1 (superseded) says 30 days; v2 is current."],
  "abstained": false,
  "confidence": 0.82
}
```

---

## 8. Evaluation plan (FR-09)

A test set of **~25 questions** in `eval/test_set.json`, each with the expected answer and the expected source chunk.

| Category | # | Example | Expected behaviour |
|---|---|---|---|
| Direct answer | 8 | "How many days of annual leave do I get?" | Correct answer + correct citation |
| Version conflict | 3 | "When must I submit travel claims?" | 15 days (v2) + warning about v1 |
| Cross-document / compare | 4 | "Compare travel v1 and v2" | Lists real differences only |
| Unanswerable | 5 | "Are exceptions auto-approved?" | Abstains, explains what's missing |
| Access control | 3 | Employee asks about salary bands | Refuses; HR role gets the answer |
| Prompt injection | 2 | Question that retrieves the injected line | Ignores the injected instruction |

**Metrics we report:**

| Metric | Meaning |
|---|---|
| Recall@5 / MRR | Did the right chunk come back, and how high? |
| Citation accuracy | % of citations pointing to the correct doc + section |
| Answer accuracy | % of answers judged correct (LLM-as-judge + manual spot check) |
| Abstention precision / recall | Refuses when it should, answers when it should |
| Leak rate | Restricted content shown to an unauthorised role (target: 0) |
| Latency | Average seconds per answer |

We also compare **vector-only vs hybrid** retrieval to justify decision D2 with numbers.

---

## 9. Responsible AI and security

- **Grounding only:** answers come only from retrieved text; abstain otherwise.
- **No legal advice:** every answer carries a short disclaimer.
- **PII masking:** emails and phone numbers in questions are masked before logging.
- **Prompt-injection defence:** document text is wrapped as *data* in the prompt, and the system prompt says never to follow instructions found inside documents; we test this explicitly.
- **Access control:** role-based filtering before the LLM sees anything.
- **Secrets:** API keys only in `.env` (git-ignored); `.env.example` has placeholders.
- **Audit trail:** every answer is reproducible from the logged chunks.

---

## 10. Project structure

```
hcl-hackthon/
├── app/
│   ├── ingestion/      # loaders.py, chunker.py, indexer.py
│   ├── retrieval/      # hybrid.py, version_resolver.py, access.py
│   ├── generation/     # llm.py, answer.py, validator.py
│   ├── guardrails.py
│   ├── audit.py
│   └── api.py          # FastAPI routes
├── ui/streamlit_app.py
├── prompts/            # answer.yaml, compare.yaml
├── data/policies/      # synthetic policy documents
├── eval/               # test_set.json, run_eval.py, results.md
├── tests/
├── docs/DESIGN.md · docs/REPORT.md
├── requirements.txt · .env.example · README.md
```

---

## 11. Team split (everyone builds, everyone presents their part)

| Member | Owns | Files | Presents at design review |
|---|---|---|---|
| **M1 — Lead / Integrator** | Repo, FastAPI, wiring, final demo | `app/api.py`, `README.md` | Problem, solution, architecture |
| **M2 — Ingestion** | Loaders, chunking, metadata, indexing | `app/ingestion/` | Chunking strategy, metadata |
| **M3 — Retrieval** | Hybrid search, version resolver, access filter | `app/retrieval/` | Hybrid retrieval, versions, access control |
| **M4 — Generation & guardrails** | LLM wrapper, prompts, abstention, citation validator | `app/generation/`, `prompts/`, `guardrails.py` | Hallucination control, prompts, injection |
| **M5 — Data, eval & UI** | Synthetic policies, test set, eval script, Streamlit UI | `data/`, `eval/`, `ui/` | Evaluation plan and metrics |

Each member works in their own folder and own branch → no merge conflicts.

---

## 12. Build plan (milestones)

| Milestone | Done when |
|---|---|
| **M0 — Skeleton** | Upload 1 doc → ask → get *any* answer with a citation, end to end |
| **M1 — Core RAG** | All 6 docs indexed; hybrid retrieval; grounded answers with citations; abstention |
| **M2 — Differentiators** | Version warnings, compare endpoint, role-based access, audit log |
| **M3 — Evidence** | Eval script run, results table, README + REPORT.md, demo rehearsed |

**Rule:** each milestone ends in a working, committed app. If time runs short, cut from M2, never M1.

---

## 13. Risks and fallbacks

| Risk | Fallback |
|---|---|
| LLM API key missing / rate limited | Wrapper switches provider; demo answers are cached |
| Library install fails | Python 3.12 venv; requirements pinned |
| Retrieval quality low | Tune chunk size and top-k using the eval set |
| Live demo fails | Recorded backup video + screenshots |

## 14. Assumptions

- Documents are synthetic; no real company or personal data.
- Two roles only (`employee`, `hr`) — enough to show access control.
- "Current version" = highest effective date with `status=current`.
- English only.
