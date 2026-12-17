# nl2sql — Project Context

## Overview
"nl2sql": a user asks a question in plain English, an LLM turns it into SQL, the SQL runs on a local database, and the results are explained in simple language with an optional chart. This is Phase 1 of an internship project at a bank, so it connects directly to a DUMMY database. In Phase 2 (later, NOT now) the LLM will only see the schema, and result data will be masked before any analysis. So the design must stay modular.

## Rules
- Work ONLY on the step I give you. Do not build ahead or add features I didn't ask for.
- Keep it simple: plain Python, no LangChain or heavy frameworks.
- Small modules, type hints, short docstrings, no hidden global state.
- After each step: list the files you created or changed, tell me the exact command to run and test it, and stop.
- Never hardcode API keys or model names. Read them from `.env` via `config.py`.

## Stack
Python 3.11+, SQLite (via SQLAlchemy), pandas, sqlparse, Plotly, Streamlit, Faker, python-dotenv, Google Gemini API through the `google-genai` SDK (provider must be swappable).

## Architecture (data flows one way)
`question -> schema text -> LLM#1 writes SQL -> validator (SELECT only) -> executor (read-only) -> DataFrame -> LLM#2 explains -> optional chart spec -> UI`

## Phase 2 compatibility rules (follow from the start)
- The SQL generator may only receive the schema and the question, never data rows.
- The explainer must only receive a DataFrame passed as an argument. It must never touch the database.
- Every prompt sent to an LLM is appended to `logs/llm_calls.jsonl`, so I can verify later what was sent.

## Target folder structure
```text
nl2sql/
  app.py, config.py, requirements.txt, .env.example, README.md
  db/ (connection.py, schema.py, seed.py)
  llm/ (client.py, prompts.py)
  pipeline/ (sql_generator.py, validator.py, executor.py, explainer.py, charts.py, run.py)
  data/ (data dictionary file, nl2sql.db)
  logs/
  eval/
```


## Phase 2A: Circular RAG

### Scope & Folder Boundaries
- Phase 1 code (`pipeline/`, `db/`, `api/`, `frontend/`) is **FROZEN**.
- All new RAG code goes in a new folder `rag/` with: `extract.py`, `chunker.py`, `tables.py`, `index.py`, `retriever.py`, `answerer.py`.
- Circular data goes in `data/circular/`, and evaluation files go in `eval/`.

### Source Document
- `data/circular/kyc_directions_2025.pdf` (RBI Commercial Banks – Know Your Customer Directions, 2025; 103 pages).
- Read `docs/fact_sheet.md` for document structure: paragraphs 1–83 across Chapters I–XI, Annex-I and Annex-II, FPI tables on pp. 50–52, amendment footnotes to **KEEP**, and noise to strip (standalone page-number first lines and watermark lines `BANK` / `BANKO` / `BANK O`).

### RAG Rules
- Answers must come **only** from retrieved text; always cite paragraph path and page number.
- If the document does not support an answer, say so plainly and do not guess.
- Embeddings run locally (`sentence-transformers`), and the vector store is ChromaDB persisted on disk.
- Every LLM call goes through the existing `llm/client.py` (so it is logged to `logs/llm_calls.jsonl`).
- No customer data ever enters `rag/`.

### New `.env` Settings (to add to `config.py` and `.env.example`)
- `EMBED_MODEL` (default: `BAAI/bge-small-en-v1.5`)
- `CHROMA_DIR` (default: `data/circular/chroma`)
- `RAG_TOP_K` (default: `5`)

### Working Rules
- Only do the step requested; do not build ahead.
- Never run scripts that call a real LLM; always tell the user the exact commands to run and test.


## Phase 2 standing rules and architecture

### Standing Rules (for EVERY future task)
- Do only the step requested.
- Be brief (no code explanations; finish with the changed files and the exact commands to run).
- Never run scripts that call a real LLM or load the embedding model unless explicitly asked.
- Never open or print `*.jsonl` files, the PDF, or `data/circular/chroma`.
- Tests use the mock LLM provider.
- Every LLM call goes through `llm/client.py`.
- Do not change Phase 1 modules or `rag/` except where the step says so.
- Add `pytest` tests for new logic.
- Every new file starts with a one-line description.

### Architecture
- `chat/router.py` -> `chat/orchestrator.py` dispatches to `rag.answerer` (rules), the data pipeline (data), or hybrid (both, step 2D).
- `masking/` sits between database results and every LLM call (step 2C).
- `api/main.py` exposes `/api/chat`.
- `frontend/` has a chat screen.

### Retrieval Settings (decided from evaluation)
- Dense only (`RAG_HYBRID=false`)
- `RAG_MAX_PER_PARA=4`
- `RAG_TOP_K=8`
- `RAG_MIN_SCORE` compared with the dense cosine score
