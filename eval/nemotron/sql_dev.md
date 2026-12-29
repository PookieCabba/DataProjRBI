# Bank Evaluation Report

- **Generated (UTC):** 2026-12-29 12:05:52
- **Run Status:** complete
- **Mode:** single-turn
- **Provider / Model:** `nvidia` / `nvidia/nemotron-3.5-super-vl-120b-a12b`
- **Filters:** split=`dev`, category=`all`, ids=`all`, limit=`None`
- **LLM Calls:** live=`63`, cache_hits=`0`, budget=`unlimited`

## Overall Accuracy

- **Overall:** **57/62 (91.94%)**
- **Answerable:** 54/58 (93.10%)
- **Unanswerable:** 3/4 (75.00%)

## Accuracy by Category

| Category | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `age_from_dob` | 3 | 3 | 100.00% |
| `comparison_between_groups` | 3 | 3 | 100.00% |
| `count` | 3 | 3 | 100.00% |
| `creation_date_ranges` | 3 | 3 | 100.00% |
| `date_year_month_buckets` | 2 | 3 | 66.67% |
| `distinct_and_duplicates` | 1 | 3 | 33.33% |
| `filter_equals` | 3 | 3 | 100.00% |
| `flags_minor_senior` | 3 | 3 | 100.00% |
| `group_by_count` | 3 | 3 | 100.00% |
| `multi_condition_and_or` | 4 | 4 | 100.00% |
| `non_individual_vs_individual` | 3 | 3 | 100.00% |
| `null_checks` | 3 | 3 | 100.00% |
| `percentage_ratio` | 2 | 3 | 66.67% |
| `pincode_prefix` | 3 | 3 | 100.00% |
| `risk_and_last_kyc_update` | 3 | 3 | 100.00% |
| `sorting_and_limit` | 3 | 3 | 100.00% |
| `text_search_names` | 3 | 3 | 100.00% |
| `time_since_creation` | 3 | 3 | 100.00% |
| `top_n` | 3 | 3 | 100.00% |
| `unanswerable` | 3 | 4 | 75.00% |

## Accuracy by Difficulty

| Difficulty | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `easy` | 24 | 25 | 96.00% |
| `medium` | 19 | 20 | 95.00% |
| `hard` | 14 | 17 | 82.35% |

## Failure Summary

| Failure Type | Count |
| :--- | ---: |
| `wrong_filter` | 2 |
| `wrong_aggregation` | 1 |
| `wrong_date_logic` | 1 |
| `answered_unanswerable` | 1 |

## Failures

| ID | Category | Difficulty | Failure Type | Question | Gold SQL | System SQL | Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Q088` | `percentage_ratio` | `medium` | `wrong_filter` | What is the female-to-male customer ratio? | `SELECT ROUND(1.0 * SUM(CASE WHEN CUST_GENDER = 'F' THEN 1 ELSE 0 END) / SUM(CASE WHEN CUST_GENDER = 'M' THEN 1 ELSE 0 END), 3) AS female_to_male_ratio FROM customer` | `SELECT ROUND(100.0 * SUM(CASE WHEN CUST_GENDER = 'F' THEN 1 ELSE 0 END) / NULLIF(SUM(CASE WHEN CUST_GENDER = 'M' THEN 1 ELSE 0 END), 0), 2) AS female_to_male_ratio_percent FROM customer WHERE CUST_GENDER IN ('M', 'F')` | Unmatched gold column 0 (no system column with matching values) |
| `Q124` | `date_year_month_buckets` | `hard` | `wrong_date_logic` | Which calendar month in 2024–2026 had the highest average monthly signups? | `WITH monthly AS (SELECT strftime('%Y', CUSTOMER_CREATION_DATE) AS yr, strftime('%m', CUSTOMER_CREATION_DATE) AS mo, COUNT(*) AS cnt FROM customer WHERE CUSTOMER_CREATION_DATE >= '2024-01-01' GROUP BY yr, mo) SELECT mo AS month_num, ROUND(AVG(cnt), 2) AS avg_signups FROM monthly GROUP BY mo ORDER BY avg_signups DESC, month_num ASC LIMIT 1` | `SELECT strftime('%Y-%m', CUSTOMER_CREATION_DATE) AS calendar_month, COUNT(*) AS signups FROM customer WHERE CUSTOMER_CREATION_DATE >= '2024-01-01' AND CUSTOMER_CREATION_DATE < '2027-01-01' GROUP BY calendar_month ORDER BY signups DESC LIMIT 1` | Order-sensitive mismatch: gold column 0 has no matching system column |
| `Q198` | `distinct_and_duplicates` | `hard` | `wrong_aggregation` | How many distinct combinations of gender, minor status, and senior citizen tier exist in our customer base? | `SELECT COUNT(*) AS distinct_flag_combos FROM (SELECT DISTINCT CUST_GENDER, MINOR_FLAG, SENIOR_CITIZEN_FLAG FROM customer)` | `SELECT CUST_GENDER, MINOR_FLAG, SENIOR_CITIZEN_FLAG, COUNT(*) AS combination_count FROM customer GROUP BY CUST_GENDER, MINOR_FLAG, SENIOR_CITIZEN_FLAG ORDER BY combination_count DESC` | Row count mismatch: gold=1, system=12 |
| `Q200` | `distinct_and_duplicates` | `hard` | `wrong_filter` | How many customer profiles share a birth or incorporation date with at least one other customer? | `SELECT COUNT(*) AS rows_with_shared_dob FROM customer WHERE DOB_DOI IN (SELECT DOB_DOI FROM customer GROUP BY DOB_DOI HAVING COUNT(*) > 1)` | `SELECT COUNT(*) AS shared_dob_doi_count FROM (     SELECT DOB_DOI     FROM customer     GROUP BY DOB_DOI     HAVING COUNT(*) > 1 ) AS dup_dates` | Unmatched gold column 0 (no system column with matching values) |
| `Q283` | `unanswerable` | `easy` | `answered_unanswerable` | How many customers live in Maharashtra vs Karnataka? | `null` | `SELECT CASE WHEN COM_AREA_PINCODE LIKE '4%' THEN 'Maharashtra' WHEN COM_AREA_PINCODE LIKE '5%' THEN 'Karnataka' ELSE 'Other' END AS state, COUNT(*) AS customer_count FROM customer GROUP BY state ORDER BY customer_count DESC` | Expected CANNOT_ANSWER or coverage=none, got coverage='full', sql="SELECT CASE WHEN COM_AREA_PINCODE LIKE '4%' THEN 'Maharashtra' WHEN COM_AREA_PINCODE LIKE '5%' THEN 'Karnataka' ELSE 'Other' END AS state, COUNT(*) AS customer_count FROM customer GROUP BY state ORDER BY customer_count DESC" |
