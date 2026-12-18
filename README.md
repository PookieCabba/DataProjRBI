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

## Schema Assumptions

The local `customer` table (`data/nl2sql.db` and `data/customer_data_dictionary.csv`) includes two assumed columns added for KYC periodic-updation analytics and evaluation:

- `RISK_CATEGORY` (`TEXT`: `L`, `M`, or `H`)
- `LAST_KYC_UPDATE_DATE` (`TEXT` ISO date `YYYY-MM-DD`, on or after `CUSTOMER_CREATION_DATE` and not after today; equal to `CUSTOMER_CREATION_DATE` when never updated)

These two columns are synthetic assumptions and must be confirmed against the real production schema before deployment.


