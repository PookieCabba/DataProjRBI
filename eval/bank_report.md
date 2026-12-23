# Bank Evaluation Report

- **Generated (UTC):** 2026-12-23 09:42:45
- **Run Status:** complete
- **Mode:** single-turn
- **Provider / Model:** `groq` / `openai/gpt-oss-120b`
- **Filters:** split=`test`, category=`all`, ids=`all`, limit=`None`
- **LLM Calls:** live=`0`, cache_hits=`63`, budget=`5`

## Overall Accuracy

- **Overall:** **59/62 (95.16%)**
- **Answerable:** 55/58 (94.83%)
- **Unanswerable:** 4/4 (100.00%)

## Accuracy by Category

| Category | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `age_from_dob` | 3 | 3 | 100.00% |
| `comparison_between_groups` | 2 | 3 | 66.67% |
| `count` | 3 | 3 | 100.00% |
| `creation_date_ranges` | 3 | 3 | 100.00% |
| `date_year_month_buckets` | 3 | 3 | 100.00% |
| `distinct_and_duplicates` | 3 | 3 | 100.00% |
| `filter_equals` | 3 | 3 | 100.00% |
| `flags_minor_senior` | 2 | 3 | 66.67% |
| `group_by_count` | 3 | 3 | 100.00% |
| `multi_condition_and_or` | 3 | 3 | 100.00% |
| `non_individual_vs_individual` | 3 | 3 | 100.00% |
| `null_checks` | 3 | 3 | 100.00% |
| `percentage_ratio` | 3 | 3 | 100.00% |
| `pincode_prefix` | 3 | 3 | 100.00% |
| `risk_and_last_kyc_update` | 2 | 3 | 66.67% |
| `sorting_and_limit` | 3 | 3 | 100.00% |
| `text_search_names` | 3 | 3 | 100.00% |
| `time_since_creation` | 3 | 3 | 100.00% |
| `top_n` | 4 | 4 | 100.00% |
| `unanswerable` | 4 | 4 | 100.00% |

## Accuracy by Difficulty

| Difficulty | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `easy` | 24 | 25 | 96.00% |
| `medium` | 23 | 23 | 100.00% |
| `hard` | 12 | 14 | 85.71% |

## Failure Summary

| Failure Type | Count |
| :--- | ---: |
| `wrong_aggregation` | 1 |
| `wrong_date_logic` | 1 |
| `cannot_answer_wrongly` | 1 |

## Failures

| ID | Category | Difficulty | Failure Type | Question | Gold SQL | System SQL | Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Q144` | `flags_minor_senior` | `easy` | `wrong_date_logic` | List the first 10 super-senior citizens by UCIC. | `SELECT UCIC, CUSTOMER_NAME, DOB_DOI, SENIOR_CITIZEN_FLAG FROM customer WHERE SENIOR_CITIZEN_FLAG = 'SS' ORDER BY UCIC LIMIT 10` | `SELECT UCIC FROM customer WHERE SENIOR_CITIZEN_FLAG = 'SS' ORDER BY UCIC LIMIT 10` | Column count mismatch: gold=2, system=1 |
| `Q245` | `comparison_between_groups` | `hard` | `cannot_answer_wrongly` | Compare the share of minors in Delhi ('11%') vs Mumbai ('40%') vs Bengaluru ('56%'). | `SELECT SUBSTR(COM_AREA_PINCODE, 1, 2) AS city_prefix, COUNT(*) AS total, SUM(CASE WHEN MINOR_FLAG = 'Y' THEN 1 ELSE 0 END) AS minors, ROUND(100.0 * SUM(CASE WHEN MINOR_FLAG = 'Y' THEN 1 ELSE 0 END) / COUNT(*), 2) AS minor_pct FROM customer WHERE SUBSTR(COM_AREA_PINCODE, 1, 2) IN ('11', '40', '56') GROUP BY city_prefix ORDER BY minor_pct DESC` | `CANNOT_ANSWER` | This question cannot be answered from the available database schema. |
| `Q310` | `risk_and_last_kyc_update` | `hard` | `wrong_aggregation` | How many customers are overdue for periodic KYC updation under the 2-year high-risk, 8-year medium-risk, and 10-year low-risk thresholds? | `SELECT COUNT(*) AS overdue_kyc_count FROM customer WHERE (RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE < date('now', '-2 years')) OR (RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE < date('now', '-8 years')) OR (RISK_CATEGORY = 'L' AND LAST_KYC_UPDATE_DATE < date('now', '-10 years'))` | `SELECT RISK_CATEGORY, COUNT(*) AS overdue_count FROM customer WHERE (RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE <= date('now', '-2 years'))    OR (RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE <= date('now', '-8 years'))    OR (RISK_CATEGORY = 'L' AND LAST_KYC_UPDATE_DATE <= date('now', '-10 years')) GROUP BY RISK_CATEGORY ORDER BY overdue_count DESC` | Row count mismatch: gold=1, system=3 |
