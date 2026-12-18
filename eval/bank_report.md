# Bank Evaluation Report

- **Generated (UTC):** 2026-12-18 06:43:42
- **Run Status:** complete
- **Mode:** single-turn
- **Provider / Model:** `groq` / `openai/gpt-oss-120b`
- **Filters:** split=`dev`, category=`all`, ids=`all`, limit=`None`
- **LLM Calls:** live=`22`, cache_hits=`38`, budget=`30`

## Overall Accuracy

- **Overall:** **54/60 (90.00%)**
- **Answerable:** 49/55 (89.09%)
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
| `null_checks` | 1 | 3 | 33.33% |
| `percentage_ratio` | 3 | 3 | 100.00% |
| `pincode_prefix` | 2 | 3 | 66.67% |
| `sorting_and_limit` | 3 | 3 | 100.00% |
| `text_search_names` | 3 | 3 | 100.00% |
| `time_since_creation` | 0 | 3 | 0.00% |
| `top_n` | 3 | 3 | 100.00% |
| `unanswerable` | 5 | 5 | 100.00% |

## Accuracy by Difficulty

| Difficulty | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `easy` | 23 | 24 | 95.83% |
| `medium` | 18 | 19 | 94.74% |
| `hard` | 13 | 17 | 76.47% |

## Failure Summary

| Failure Type | Count |
| :--- | ---: |
| `wrong_aggregation` | 2 |
| `wrong_date_logic` | 3 |
| `other` | 1 |

## Failures

| ID | Category | Difficulty | Failure Type | Question | Gold SQL | System SQL | Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Q185` | `pincode_prefix` | `hard` | `other` | Which 2-digit pincode prefix had the highest signup growth from 2025 to 2026? | `SELECT SUBSTR(COM_AREA_PINCODE, 1, 2) AS prefix_2, SUM(CASE WHEN strftime('%Y', CUSTOMER_CREATION_DATE) = '2026' THEN 1 ELSE 0 END) - SUM(CASE WHEN strftime('%Y', CUSTOMER_CREATION_DATE) = '2025' THEN 1 ELSE 0 END) AS signup_growth FROM customer WHERE strftime('%Y', CUSTOMER_CREATION_DATE) IN ('2025', '2026') GROUP BY prefix_2 ORDER BY signup_growth DESC, prefix_2 ASC LIMIT 1` | `SELECT SUBSTR(COM_AREA_PINCODE,1,2) AS pincode_prefix,        (SUM(CASE WHEN strftime('%Y', CUSTOMER_CREATION_DATE) = '2026' THEN 1 ELSE 0 END) -         SUM(CASE WHEN strftime('%Y', CUSTOMER_CREATION_DATE) = '2025' THEN 1 ELSE 0 END)) AS growth FROM customer WHERE strftime('%Y', CUSTOMER_CREATION_DATE) IN ('2025','2026') GROUP BY pincode_prefix ORDER BY growth DESC LIMIT 1` | Order-sensitive mismatch: gold column 0 has no matching system column |
| `Q210` | `null_checks` | `medium` | `wrong_aggregation` | How many customers are marked Not Applicable vs missing (NULL) for minor status? | `SELECT SUM(CASE WHEN MINOR_FLAG = 'NA' THEN 1 ELSE 0 END) AS na_count, SUM(CASE WHEN MINOR_FLAG IS NULL THEN 1 ELSE 0 END) AS null_count FROM customer` | `SELECT CASE WHEN MINOR_FLAG = 'NA' THEN 'NA' WHEN MINOR_FLAG IS NULL THEN 'NULL' END AS minor_status, COUNT(*) AS count FROM customer WHERE MINOR_FLAG = 'NA' OR MINOR_FLAG IS NULL GROUP BY minor_status` | Unmatched gold column 1 (no system column with matching values) |
| `Q215` | `null_checks` | `hard` | `wrong_aggregation` | Summarize whether mobile numbers are missing or present, broken down by gender. | `SELECT CUST_GENDER, CASE WHEN MOBILE_NUMBER IS NULL OR TRIM(MOBILE_NUMBER) = '' THEN 'Missing' ELSE 'Present' END AS mobile_status, COUNT(*) AS customer_count FROM customer GROUP BY CUST_GENDER, mobile_status ORDER BY CUST_GENDER` | `SELECT CUST_GENDER,        SUM(CASE WHEN MOBILE_NUMBER IS NULL OR TRIM(MOBILE_NUMBER) = '' THEN 1 ELSE 0 END) AS missing_mobile_count,        SUM(CASE WHEN MOBILE_NUMBER IS NOT NULL AND TRIM(MOBILE_NUMBER) <> '' THEN 1 ELSE 0 END) AS present_mobile_count FROM customer GROUP BY CUST_GENDER ORDER BY CUST_GENDER` | Unmatched gold column 1 (no system column with matching values) |
| `Q262` | `time_since_creation` | `easy` | `wrong_date_logic` | How many customers have been with the bank for more than 10 years? | `SELECT COUNT(*) AS over_10_years FROM customer WHERE ((julianday('now') - julianday(CUSTOMER_CREATION_DATE)) / 365.25) > 10` | `SELECT COUNT(*) AS customer_count FROM customer WHERE ((strftime('%Y', CUSTOMER_CREATION_DATE) - strftime('%Y', DOB_DOI))        - (strftime('%m-%d', CUSTOMER_CREATION_DATE) < strftime('%m-%d', DOB_DOI))) > 10` | Unmatched gold column 0 (no system column with matching values) |
| `Q272` | `time_since_creation` | `hard` | `wrong_date_logic` | Bucket all customers by tenure (<2 yrs, 2-5 yrs, 5-10 yrs, 10+ yrs) and count each bucket. | `WITH t AS (SELECT (julianday('now') - julianday(CUSTOMER_CREATION_DATE)) / 365.25 AS yrs FROM customer) SELECT CASE WHEN yrs < 2 THEN '<2 years' WHEN yrs < 5 THEN '2-5 years' WHEN yrs < 10 THEN '5-10 years' ELSE '10+ years' END AS tenure_bucket, COUNT(*) AS customer_count FROM t GROUP BY tenure_bucket ORDER BY customer_count DESC` | `SELECT   CASE     WHEN (strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE)) < 2 THEN '<2 yrs'     WHEN (strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE)) BETWEEN 2 AND 4 THEN '2-5 yrs'     WHEN (strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE)) BETWEEN 5 AND 9 THEN '5-10 yrs'     ELSE '10+ yrs'   END AS tenure_bucket,   COUNT(*) AS customer_count FROM customer GROUP BY tenure_bucket ORDER BY customer_count DESC` | Unmatched gold column 0 (no system column with matching values) |
| `Q274` | `time_since_creation` | `hard` | `wrong_date_logic` | Compare average tenure across senior citizen tiers (N, S, SS, NA). | `SELECT SENIOR_CITIZEN_FLAG, COUNT(*) AS customer_count, ROUND(AVG((julianday('now') - julianday(CUSTOMER_CREATION_DATE)) / 365.25), 2) AS avg_tenure_years FROM customer GROUP BY SENIOR_CITIZEN_FLAG ORDER BY avg_tenure_years DESC` | `SELECT SENIOR_CITIZEN_FLAG,        AVG((strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) -            (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE))) AS avg_tenure FROM customer WHERE SENIOR_CITIZEN_FLAG IN ('N','S','SS','NA') GROUP BY SENIOR_CITIZEN_FLAG ORDER BY SENIOR_CITIZEN_FLAG` | Unmatched gold column 1 (no system column with matching values) |
