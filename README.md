# Enterprise AI Customer Intelligence & Operations Platform

A local-first, end-to-end implementation of the supplied Yoho Technologies assessment. Python 3.11+, FastAPI, scikit-learn, PyTorch, Ollama-compatible LLM calls, PostgreSQL/SQLite persistence, Qdrant-compatible vector architecture, and a responsive HTML dashboard.

## Quick start (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python scripts\generate_demo_data.py
python scripts\train_models.py
python scripts\run_ingestion.py
python scripts\build_corpus.py
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. Demo API key is `local-dev-key` (change it in `.env`). The app starts with SQLite for zero-friction local development. Set `DATABASE_URL` to PostgreSQL to use a production database. Set `OLLAMA_BASE_URL`, `OLLAMA_MODEL` and `OLLAMA_EMBED_MODEL` to enable local Ollama generation/embeddings; deterministic safe fallbacks are provided for offline demos.

Optional local LLM:
```powershell
ollama pull llama3.2
ollama pull nomic-embed-text
```

## Main endpoints

- `GET /health`
- `POST /predict/churn`
- `POST /predict/ticket`
- `POST /analyze/document`
- `POST /search`
- `POST /chat` (Server-Sent Events)
- `POST /agent/run`
- `POST /agent/approve/{action_id}`
- `GET /agent/pending`
- `GET /analytics/summary`
- `GET /usage/summary` — persisted monthly token and estimated cost totals.
- `GET /usage/records?limit=100` — recent per-request usage ledger.
- `PUT /usage/budget` — update the monthly USD budget (API-key protected).

Protected endpoints require `x-api-key`. Interactive API docs: `/docs`.

## Project map

- `app/ingestion`: object-oriented CSV/XLSX/JSON ingestion, API enrichment, cleaning, joins, EDA and charts.
- `app/ml`: leakage-safe sklearn pipelines, revenue/churn/segmentation, ticket TF-IDF baseline, PyTorch ticket network and optional transformer fine-tuning hooks.
- `app/rag`: mixed-file loaders, overlap chunking, BM25 + dense retrieval, RRF, reranking, citations and unknown-answer fallback.
- `app/agent`: bounded ReAct-style tool loop, six schema-described tools, HITL, memory, guardrails and audit.
- `app/documents`: structured resume/evaluation extraction using Ollama when available and validated fallback.
- `app/db`: SQLite/PostgreSQL-compatible SQLAlchemy models and persistence.
- `frontend`: dashboard UI.
- `data`: generated demo data and 50+ internal knowledge files.
- `evaluation`: golden RAG question set and evaluation script.
- `tests`: API, guardrail, approval and core logic tests.

## Security notes

This repository is an assessment/demo baseline, not a certified production deployment. Replace demo credentials, terminate TLS at a trusted reverse proxy, use managed secrets, enable database backups, configure an authenticated identity provider, and review legal/privacy requirements before using real employee/customer data. Email and CRM writes are intentionally mocked. All write/send agent actions require explicit approval; the agent cannot approve its own actions.

## Evaluation

```powershell
pytest -q
python scripts\run_rag_evaluation.py
python scripts\export_eda.py
```

RAG evaluation uses the supplied 25-question golden set and reports retrieval-based metrics. A faithfulness score above 0.85 is a measured acceptance target, not something that can honestly be guaranteed on arbitrary documents/models. The report records actual results. DistilBERT fine-tuning and baseline comparison are reproducible through `scripts/train_ticket_transformer.py`; transformer performance depends on training data and hardware and is not hard-coded to claim it beats TF-IDF.

## Git workflow

```bash
git init
git checkout -b feature/enterprise-ai-platform
git add .
git commit -m "Build enterprise AI customer intelligence platform"
# Push branch and open a PR in your Git hosting provider.
```

## Optional advanced RAG / NLP capabilities

Install `requirements-optional.txt` for PyTorch, Hugging Face DistilBERT, Gensim, RAGAS, sentence-transformers and Qdrant client support. To enable local dense vectors and Qdrant persistence, pull `nomic-embed-text`, set `RAG_USE_OLLAMA_EMBEDDINGS=true`, and configure `QDRANT_URL` (plus `QDRANT_API_KEY` when required). Query rewriting, HyDE and cross-encoder reranking are opt-in through `RAG_ENABLE_QUERY_REWRITE`, `RAG_ENABLE_HYDE` and `RAG_ENABLE_RERANKER`. Without these flags, BM25 retrieval remains available without external services.

## Known assessment acceptance gaps to verify before submission

The included generated data is synthetic and intentionally small. The recorded churn metrics are weak and should not be presented as production-quality prediction. The DistilBERT fine-tuning script is supplied but its training run and TF-IDF-vs-DistilBERT benchmark have not been executed in this environment. The 25-question run records retrieval success, but `faithfulness` remains `null` until a RAGAS evaluator is run with reference answers and a configured judge model; therefore the required `>0.85` faithfulness benchmark is **not yet verified**. Qdrant, dense Ollama embeddings, HyDE, query rewriting and cross-encoder reranking require the optional packages/services and flags described above. The agent currently uses a deterministic intent router and bounded ReAct-style trace rather than an unrestricted LLM planner. The email tool is a mock and never sends a real email. These boundaries are explicit so the demo does not falsely claim unmeasured acceptance.

## Updated employee-facing interface (December 2026)

