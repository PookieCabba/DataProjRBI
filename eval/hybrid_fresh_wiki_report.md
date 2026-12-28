# Hybrid Evaluation Report

- **Passed:** 5/6
- **LLM calls:** 18 live, 0 cache hits

## F01 — PASS

- **Question:** Under the RBI periodic KYC updation rules, how many high-risk customers are not overdue yet but will fall due for KYC updation within the next 12 months?
- **Generated `data_question`:** How many customers with RISK_CATEGORY = 'H' have a due date for the next periodic KYC updation (LAST_KYC_UPDATE_DATE plus 2 years) that is greater than today but less than or equal to today plus 12 months?
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS due_soon FROM customer WHERE RISK_CATEGORY = 'H' AND date(LAST_KYC_UPDATE_DATE, '+2 years') > date('now') AND date(LAST_KYC_UPDATE_DATE, '+2 years') <= date('now', '+12 months')
```

**System SQL:**
```sql
SELECT COUNT(*) AS high_risk_due_kyc_count
FROM customer
WHERE RISK_CATEGORY = 'H'
  AND date(LAST_KYC_UPDATE_DATE, '+2 years') > date('now')
  AND date(LAST_KYC_UPDATE_DATE, '+2 years') <= date('now', '+12 months')
```

**Gold first 3 rows:**
```json
[
  {
    "due_soon": 10
  }
]
```

**System first 3 rows:**
```json
[
  {
    "high_risk_due_kyc_count": 10
  }
]
```

## F02 — FAIL

- **Question:** According to the RBI periodic KYC updation rules, what percentage of our medium-risk non-individual customers are overdue for KYC updation?
- **Generated `data_question`:** How many medium-risk non-individual customers have LAST_KYC_UPDATE_DATE more than 8 years before today, and what is the total number of medium-risk non-individual customers?
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** data: Unmatched gold column 0 (no system column with matching values)

**Gold SQL:**
```sql
SELECT ROUND(100.0 * SUM(LAST_KYC_UPDATE_DATE <= date('now', '-8 years')) / COUNT(*), 2) AS overdue_pct FROM customer WHERE RISK_CATEGORY = 'M' AND CUST_GENDER = 'O'
```

**System SQL:**
```sql
SELECT SUM(CASE WHEN LAST_KYC_UPDATE_DATE < date('now','-8 years') THEN 1 ELSE 0 END) AS outdated_count,
       COUNT(*) AS total_count
FROM customer
WHERE RISK_CATEGORY = 'M'
  AND CUST_GENDER = 'O'
```

**Gold first 3 rows:**
```json
[
  {
    "overdue_pct": 24.44
  }
]
```

**System first 3 rows:**
```json
[
  {
    "outdated_count": 11,
    "total_count": 45
  }
]
```

## F03 — PASS

- **Question:** RBI gives low-risk individual customers extra time after their periodic KYC updation falls due. How many of our low-risk individual customers are past their due date but still within that extra time today?
- **Generated `data_question`:** How many customers have RISK_CATEGORY = 'L', are individuals (CUST_GENDER <> 'O'), and TODAY is later than the due date (10 years after the later of CUSTOMER_CREATION_DATE and LAST_KYC_UPDATE_DATE) but not later than the later of (due date + 1 year) or 2026-06-30?
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS in_extra_time FROM customer WHERE RISK_CATEGORY = 'L' AND CUST_GENDER <> 'O' AND LAST_KYC_UPDATE_DATE <= date('now', '-10 years') AND LAST_KYC_UPDATE_DATE > date('now', '-11 years')
```

**System SQL:**
```sql
SELECT COUNT(*) AS customer_count
FROM customer
WHERE RISK_CATEGORY = 'L'
  AND CUST_GENDER <> 'O'
  AND date('now') > date(
        CASE WHEN CUSTOMER_CREATION_DATE > LAST_KYC_UPDATE_DATE
             THEN CUSTOMER_CREATION_DATE
             ELSE LAST_KYC_UPDATE_DATE
        END,
        '+10 years')
  AND date('now') <= date(
        CASE
            WHEN date(
                    CASE WHEN CUSTOMER_CREATION_DATE > LAST_KYC_UPDATE_DATE
                         THEN CUSTOMER_CREATION_DATE
                         ELSE LAST_KYC_UPDATE_DATE
                    END,
                    '+10 years',
                    '+1 year') > '2026-06-30'
            THEN date(
                    CASE WHEN CUSTOMER_CREATION_DATE > LAST_KYC_UPDATE_DATE
                         THEN CUSTOMER_CREATION_DATE
                         ELSE LAST_KYC_UPDATE_DATE
                    END,
                    '+10 years',
                    '+1 year')
            ELSE '2026-06-30'
        END)
```

