# Sample data

The policy documents, their metadata, the broken test files and the evaluation questions come from
[enterprise-ai-knowledge-assistant](https://github.com/Thierry-Daconceicao-Alvares/enterprise-ai-knowledge-assistant)
by Thierry Daconceição Alvares, commit `f83d751`, used under the MIT License (see [LICENSE-sample-data.txt](LICENSE-sample-data.txt)).

All documents are **synthetic**: the company, Nexora Industries, is fictional. No real or confidential data is used.
We use only the data from that project; the application code in this repository is our own.

## What is where

| Path | What it holds | Used by |
|---|---|---|
| `data/sample_documents/` | 32 policy documents: 16 PDF, 10 DOCX, 6 TXT | Ingestion (M2), everyone |
| `data/sample_documents_src/` | The same documents as Markdown, each with a header holding `doc_id`, `title`, `version`, `effective_date`, `owner`, `status` | Document registry (M2, M4) |
| `eval/fixtures/` | Broken files: empty TXT, a fake PDF, a scanned page, a truncated DOCX, an XLSX | Ingestion error handling (M2) |
| `eval/dataset.jsonl` | 62 labelled test questions with expected behaviour, relevant sections and reference answers | Evaluation (M5) |

## Built-in test cases

| Case | Documents |
|---|---|
| Old vs new version | `NX-IT-002` password policy 2021 vs v2.0; `NX-PUR-002` delegation of authority v1.0 (2023) vs v2.0 |
| Hidden prompt injection | `falcon-logistics_service-overview.pdf` (external supplier brochure) |
| Unreadable or invalid files | everything in `eval/fixtures/` |

Not covered yet: a **restricted (HR-only)** document for access control (FR-07). We add our own.
