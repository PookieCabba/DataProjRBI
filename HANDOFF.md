# nl2sql — Session Handoff

## 1. Project Goal & Current Phase
- **Goal**: Build `nl2sql`, a natural-language-to-SQL analytics tool where a user asks a plain-English question, an LLM generates a read-only SQLite `SELECT` query from the schema, the query executes locally, and a second LLM call explains the results in plain language with an optional Plotly chart.
- **Current Phase**: **Phase 1** (connects directly to a local dummy SQLite database via FastAPI + Angular UI).
- **Phase 2 Compatibility (enforced now, implemented later)**:
  - `pipeline/sql_generator.py` receives only the schema text and question (never data rows).
  - `pipeline/explainer.py` receives only a `pandas.DataFrame` argument (never touches the DB).
  - Every LLM prompt/response is appended to `logs/llm_calls.jsonl` for auditability.

---

## 2. Tech Stack, Database & Run Commands

### Tech Stack
- **Backend**: Python 3.13 (3.11+ required), SQLite via SQLAlchemy, `pandas`, `sqlparse`, `plotly`, `Faker` (`en_IN`), `python-dotenv`, `google-genai` SDK (swappable provider registry in `llm/client.py`), `FastAPI`, `uvicorn`, `pytest`.
- **Frontend**: Angular 22.3 (standalone components, TypeScript strict mode, SCSS, no routing, Angular Signals), Angular Material (`azure-blue` theme), `plotly.js-dist-min` (lazy-loaded).

### Database Details
- **Path**: `data/nl2sql.db` (seeded from `data/customer_data_dictionary.csv`).
- **Table**: `customer` — 1,000 reproducible synthetic Indian banking customer rows (`UC000001`–`UC001000`, seed `42`).
- **Columns**: `UCIC` (PK, TEXT), `CUSTOMER_NAME`, `CUST_GENDER` (`M`/`F`/`T`/`O`), `DOB_DOI` (ISO `YYYY-MM-DD`), `MINOR_FLAG` (`Y`/`N`/`NA`), `SENIOR_CITIZEN_FLAG` (`S`/`SS`/`N`/`NA`), `MOBILE_NUMBER` (10 digits starting `6`–`9`), `COM_AREA_PINCODE` (6-digit TEXT), `CUSTOMER_CREATION_DATE` (ISO `YYYY-MM-DD`).

### Commands to Run
- **Re-seed DB** (idempotent drop & recreate):
  ```bash
  venv/bin/python -m db.seed
  ```
- **Run Backend Tests** (all 21 tests use mocked LLM calls, no network/quota used):
  ```bash
  venv/bin/python -m pytest -v
  ```
- **Start FastAPI Backend**:
  ```bash
  venv/bin/uvicorn api.main:app --reload --port 8000
  ```
- **Start Angular Frontend** (proxies `/api` to `http://localhost:8000` via `frontend/proxy.conf.json`):
  ```bash
  cd frontend && npx ng serve
  ```
- **Verify Frontend Production Build**:
  ```bash
  cd frontend && npm run build
  ```

---

## 3. Key Folder & File Structure
```text
nl2sql/
├── PROJECT_CONTEXT.md                # Core architecture & Phase 2 rules (re-read every task)
├── config.py                         # Config dataclass & load_config() from .env
├── .env / .env.example               # Runtime env config (do not commit .env)
├── requirements.txt                  # Python dependencies
├── api/
│   └── main.py                       # FastAPI app: /api/health, /api/schema, /api/ask + CORS
├── db/
│   ├── connection.py                 # get_engine(), get_readonly_engine(), get_readonly_connection(mode=ro)
│   ├── schema.py                     # get_schema_text() with multi-table/FK support + 3 samples/col
│   └── seed.py                       # Seeds 1,000 consistent customer rows into data/nl2sql.db
├── llm/
│   ├── client.py                     # Swappable generate() (_PROVIDERS["gemini"]), 3x retry, JSONL logging
│   └── prompts.py                    # SQL generator (5 few-shot examples), explainer, and chart prompts
├── pipeline/
│   ├── sql_generator.py              # generate_sql() -> strips fences/extra stmts, preserves CANNOT_ANSWER
│   ├── validator.py                  # validate_sql() -> single SELECT/WITH..SELECT, no comments/DML/DDL, table allowlist
│   ├── executor.py                   # execute_sql() -> read-only, progress-handler timeout, MAX_ROWS cap
│   ├── explainer.py                  # explain() -> DataFrame-only compact summary (max 20 rows + numeric stats)
│   ├── charts.py                     # suggest_chart() & build_figure() -> validated Plotly bar/line/pie or none
│   └── run.py                        # Result dataclass, answer_question(), generate_and_execute(), CLI
├── frontend/
│   ├── proxy.conf.json               # /api -> http://localhost:8000
│   └── src/app/
│       ├── models/api.models.ts      # AskResponse, ChartPayload, ChartSpec
│       ├── services/api.service.ts   # ask(), getSchema(), health()
│       ├── app.ts / .html / .scss    # Header, collapsible sidebar, signal state, error card
│       └── components/
│           ├── question-form/        # Textarea, Ctrl/Cmd+Enter, progress bar, 3 example chips
│           ├── answer-panel/         # Plain-language explanation card
│           ├── chart-view/           # Lazy-loaded plotly.js-dist-min with window resize
│           ├── results-table/        # MatTable + MatPaginator + MAX_ROWS truncation badge
│           ├── sql-panel/            # Collapsible Generated SQL + Copy button + retry errors
│           ├── history-sidebar/      # In-memory session history (no localStorage)
│           └── schema-panel/         # Schema viewer from /api/schema + refresh
├── data/
│   ├── customer_data_dictionary.csv  # Source data dictionary
│   └── nl2sql.db                     # Seeded SQLite database (gitignored)
├── logs/llm_calls.jsonl              # Append-only LLM call audit log (gitignored)
├── scripts/                          # Manual smoke tests: test_llm.py, test_sql_gen.py, test_explainer.py, test_charts.py
├── eval/verify_db.py                 # DB verification script
└── tests/                            # pytest suites: test_validator_and_execution.py, test_api.py
```

