# Bank Evaluation Report

- **Generated (UTC):** 2026-12-18 06:12:14
- **Run Status:** complete
- **Mode:** single-turn
- **Provider / Model:** `groq` / `openai/gpt-oss-120b`
- **Filters:** split=`dev`, category=`all`, ids=`all`, limit=`40`
- **LLM Calls:** live=`41`, cache_hits=`0`, budget=`50`

## Overall Accuracy

- **Overall:** **29/40 (72.50%)**
- **Answerable:** 29/40 (72.50%)

## Accuracy by Category

| Category | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `age_from_dob` | 1 | 3 | 33.33% |
| `count` | 3 | 3 | 100.00% |
| `creation_date_ranges` | 3 | 3 | 100.00% |
| `date_year_month_buckets` | 2 | 3 | 66.67% |
| `distinct_and_duplicates` | 3 | 3 | 100.00% |
| `filter_equals` | 2 | 3 | 66.67% |
| `flags_minor_senior` | 1 | 3 | 33.33% |
| `group_by_count` | 3 | 3 | 100.00% |
| `multi_condition_and_or` | 3 | 4 | 75.00% |
| `non_individual_vs_individual` | 3 | 3 | 100.00% |
| `percentage_ratio` | 0 | 3 | 0.00% |
| `pincode_prefix` | 2 | 3 | 66.67% |
| `top_n` | 3 | 3 | 100.00% |

## Accuracy by Difficulty

| Difficulty | Passed | Total | Accuracy |
| :--- | ---: | ---: | ---: |
| `easy` | 15 | 16 | 93.75% |
| `medium` | 9 | 13 | 69.23% |
| `hard` | 5 | 11 | 45.45% |

## Failure Summary

| Failure Type | Count |
| :--- | ---: |
| `wrong_filter` | 2 |
| `wrong_aggregation` | 2 |
| `wrong_date_logic` | 4 |
| `wrong_column` | 2 |
| `other` | 1 |

## Failures

