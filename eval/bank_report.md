# Bank Evaluation Report

- **Generated (UTC):** 2026-12-21 06:53:13
- **Run Status:** complete
- **Mode:** single-turn
- **Provider / Model:** `groq` / `openai/gpt-oss-120b`
- **Filters:** split=`dev`, category=`all`, ids=`all`, limit=`None`
- **LLM Calls:** live=`62`, cache_hits=`0`, budget=`70`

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
| `date_year_month_buckets` | 3 | 3 | 100.00% |
| `distinct_and_duplicates` | 3 | 3 | 100.00% |
| `filter_equals` | 3 | 3 | 100.00% |
| `flags_minor_senior` | 3 | 3 | 100.00% |
| `group_by_count` | 3 | 3 | 100.00% |
| `multi_condition_and_or` | 3 | 4 | 75.00% |
| `non_individual_vs_individual` | 3 | 3 | 100.00% |
| `null_checks` | 3 | 3 | 100.00% |
| `percentage_ratio` | 3 | 3 | 100.00% |
| `pincode_prefix` | 3 | 3 | 100.00% |
| `risk_and_last_kyc_update` | 3 | 3 | 100.00% |
| `sorting_and_limit` | 3 | 3 | 100.00% |
| `text_search_names` | 3 | 3 | 100.00% |
| `time_since_creation` | 2 | 3 | 66.67% |
| `top_n` | 3 | 3 | 100.00% |
| `unanswerable` | 4 | 4 | 100.00% |

## Accuracy by Difficulty

| Difficulty | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `easy` | 25 | 25 | 100.00% |
| `medium` | 20 | 20 | 100.00% |
| `hard` | 15 | 17 | 88.24% |

## Failure Summary

| Failure Type | Count |
| :--- | ---: |
| `wrong_filter` | 1 |
| `wrong_date_logic` | 1 |

## Failures

| ID | Category | Difficulty | Failure Type | Question | Gold SQL | System SQL | Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Q045` | `multi_condition_and_or` | `hard` | `wrong_filter` | Find customers who are either minors in pincodes starting with 38 or non-individuals created after 2022. | `SELECT UCIC, CUSTOMER_NAME, CUST_GENDER, MINOR_FLAG, COM_AREA_PINCODE, CUSTOMER_CREATION_DATE FROM customer WHERE (MINOR_FLAG = 'Y' AND COM_AREA_PINCODE LIKE '38%') OR (CUST_GENDER = 'O' AND CUSTOMER_CREATION_DATE > '2022-12-31')` | `SELECT UCIC, CUSTOMER_NAME, COM_AREA_PINCODE, CUSTOMER_CREATION_DATE FROM customer WHERE (MINOR_FLAG = 'Y' AND SUBSTR(COM_AREA_PINCODE, 1, 3) = '38')    OR (CUST_GENDER = 'O' AND CUSTOMER_CREATION_DATE > '2022-12-31')` | Row count mismatch: gold=50, system=38 |
| `Q272` | `time_since_creation` | `hard` | `wrong_date_logic` | Bucket all customers by tenure (<2 yrs, 2-5 yrs, 5-10 yrs, 10+ yrs) and count each bucket. | `WITH t AS (SELECT (strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE)) AS yrs FROM customer) SELECT CASE WHEN yrs < 2 THEN '<2 years' WHEN yrs < 5 THEN '2-5 years' WHEN yrs < 10 THEN '5-10 years' ELSE '10+ years' END AS tenure_bucket, COUNT(*) AS customer_count FROM t GROUP BY tenure_bucket ORDER BY customer_count DESC` | `SELECT   CASE     WHEN ((strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE))) < 2 THEN '<2 yrs'     WHEN ((strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE))) BETWEEN 2 AND 5 THEN '2-5 yrs'     WHEN ((strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE))) BETWEEN 5 AND 10 THEN '5-10 yrs'     ELSE '10+ yrs'   END AS tenure_bucket,   COUNT(*) AS customer_count FROM customer GROUP BY tenure_bucket ORDER BY customer_count DESC` | Unmatched gold column 0 (no system column with matching values) |