- Knowledge RAG in the web UI now uses the streaming `/chat` endpoint and renders a readable answer with source chips; it no longer prints the `/search` retrieval JSON payload.
- If Ollama is unavailable or returns malformed JSON, RAG displays a readable extractive answer from retrieved passages with `[Source: filename, Page X]` citations.
- Resume analysis now has a deterministic local extraction path (name, email, phone, skills, education, experience when explicitly stated, strengths, gaps, and a transparent keyword-overlap fit estimate). Ollama is optional enrichment, not a requirement for the endpoint to return useful results.
- Resume results render as a candidate profile, fit-score card, skills tags, strengths, gaps, and assessment explanation.
- Ticket and agent results are rendered as readable UI cards/fields rather than raw JSON dumps.
- PDF/TXT uploads are supported by `POST /analyze/document`; the browser UI accepts files up to 10 MB.

### Optional Ollama setup

Install Ollama, start its service, and pull the configured model (default `llama3.2`). The app still runs without Ollama; document analysis uses local rule-based extraction and RAG uses an evidence-based extractive fallback. To change the model, update `OLLAMA_MODEL` in `.env`.

### Updated verification

Run `pytest -q` from the project root. The current local verification suite contains 16 passing tests, including resume field extraction and streaming chat response checks. Run `node --check frontend/app.js` to validate frontend JavaScript syntax.


## Customer Intelligence and Data Engineering UI

The sidebar includes separate **Customer Intelligence** and **Data Engineering** workspaces. Customer Intelligence exposes churn, revenue and K-Means segment inference using the saved training pipelines. Data Engineering displays the available CSV/Excel/JSON input inventory and the five generated EDA charts.

After extracting the project, run `python scripts/train_models.py` before starting the server. The customer prediction endpoints are `POST /predict/churn`, `POST /predict/revenue`, and `POST /predict/segment`; the dashboard reads `GET /customer/overview` and `GET /data/overview`.

The included demonstration customer data is synthetic. The measured churn scores in `artifacts/models/training_metrics.json` are weak and are not production-ready; replace the synthetic records with representative labelled company data and retrain before operational use.


## Data Engineering workflow (updated)

Open **Data Engineering** in the sidebar:
1. Review the CSV, Excel and JSON inventory, including row/column counts, missing cells and duplicate rows.
2. Select **Run data workflow** to clean the customer, sales and employee datasets.
3. The workflow writes cleaned files under `data/processed/`, creates INNER/LEFT/OUTER customer-sales joins, computes revenue/customer aggregates by plan, and attempts REST enrichment using the server-side `EXTERNAL_API_URL` setting.
4. The API enrichment status explicitly reports failures or zero identifier matches; the browser cannot supply an arbitrary URL.
5. Five dataset-aware Matplotlib charts and `artifacts/eda/exploratory_summary.json` are regenerated. The missing-value chart explicitly says **No missing values detected** when the dataset has no nulls.

New endpoints:
- `GET /data/overview`
- `POST /data/run`

Run `pytest -q` to execute the API, ingestion and EDA tests.


## Operations Agent security UX update

- Prompt-injection attempts submitted to `/agent/run` are recorded as `prompt_injection_blocked` audit events and returned as a structured `status: blocked` security outcome.
- A blocked request is treated as an expected security decision, not an application outage. No agent tool is executed.
- The Operations Agent page renders the security checks, execution state and next step in a readable security panel.
- Normal agent runs show a concise summary and a collapsible execution trace. Write/send actions continue to require explicit human approval.
- Verification after this update: `python -m compileall -q app scripts tests`, `pytest -q` (26 passed), and `node --check frontend/app.js`.

## Audit & Security workspace

The sidebar includes an **Audit & Security** page backed by the `audit_logs` database table. It provides:

- Persisted event history for agent runs, human approval decisions and blocked prompt-injection attempts.
- Summary counts, event-type filtering and text search.
- CSV export of the most recent matching records (up to 500).
- API-key protection on all audit endpoints.

Audit API endpoints:

- `GET /audit/summary` — event totals and decision counts.
- `GET /audit/logs?event=agent_run&q=customer&limit=200` — filtered event history.
- `GET /audit/export.csv?limit=500` — CSV export.

The audit page is read-only. It does not approve, reject or execute actions. Audit records are persisted in the configured application database.


## Usage and cost controls

Usage and budget controls remain available at the API/service layer through persistent SQLAlchemy tables (`usage_records` and `budget_settings`). Successful Ollama generation calls record the model, operation, prompt/completion token counts, estimated cost and timestamp. The Usage & Cost dashboard is exposed in the sidebar and displays monthly totals, recent per-request usage, configurable monthly budget, and the configured per-run token/cost caps. The monthly budget can still be managed through `PUT /usage/budget`, and changes are written to the Audit & Security event history.

Cost calculation uses `INPUT_COST_PER_1K_TOKENS_USD` and `OUTPUT_COST_PER_1K_TOKENS_USD`. Both default to `0.0` because local Ollama does not charge per token. If you want to model an equivalent hosted-model rate, set these values in `.env`. The generation path counts prompt tokens with tiktoken when installed, reserves output tokens within `MAX_RUN_TOKENS`, and checks both the monthly budget and `MAX_RUN_COST_USD` before making a generation request. Requests blocked by token or cost limits are recorded with a blocked status and an audit event. These figures are application estimates, not provider invoices; embedding calls and non-LLM ML inference are not included in the generation ledger. Existing SQLite databases receive the new tables automatically at application startup via SQLAlchemy `create_all`.

New endpoints:
- `GET /usage/summary`
- `GET /usage/records?limit=100`
- `PUT /usage/budget` with JSON body `{\"monthly_budget_usd\": 25.00}`

Verification after the Usage & Cost dashboard and limit-enforcement update: `python -m compileall -q app scripts tests`, `node --check frontend/app.js`, and `pytest -q` (35 tests passed).