| ID | Category | Difficulty | Failure Type | Question | Gold SQL | System SQL | Reason |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `Q021` | `filter_equals` | `easy` | `wrong_column` | Give me the names and birth dates of all minor customers. | `SELECT UCIC, CUSTOMER_NAME, DOB_DOI FROM customer WHERE MINOR_FLAG = 'Y'` | `SELECT CUSTOMER_NAME, DOB_DOI FROM customer WHERE MINOR_FLAG = 'Y'` | Column count mismatch: gold=3, system=2 |
| `Q047` | `multi_condition_and_or` | `hard` | `other` | List male or female seniors (S or SS) whose mobile starts with 8 and who joined before 2018. | `SELECT UCIC, CUSTOMER_NAME, CUST_GENDER, SENIOR_CITIZEN_FLAG, MOBILE_NUMBER, CUSTOMER_CREATION_DATE FROM customer WHERE CUST_GENDER IN ('M', 'F') AND SENIOR_CITIZEN_FLAG IN ('S', 'SS') AND MOBILE_NUMBER LIKE '8%' AND CUSTOMER_CREATION_DATE < '2018-01-01'` | `SELECT UCIC, CUSTOMER_NAME, MOBILE_NUMBER, CUSTOMER_CREATION_DATE FROM customer WHERE CUST_GENDER IN ('M','F')   AND SENIOR_CITIZEN_FLAG IN ('S','SS')   AND MOBILE_NUMBER LIKE '8%'   AND CUSTOMER_CREATION_DATE < '2018-01-01'` | Column count mismatch: gold=6, system=4 |
| `Q088` | `percentage_ratio` | `medium` | `wrong_filter` | What is the female-to-male customer ratio? | `SELECT ROUND(1.0 * SUM(CASE WHEN CUST_GENDER = 'F' THEN 1 ELSE 0 END) / SUM(CASE WHEN CUST_GENDER = 'M' THEN 1 ELSE 0 END), 3) AS female_to_male_ratio FROM customer` | `SELECT    ROUND(CAST(SUM(CASE WHEN CUST_GENDER = 'F' THEN 1 ELSE 0 END) AS REAL) /          NULLIF(SUM(CASE WHEN CUST_GENDER = 'M' THEN 1 ELSE 0 END), 0), 4) AS female_to_male_ratio FROM customer` | Unmatched gold column 0 (no system column with matching values) |
| `Q092` | `percentage_ratio` | `hard` | `wrong_aggregation` | For each 2-digit pincode zone, calculate the percentage of non-individual accounts. | `SELECT SUBSTR(COM_AREA_PINCODE, 1, 2) AS pincode_zone, COUNT(*) AS total, ROUND(100.0 * SUM(CASE WHEN CUST_GENDER = 'O' THEN 1 ELSE 0 END) / COUNT(*), 2) AS non_indiv_pct FROM customer GROUP BY pincode_zone ORDER BY non_indiv_pct DESC` | `SELECT SUBSTR(COM_AREA_PINCODE, 1, 2) AS pincode_zone,        ROUND(100.0 * SUM(CASE WHEN CUST_GENDER = 'O' THEN 1 ELSE 0 END) / COUNT(*), 2) AS non_individual_percentage FROM customer GROUP BY pincode_zone ORDER BY non_individual_percentage DESC` | Column count mismatch: gold=3, system=2 |
| `Q093` | `percentage_ratio` | `hard` | `wrong_aggregation` | What percentage of customers acquired in 2025 vs 2026 were female? | `SELECT strftime('%Y', CUSTOMER_CREATION_DATE) AS creation_year, COUNT(*) AS total, ROUND(100.0 * SUM(CASE WHEN CUST_GENDER = 'F' THEN 1 ELSE 0 END) / COUNT(*), 2) AS female_pct FROM customer WHERE strftime('%Y', CUSTOMER_CREATION_DATE) IN ('2025', '2026') GROUP BY creation_year ORDER BY creation_year` | `SELECT    strftime('%Y', CUSTOMER_CREATION_DATE) AS creation_year,   ROUND(100.0 * SUM(CASE WHEN CUST_GENDER = 'F' THEN 1 ELSE 0 END) / COUNT(*), 2) AS female_percentage FROM customer WHERE strftime('%Y', CUSTOMER_CREATION_DATE) IN ('2025', '2026') GROUP BY creation_year ORDER BY creation_year` | Column count mismatch: gold=3, system=2 |
| `Q100` | `age_from_dob` | `medium` | `wrong_date_logic` | What is the average age of individual customers by gender? | `SELECT CUST_GENDER, ROUND(AVG((strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))), 1) AS avg_age FROM customer WHERE CUST_GENDER != 'O' GROUP BY CUST_GENDER ORDER BY avg_age DESC` | `SELECT CUST_GENDER, AVG((strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))) AS avg_age FROM customer WHERE CUST_GENDER <> 'O' GROUP BY CUST_GENDER` | Unmatched gold column 1 (no system column with matching values) |
| `Q107` | `age_from_dob` | `hard` | `wrong_date_logic` | Which 5 pincodes have the highest average age among individual customers? | `SELECT COM_AREA_PINCODE, ROUND(AVG((strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))), 1) AS avg_age FROM customer WHERE CUST_GENDER != 'O' GROUP BY COM_AREA_PINCODE ORDER BY avg_age DESC, COM_AREA_PINCODE ASC LIMIT 5` | `SELECT COM_AREA_PINCODE,        ROUND(AVG((strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))), 2) AS avg_age FROM customer WHERE CUST_GENDER <> 'O' GROUP BY COM_AREA_PINCODE ORDER BY avg_age DESC LIMIT 5` | Order-sensitive mismatch: gold column 1 has no matching system column |
| `Q124` | `date_year_month_buckets` | `hard` | `wrong_date_logic` | Which calendar month in 2024–2026 had the highest average monthly signups? | `WITH monthly AS (SELECT strftime('%Y', CUSTOMER_CREATION_DATE) AS yr, strftime('%m', CUSTOMER_CREATION_DATE) AS mo, COUNT(*) AS cnt FROM customer WHERE CUSTOMER_CREATION_DATE >= '2024-01-01' GROUP BY yr, mo) SELECT mo AS month_num, ROUND(AVG(cnt), 2) AS avg_signups FROM monthly GROUP BY mo ORDER BY avg_signups DESC, month_num ASC LIMIT 1` | `SELECT month, AVG(cnt) AS avg_signups FROM (     SELECT strftime('%m', CUSTOMER_CREATION_DATE) AS month,            COUNT(*) AS cnt     FROM customer     WHERE CUSTOMER_CREATION_DATE BETWEEN '2024-01-01' AND '2026-12-31'     GROUP BY strftime('%Y', CUSTOMER_CREATION_DATE), month ) GROUP BY month ORDER BY avg_signups DESC LIMIT 1` | Order-sensitive mismatch: gold column 1 has no matching system column |
| `Q146` | `flags_minor_senior` | `medium` | `wrong_column` | Check if any customer is erroneously flagged as both a minor and a senior citizen. | `SELECT COUNT(*) AS conflicting_flags FROM customer WHERE MINOR_FLAG = 'Y' AND SENIOR_CITIZEN_FLAG IN ('S', 'SS')` | `SELECT UCIC, CUSTOMER_NAME, MINOR_FLAG, SENIOR_CITIZEN_FLAG FROM customer WHERE MINOR_FLAG = 'Y'   AND SENIOR_CITIZEN_FLAG IN ('S', 'SS')` | Row count mismatch: gold=1, system=0 |
| `Q148` | `flags_minor_senior` | `medium` | `wrong_filter` | How many female vs male minors do we have? | `SELECT CUST_GENDER, COUNT(*) AS minor_count FROM customer WHERE MINOR_FLAG = 'Y' GROUP BY CUST_GENDER ORDER BY minor_count DESC` | `SELECT CUST_GENDER, COUNT(*) AS minor_count FROM customer WHERE MINOR_FLAG = 'Y' AND CUST_GENDER IN ('M', 'F') GROUP BY CUST_GENDER` | Row count mismatch: gold=3, system=2 |
| `Q185` | `pincode_prefix` | `hard` | `wrong_date_logic` | Which 2-digit pincode prefix had the highest growth in signups in 2025–2026 combined? | `SELECT SUBSTR(COM_AREA_PINCODE, 1, 2) AS prefix_2, COUNT(*) AS recent_signups FROM customer WHERE CUSTOMER_CREATION_DATE >= '2025-01-01' GROUP BY prefix_2 ORDER BY recent_signups DESC, prefix_2 ASC LIMIT 1` | `SELECT SUBSTR(COM_AREA_PINCODE, 1, 2) AS prefix,        (SUM(CASE WHEN strftime('%Y', CUSTOMER_CREATION_DATE) = '2026' THEN 1 ELSE 0 END) -         SUM(CASE WHEN strftime('%Y', CUSTOMER_CREATION_DATE) = '2025' THEN 1 ELSE 0 END)        ) AS growth FROM customer WHERE strftime('%Y', CUSTOMER_CREATION_DATE) IN ('2025','2026') GROUP BY prefix ORDER BY growth DESC LIMIT 1` | Order-sensitive mismatch: gold column 0 has no matching system column |
