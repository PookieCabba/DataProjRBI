# Bank Evaluation Report

- **Generated (UTC):** 2026-12-18 06:57:30
- **Run Status:** complete
- **Mode:** single-turn
- **Provider / Model:** `groq` / `openai/gpt-oss-120b`
- **Filters:** split=`dev`, category=`all`, ids=`all`, limit=`None`
- **LLM Calls:** live=`0`, cache_hits=`60`, budget=`unlimited`

## Overall Accuracy

- **Overall:** **58/60 (96.67%)**
- **Answerable:** 53/55 (96.36%)
- **Unanswerable:** 5/5 (100.00%)

## Accuracy by Category

| Category | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `age_from_dob` | 3 | 3 | 100.00% |
| `comparison_between_groups` | 3 | 3 | 100.00% |
| `count` | 3 | 3 | 100.00% |
| `creation_date_ranges` | 3 | 3 | 100.00% |
| `date_year_month_buckets` | 3 | 3 | 100.00% |
| `distinct_and_duplicates` | 3 | 3 | 100.00% |
| `filter_equals` | 3 | 3 | 100.00% |
| `flags_minor_senior` | 3 | 3 | 100.00% |
| `group_by_count` | 3 | 3 | 100.00% |
| `multi_condition_and_or` | 4 | 4 | 100.00% |
| `non_individual_vs_individual` | 3 | 3 | 100.00% |
| `null_checks` | 3 | 3 | 100.00% |
| `percentage_ratio` | 3 | 3 | 100.00% |
| `pincode_prefix` | 3 | 3 | 100.00% |
| `sorting_and_limit` | 3 | 3 | 100.00% |
| `text_search_names` | 3 | 3 | 100.00% |
| `time_since_creation` | 1 | 3 | 33.33% |
| `top_n` | 3 | 3 | 100.00% |
| `unanswerable` | 5 | 5 | 100.00% |

## Accuracy by Difficulty

| Difficulty | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `easy` | 23 | 24 | 95.83% |
| `medium` | 19 | 19 | 100.00% |
| `hard` | 16 | 17 | 94.12% |

## Failure Summary

| Failure Type | Count |
| :--- | ---: |
| `wrong_date_logic` | 2 |

## Failures

| ID | Category | Difficulty | Failure Type | Question | Gold SQL | System SQL | Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Q262` | `time_since_creation` | `easy` | `wrong_date_logic` | How many customers have been with the bank for more than 10 years? | `SELECT COUNT(*) AS over_10_years FROM customer WHERE ((strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE))) > 10` | `SELECT COUNT(*) AS customer_count FROM customer WHERE ((strftime('%Y', CUSTOMER_CREATION_DATE) - strftime('%Y', DOB_DOI))        - (strftime('%m-%d', CUSTOMER_CREATION_DATE) < strftime('%m-%d', DOB_DOI))) > 10` | Unmatched gold column 0 (no system column with matching values) |
| `Q272` | `time_since_creation` | `hard` | `wrong_date_logic` | Bucket all customers by tenure (<2 yrs, 2-5 yrs, 5-10 yrs, 10+ yrs) and count each bucket. | `WITH t AS (SELECT (strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE)) AS yrs FROM customer) SELECT CASE WHEN yrs < 2 THEN '<2 years' WHEN yrs < 5 THEN '2-5 years' WHEN yrs < 10 THEN '5-10 years' ELSE '10+ years' END AS tenure_bucket, COUNT(*) AS customer_count FROM t GROUP BY tenure_bucket ORDER BY customer_count DESC` | `SELECT   CASE     WHEN (strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE)) < 2 THEN '<2 yrs'     WHEN (strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE)) BETWEEN 2 AND 4 THEN '2-5 yrs'     WHEN (strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE)) BETWEEN 5 AND 9 THEN '5-10 yrs'     ELSE '10+ yrs'   END AS tenure_bucket,   COUNT(*) AS customer_count FROM customer GROUP BY tenure_bucket ORDER BY customer_count DESC` | Unmatched gold column 0 (no system column with matching values) |
