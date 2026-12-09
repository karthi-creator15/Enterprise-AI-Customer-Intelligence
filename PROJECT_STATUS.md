# Assessment Traceability & Verification Status

This checklist maps the uploaded two-page assessment to the delivered code. `Implemented` means the code path exists; it does not imply a target benchmark has passed.

| Assessment requirement | Implementation / evidence | Status |
|---|---|---|
| CSV, Excel, JSON ingestion | `app/ingestion/pipeline.py`; generated CSV/XLSX/JSON; `scripts/run_ingestion.py` | Implemented |
| External REST enrichment, timeout/status handling | `DataIngestor.enrich`; configurable endpoint and timeout | Implemented (network-dependent) |
| Missing values, duplicates, types; inner/left/outer joins | `clean`, `merge`, `run_ingestion.py` | Implemented |
| 5+ Matplotlib charts and EDA report | `app/ingestion/eda.py`; `artifacts/eda/` | Implemented |
| Leakage-free churn pipeline, preprocessing and feature engineering | `app/ml/customer.py`; revenue excluded from churn inputs | Implemented |
| Logistic, Decision Tree, Random Forest, XGBoost; F1, ROC-AUC, confusion matrix | `train_models.py`, `training_metrics.json` | Implemented; measured synthetic-data performance is weak |
| Linear, Ridge, Lasso revenue models | `app/ml/customer.py` | Implemented |
| K-Means elbow and silhouette | `app/ml/customer.py` | Implemented |
| Ticket category, priority, sentiment, intent and entities | `app/ml/tickets.py` | Partial: names NER is not a trained NER model |
| TF-IDF baseline and PyTorch Dataset/DataLoader checkpoint | `app/ml/tickets.py`, `app/ml/torch_ticket.py` | Implemented |
| Word2Vec/GloVe exploration | `scripts/word_embeddings_exploration.py` | Optional; requires Gensim/GloVe file |
| Fine-tuned DistilBERT benchmark against baseline | `scripts/train_ticket_transformer.py` | Script supplied; not trained/benchmarked here |
| PDF/text document analysis with structured JSON | `app/documents/analyzer.py`, `/analyze/document` | Implemented; Ollama improves extraction, fallback available |
| Transformer attention, token limits and hallucination brief | `evaluation/transformer_brief.md` | Implemented |
| 50+ mixed-format internal files and 20–30 golden questions | `data/corpus/` (55 files), `evaluation/golden_questions.json` (25) | Implemented (synthetic corpus) |
| Chunk overlap, metadata, hybrid BM25/vector, RRF, rewrite, HyDE, rerank | `app/rag/engine.py`; optional Ollama/Qdrant/cross-encoder flags | Partial until optional services are configured |
| Streaming chat, PostgreSQL conversation persistence, sliding window | `/chat`, SQLAlchemy `Conversation`, configurable `DATABASE_URL` | Implemented; default local mode is SQLite |
| tiktoken, cost tracking and 429 backoff | `app/llm.py`, `usage_records`, budget controls | Implemented for Ollama generation estimates; provider billing reconciliation and embedding costs remain out of scope |
| Strict citations and unknown-answer fallback | `app/rag/engine.py` | Implemented; faithfulness needs evaluation |
| RAGAS faithfulness > 0.85 | Evaluation report | Not verified; report intentionally records `null` rather than inventing a score |
| ReAct agent, 6+ JSON-schema tools, memory and 15-step cap | `app/agent/` and SQLAlchemy memory/audit models | Partial: deterministic bounded tool router; not a full autonomous LLM planner or multi-step loop |
| HITL for write/send tools, audit logs | `/agent/run`, `/agent/approve/{action_id}`, `PendingAction`, `AuditLog` | Implemented for mock write/send tools |
| x-api-key, rate limit, PII and injection guardrails | `app/security.py`, protected routes | Implemented baseline; production IAM and distributed rate limiting remain deployment work |
| Automated endpoint/security tests | `tests/` | 35 tests passing in this environment |
| UI for customer intelligence, data engineering, ticket, RAG, agent and documents | `frontend/` | Customer Intelligence and Data Engineering pages added; RAG streaming UI remains a separate known limitation |
| GitHub feature-branch/PR history and live walkthrough | Requires user's GitHub account and review | Cannot be created from this local artifact |

## Measured local verification

- `python -m compileall -q app scripts tests`: passed.
- `pytest -q`: 35 passed after adding customer prediction, data-inventory, usage dashboard and token/cost cap tests.
- Generated demo records: 600 customers, 1,200 sales, 500 support tickets, 80 employees.
- Generated knowledge corpus: 55 mixed-format files.
- EDA: 5 PNG charts created.
- Golden retrieval evaluation: 25 questions; retrieval success rate is recorded in `artifacts/rag_evaluation.json`; RAGAS faithfulness is not computed.
- Customer model metrics are in `artifacts/models/training_metrics.json`; synthetic-data churn F1 is low and must be improved with representative labelled data.

Do not submit the unverified acceptance criteria as passed. Configure Ollama/Qdrant, install optional dependencies, train DistilBERT, evaluate RAGAS, and run the live walkthrough before claiming full acceptance.

- Customer Intelligence UI: churn, revenue and K-Means segment prediction endpoints smoke-tested successfully.
- Data Engineering UI: structured source inventory and five EDA chart endpoints smoke-tested successfully.


## Audit & Security workspace
- Added a dedicated sidebar page backed by the existing persistent `audit_logs` table.
- Added protected summary, search/filter, and CSV export endpoints.
- Added a responsive event table with timestamps, event details and action IDs.
- CSV cells are escaped against spreadsheet formula injection.
- Automated test suite: 28 tests passing after this update.


## Usage & Cost Governance workspace
- Added persisted `usage_records` and `budget_settings` tables.
- Successful Ollama text-generation calls persist provider/model, operation, prompt/completion tokens and estimated USD cost.
- Added monthly usage summary, recent usage ledger and protected monthly budget update endpoints.
- Added a dedicated Usage & Cost sidebar page with monthly totals, budget editor, per-run cap display and persisted request ledger.
- Budget changes are also recorded in Audit & Security.
- Local Ollama rates default to $0.00; optional per-1,000-token rates are configurable in `.env`. Estimates do not represent provider billing and do not include embeddings or non-LLM model inference.
- Added total-token enforcement (prompt + reserved completion tokens), conservative monthly-budget preflight, per-run cost checks, blocked-request usage records and audit events. Verification: 35 tests passed; Python compilation and frontend JavaScript syntax checks passed.
