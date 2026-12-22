# Bank Evaluation Report

- **Generated (UTC):** 2026-12-22 11:44:33
- **Run Status:** partial (stopped: `daily_limit`)
- **Mode:** single-turn
- **Provider / Model:** `groq` / `openai/gpt-oss-120b`
- **Filters:** split=`dev`, category=`all`, ids=`all`, limit=`None`
- **LLM Calls:** live=`46`, cache_hits=`0`, budget=`70`

## Overall Accuracy

- **Overall:** **43/44 (97.73%)**
- **Answerable:** 43/44 (97.73%)

## Accuracy by Category

| Category | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `age_from_dob` | 3 | 3 | 100.00% |
| `count` | 3 | 3 | 100.00% |
| `creation_date_ranges` | 3 | 3 | 100.00% |
| `date_year_month_buckets` | 3 | 3 | 100.00% |
| `distinct_and_duplicates` | 3 | 3 | 100.00% |
| `filter_equals` | 3 | 3 | 100.00% |
| `flags_minor_senior` | 3 | 3 | 100.00% |
| `group_by_count` | 3 | 3 | 100.00% |
| `multi_condition_and_or` | 4 | 4 | 100.00% |
| `non_individual_vs_individual` | 3 | 3 | 100.00% |
| `null_checks` | 2 | 3 | 66.67% |
| `percentage_ratio` | 3 | 3 | 100.00% |
| `pincode_prefix` | 3 | 3 | 100.00% |
| `text_search_names` | 1 | 1 | 100.00% |
| `top_n` | 3 | 3 | 100.00% |

## Accuracy by Difficulty

| Difficulty | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `easy` | 18 | 18 | 100.00% |
| `medium` | 13 | 14 | 92.86% |
| `hard` | 12 | 12 | 100.00% |

## Failure Summary

| Failure Type | Count |
| :--- | ---: |
| `wrong_aggregation` | 1 |

## Failures

| ID | Category | Difficulty | Failure Type | Question | Gold SQL | System SQL | Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Q210` | `null_checks` | `medium` | `wrong_aggregation` | How many customers are marked Not Applicable vs missing (NULL) for minor status? | `SELECT SUM(CASE WHEN MINOR_FLAG = 'NA' THEN 1 ELSE 0 END) AS na_count, SUM(CASE WHEN MINOR_FLAG IS NULL THEN 1 ELSE 0 END) AS null_count FROM customer` | `SELECT MINOR_FLAG, COUNT(*) AS customer_count FROM customer GROUP BY MINOR_FLAG ORDER BY customer_count DESC` | Row count mismatch: gold=1, system=3 |
