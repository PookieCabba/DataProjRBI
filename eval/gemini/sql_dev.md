# Bank Evaluation Report

- **Generated (UTC):** 2026-12-31 11:22:39
- **Run Status:** complete
- **Mode:** single-turn
- **Provider / Model:** `gemini-lite` / `gemini-3.5-flash-lite`
- **Filters:** split=`dev`, category=`all`, ids=`all`, limit=`None`
- **LLM Calls:** live=`62`, cache_hits=`0`, budget=`unlimited`

## Overall Accuracy

- **Overall:** **60/62 (96.77%)**
- **Answerable:** 56/58 (96.55%)
- **Unanswerable:** 4/4 (100.00%)

## Accuracy by Category

| Category | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `age_from_dob` | 3 | 3 | 100.00% |
| `comparison_between_groups` | 3 | 3 | 100.00% |
| `count` | 3 | 3 | 100.00% |
| `creation_date_ranges` | 3 | 3 | 100.00% |
| `date_year_month_buckets` | 1 | 3 | 33.33% |
| `distinct_and_duplicates` | 3 | 3 | 100.00% |
| `filter_equals` | 3 | 3 | 100.00% |
| `flags_minor_senior` | 3 | 3 | 100.00% |
| `group_by_count` | 3 | 3 | 100.00% |
| `multi_condition_and_or` | 4 | 4 | 100.00% |
| `non_individual_vs_individual` | 3 | 3 | 100.00% |
| `null_checks` | 3 | 3 | 100.00% |
| `percentage_ratio` | 3 | 3 | 100.00% |
| `pincode_prefix` | 3 | 3 | 100.00% |
| `risk_and_last_kyc_update` | 3 | 3 | 100.00% |
| `sorting_and_limit` | 3 | 3 | 100.00% |
| `text_search_names` | 3 | 3 | 100.00% |
| `time_since_creation` | 3 | 3 | 100.00% |
| `top_n` | 3 | 3 | 100.00% |
| `unanswerable` | 4 | 4 | 100.00% |

## Accuracy by Difficulty

| Difficulty | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `easy` | 24 | 25 | 96.00% |
| `medium` | 20 | 20 | 100.00% |
| `hard` | 16 | 17 | 94.12% |

## Failure Summary

| Failure Type | Count |
| :--- | ---: |
| `wrong_date_logic` | 2 |

## Failures

| ID | Category | Difficulty | Failure Type | Question | Gold SQL | System SQL | Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Q112` | `date_year_month_buckets` | `easy` | `wrong_date_logic` | How many customers were onboarded in each month of 2025? | `SELECT strftime('%Y-%m', CUSTOMER_CREATION_DATE) AS ym, COUNT(*) AS new_customers FROM customer WHERE strftime('%Y', CUSTOMER_CREATION_DATE) = '2025' GROUP BY ym ORDER BY ym` | `SELECT strftime('%m', CUSTOMER_CREATION_DATE) AS onboarding_month, COUNT(*) AS customer_count FROM customer WHERE strftime('%Y', CUSTOMER_CREATION_DATE) = '2025' GROUP BY onboarding_month ORDER BY onboarding_month` | Unmatched gold column 0 (no system column with matching values) |
| `Q124` | `date_year_month_buckets` | `hard` | `wrong_date_logic` | Which calendar month in 2024–2026 had the highest average monthly signups? | `WITH monthly AS (SELECT strftime('%Y', CUSTOMER_CREATION_DATE) AS yr, strftime('%m', CUSTOMER_CREATION_DATE) AS mo, COUNT(*) AS cnt FROM customer WHERE CUSTOMER_CREATION_DATE >= '2024-01-01' GROUP BY yr, mo) SELECT mo AS month_num, ROUND(AVG(cnt), 2) AS avg_signups FROM monthly GROUP BY mo ORDER BY avg_signups DESC, month_num ASC LIMIT 1` | `SELECT strftime('%Y-%m', CUSTOMER_CREATION_DATE) AS signup_month, COUNT(*) AS monthly_signups FROM customer WHERE CUSTOMER_CREATION_DATE >= '2024-01-01' AND CUSTOMER_CREATION_DATE <= '2026-12-31' GROUP BY signup_month ORDER BY monthly_signups DESC LIMIT 1` | Order-sensitive mismatch: gold column 0 has no matching system column |
