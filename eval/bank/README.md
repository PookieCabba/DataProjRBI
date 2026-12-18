# NL2SQL Evaluation Question Bank

This directory contains the hand-authored evaluation benchmark for the local `customer` SQLite database (`data/nl2sql.db`).

## Files

- `questions.jsonl` — 300 single-turn bank-analyst questions across 19 categories (275 answerable, 25 unanswerable), with a deterministic stratified 60/20/20 `train` / `dev` / `test` split (seed `42`).
- `conversations.jsonl` — 60 three-turn analyst conversations (180 turns total) covering `new_query`, `refine_sql`, `transform_result`, and `explain_result`, with a deterministic 60/20/20 split.
- `verify.py` — Validates all `gold_sql` queries and `transform_result` operations against `data/nl2sql.db`, checks for duplicates and unintended empty results, and prints category/split summaries (`--sample N` prints random rows).

## Gold SQL Conventions & Notes

1. **Age in Completed Years (SQLite):**
   Every age calculation from `DOB_DOI` uses the exact SQLite completed-years expression:
   ```sql
   (strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))
   ```
   For age at onboarding (relative to `CUSTOMER_CREATION_DATE`), `'now'` is replaced with `CUSTOMER_CREATION_DATE`:
   ```sql
   (strftime('%Y',CUSTOMER_CREATION_DATE) - strftime('%Y',DOB_DOI)) - (strftime('%m-%d',CUSTOMER_CREATION_DATE) < strftime('%m-%d',DOB_DOI))
   ```
   Every tenure calculation (time in completed years since `CUSTOMER_CREATION_DATE`) uses the same completed-years expression:
   ```sql
   (strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE))
   ```
2. **Deterministic Ordering for `LIMIT` Queries:**
   Every query containing `LIMIT` includes a deterministic tie-breaker in `ORDER BY` (e.g. `UCIC ASC` for row-level queries or the grouped key `ASC` for aggregated queries) so execution-accuracy comparisons are reproducible.
3. **Single-Answer Questions:**
   Questions asking for a single winner (e.g. "which calendar month", "which single pincode", "which 2-digit pincode prefix") use `LIMIT 1`.
4. **Analyst Phrasing:**
   Questions are written in natural bank-analyst language rather than raw schema column names.
5. **Unanswerable Questions:**
   Unanswerable questions (`answerable: false`, `gold_sql: null`) ask for attributes absent from `customer` (such as risk rating, last KYC update date, account balance, PAN, Aadhaar, email, branch, state, etc.), with `notes` naming the closest available column.