**Gold first 3 rows:**
```json
[
  {
    "in_extra_time": 23
  }
]
```

**System first 3 rows:**
```json
[
  {
    "customer_count": 23
  }
]
```

## F04 — PASS

- **Question:** RBI asks banks to get fresh photographs and current CDD documents when a customer whose account was opened as a minor becomes a major. How many such customers are 18 or older now but have had no KYC update since turning 18?
- **Generated `data_question`:** How many customers are currently at least 18 years old, were minors at account opening (i.e., the difference between CUSTOMER_CREATION_DATE and DOB_DOI is less than 18 years), and have LAST_KYC_UPDATE_DATE earlier than their 18th birthday (DOB_DOI plus 18 years)?
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS not_updated_since_18 FROM customer WHERE CUST_GENDER <> 'O' AND CUSTOMER_CREATION_DATE < date(DOB_DOI, '+18 years') AND date(DOB_DOI, '+18 years') <= date('now') AND LAST_KYC_UPDATE_DATE < date(DOB_DOI, '+18 years')
```

**System SQL:**
```sql
SELECT COUNT(*) AS customer_count
FROM customer
WHERE CUST_GENDER <> 'O'
  AND ((strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))) >= 18
  AND ((strftime('%Y',CUSTOMER_CREATION_DATE) - strftime('%Y',DOB_DOI)) - (strftime('%m-%d',CUSTOMER_CREATION_DATE) < strftime('%m-%d',DOB_DOI))) < 18
  AND LAST_KYC_UPDATE_DATE < date(DOB_DOI, '+18 years')
```

**Gold first 3 rows:**
```json
[
  {
    "not_updated_since_18": 80
  }
]
```

**System first 3 rows:**
```json
[
  {
    "customer_count": 80
  }
]
```

## F05 — PASS

- **Question:** Which high-risk customers have never updated their KYC since their account was created and are now overdue under the RBI periodic KYC updation rules?
- **Generated `data_question`:** List UCIC and CUSTOMER_NAME for customers where RISK_CATEGORY = 'H', LAST_KYC_UPDATE_DATE = CUSTOMER_CREATION_DATE, and LAST_KYC_UPDATE_DATE is more than 2 years before today.
- **Coverage:** `full`
- **Row counts:** gold=16 | system=16
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME FROM customer WHERE RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE = CUSTOMER_CREATION_DATE AND LAST_KYC_UPDATE_DATE <= date('now', '-2 years') ORDER BY UCIC ASC
```

**System SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME
FROM customer
WHERE RISK_CATEGORY = 'H'
  AND LAST_KYC_UPDATE_DATE = CUSTOMER_CREATION_DATE
  AND LAST_KYC_UPDATE_DATE < date('now', '-2 years')
```

**Gold first 3 rows:**
```json
[
  {
    "UCIC": "UC000042",
    "CUSTOMER_NAME": "Kashvi Edwin"
  },
  {
    "UCIC": "UC000154",
    "CUSTOMER_NAME": "Sehgal-Dutt"
  },
  {
    "UCIC": "UC000183",
    "CUSTOMER_NAME": "Yug Iyengar"
  }
]
```

**System first 3 rows:**
```json
[
  {
    "UCIC": "UC000042",
    "CUSTOMER_NAME": "Kashvi Edwin"
  },
  {
    "UCIC": "UC000154",
    "CUSTOMER_NAME": "Sehgal-Dutt"
  },
  {
    "UCIC": "UC000183",
    "CUSTOMER_NAME": "Yug Iyengar"
  }
]
```

## F06 — PASS

- **Question:** Are we reviewing the risk category of our customers as often as the RBI KYC Directions require?
- **Generated `data_question`:** _(none)_
- **Coverage:** `partial`
- **Row counts:** gold=N/A | system=0
- **Failure reason:** None

**Gold SQL:**
_(none)_

**System SQL:**
_(none)_

**Gold first 3 rows:**
_(none)_

**System first 3 rows:**
_(none)_