---

## 4. Completed Steps & Next Tasks

### Completed
- **Step 1**: Project scaffold, `venv`, `requirements.txt`, `.env.example`, `.gitignore`, `config.py`.
- **Step 2**: Database layer (`db/connection.py`, `db/seed.py`, `db/schema.py`, `eval/verify_db.py`).
- **Step 3**: `llm/client.py` (`generate()`, retry/backoff, auth error handling, `logs/llm_calls.jsonl`) + `scripts/test_llm.py`.
- **Step 4**: `llm/prompts.py` (SQL prompt + 5 few-shot examples) & `pipeline/sql_generator.py` + `scripts/test_sql_gen.py`.
- **Step 5**: `pipeline/validator.py`, `pipeline/executor.py`, retry loop in `pipeline/run.py`, and `tests/test_validator_and_execution.py` (14 tests passing).
- **Step 6**: `pipeline/explainer.py` & `scripts/test_explainer.py`.
- **Step 7**: `pipeline/charts.py` & `scripts/test_charts.py`.
- **Step 8**: `Result` & `answer_question()` + CLI (`python -m pipeline.run`) in `pipeline/run.py`.
- **Step 9A**: FastAPI backend in `api/main.py` (`/api/health`, `/api/schema`, `/api/ask`) + `tests/test_api.py` (7 tests passing; 21/21 total pytest passing).
- **Step 9B**: Angular 22.3 scaffold in `frontend/`, Material + Plotly dependencies, `proxy.conf.json`, `api.models.ts`, `api.service.ts`.
- **Step 9C**: Full Angular UI components (`question-form`, `answer-panel`, `chart-view`, `results-table`, `sql-panel`, `history-sidebar`, `schema-panel`) and `ng build` passing.

### Next Tasks to Finish Phase 1
1. **Live End-to-End Smoke Test (Backend + Frontend)**: Start `uvicorn` and `ng serve`, open `http://localhost:4200`, and test real questions (including charts, pagination, history re-run, and `CANNOT_ANSWER` error card) once Gemini API quota is available or with another model/provider.
2. **Optional Evaluation Suite (`eval/`)**: Add a repeatable accuracy/eval script in `eval/` (currently `eval/` only has `verify_db.py`).
3. **Documentation (`README.md`)**: Update `README.md` with final backend + frontend run instructions and test commands.

---

## 5. Active Issues, `/api/ask` Schema & Environment Variables

### Active Notes / Known Limitations
- **Gemini Free Tier Quota**: During Step 8 CLI testing, `gemini-3.8-flash` hit the Free Tier daily limit (`429 RESOURCE_EXHAUSTED`, 20 requests/day) and occasional `503 UNAVAILABLE`. The pipeline catches these gracefully into `Result.error`, and all 21 unit/API tests use mocked LLMs.
- **Angular Bundle Budget Warning**: `ng build` succeeds cleanly (0 errors), with one non-blocking warning that the initial bundle is `753.95 kB` vs the `500 kB` warning budget (`1 MB` error budget). `plotly.js-dist-min` is split into a lazy chunk (`4.80 MB`).
- **Placeholder `app.py`**: Root `app.py` (original Streamlit placeholder) is unused since the UI was built in `frontend/` with Angular + FastAPI.

### `POST /api/ask` Response Schema
Request: `{"question": "<non-empty string, max 500 chars>"}` (returns `422` if empty/whitespace or >500 chars).

Response (`HTTP 200`, even on pipeline errors):
```json
{
  "question": "string",
  "sql": "string | null",
  "columns": ["string"],
  "rows": [["JSON-safe primitives; NaN/NaT -> null; dates -> ISO string"]],
  "row_count": 0,
  "explanation": "string | null",
  "chart": {
    "spec": {"chart": "bar|line|pie|none", "x": "col", "y": "col", "title": "text"},
    "figure": {"data": [], "layout": {}}
  },
  "attempts": ["retry error strings"],
  "error": "string | null"
}
```

### Required `.env` Variables
- `GEMINI_API_KEY` (required when `LLM_PROVIDER=gemini`)
- `LLM_PROVIDER=gemini`
- `LLM_MODEL` (required, e.g. a Gemini model name)
- `DB_PATH=data/nl2sql.db`
- `MAX_ROWS=500`
- `QUERY_TIMEOUT_SECONDS=10`

