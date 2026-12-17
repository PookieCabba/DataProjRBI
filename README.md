# nl2sql

Ask questions in plain English, generate read-only SQL, execute against a local SQLite database, and explain results with an optional Plotly chart.

## Setup

1. Create and activate a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Configure environment variables:
   ```bash
   cp .env.example .env
   ```
   Fill in `GEMINI_API_KEY` and `LLM_MODEL` in `.env`.

4. Verify configuration loading:
   ```bash
   python -c "from config import load_config; print(load_config())"
   ```

5. Enable the pre-commit hook to keep `INDEX.md` up to date automatically:
   ```bash
   git config core.hooksPath .githooks
   ```

