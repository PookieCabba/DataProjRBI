# Hybrid Evaluation Report

- **Passed:** 5/6
- **LLM calls:** 16 live, 0 cache hits

## G01 — PASS

- **Question:** Under the RBI periodic KYC updation rules, which 3 medium-risk customers have been overdue for the longest time?
- **Generated `data_question`:** Which customers with RISK_CATEGORY M have LAST_KYC_UPDATE_DATE more than 8 years before today, ordered by LAST_KYC_UPDATE_DATE ascending, limited to 3?
- **Coverage:** `full`
- **Row counts:** gold=3 | system=3
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME FROM customer WHERE RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE <= date('now', '-8 years') ORDER BY LAST_KYC_UPDATE_DATE ASC, UCIC ASC LIMIT 3
```

**System SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME, DOB_DOI, CUSTOMER_CREATION_DATE, RISK_CATEGORY, LAST_KYC_UPDATE_DATE
FROM customer
WHERE RISK_CATEGORY = 'M'
  AND LAST_KYC_UPDATE_DATE <= date('now', '-8 years')
ORDER BY LAST_KYC_UPDATE_DATE ASC
LIMIT 3
```

**Gold first 3 rows:**
```json
[
  {
    "UCIC": "UC000424",
    "CUSTOMER_NAME": "Rudra Ghose"
  },
  {
    "UCIC": "UC000231",
    "CUSTOMER_NAME": "Kothari Inc"
  },
  {
    "UCIC": "UC000441",
    "CUSTOMER_NAME": "Dutt, Patla and Pradhan"
  }
]
```

**System first 3 rows:**
```json
[
  {
    "UCIC": "UC000424",
    "CUSTOMER_NAME": "Rudra Ghose",
    "DOB_DOI": "1986-04-16",
    "CUSTOMER_CREATION_DATE": "1993-09-09",
    "RISK_CATEGORY": "M",
    "LAST_KYC_UPDATE_DATE": "2002-11-11"
  },
  {
    "UCIC": "UC000231",
    "CUSTOMER_NAME": "Kothari Inc",
    "DOB_DOI": "1976-01-14",
    "CUSTOMER_CREATION_DATE": "2003-08-22",
    "RISK_CATEGORY": "M",
    "LAST_KYC_UPDATE_DATE": "2003-08-22"
  },
  {
    "UCIC": "UC000441",
    "CUSTOMER_NAME": "Dutt, Patla and Pradhan",
    "DOB_DOI": "1992-08-19",
    "CUSTOMER_CREATION_DATE": "2000-12-26",
    "RISK_CATEGORY": "M",
    "LAST_KYC_UPDATE_DATE": "2006-09-10"
  }
]
```

## G02 — PASS

- **Question:** How many of our non-individual customers are overdue for periodic KYC updation in total, if each one is checked against the RBI time limit for its own risk category?
- **Generated `data_question`:** How many non-individual customers (CUST_GENDER = 'O') have a LAST_KYC_UPDATE_DATE more than 2 years before today for RISK_CATEGORY H, more than 8 years before today for RISK_CATEGORY M, or more than 10 years before today for RISK_CATEGORY L?
- **Coverage:** `partial`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS overdue_entities FROM customer WHERE CUST_GENDER = 'O' AND ((RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE <= date('now', '-2 years')) OR (RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE <= date('now', '-8 years')) OR (RISK_CATEGORY = 'L' AND LAST_KYC_UPDATE_DATE <= date('now', '-10 years')))
```

**System SQL:**
```sql
SELECT COUNT(*) FROM customer WHERE CUST_GENDER = 'O' AND ((RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE < date('now', '-2 years')) OR (RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE < date('now', '-8 years')) OR (RISK_CATEGORY = 'L' AND LAST_KYC_UPDATE_DATE < date('now', '-10 years')))
```

**Gold first 3 rows:**
```json
[
  {
    "overdue_entities": 31
  }
]
```

**System first 3 rows:**
```json
[
  {
    "COUNT(*)": 31
  }
]
```

## G03 — PASS

- **Question:** Going by the RBI periodic KYC updation rules, how many of our low-risk customers have a KYC due date that falls in the calendar year 2027?
- **Generated `data_question`:** How many customers with RISK_CATEGORY L have a LAST_KYC_UPDATE_DATE plus 10 years falling within the calendar year 2027?
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS due_in_2027 FROM customer WHERE RISK_CATEGORY = 'L' AND date(LAST_KYC_UPDATE_DATE, '+10 years') BETWEEN '2027-01-01' AND '2027-12-31'
```

**System SQL:**
```sql
SELECT COUNT(*) FROM customer WHERE RISK_CATEGORY = 'L' AND strftime('%Y', date(LAST_KYC_UPDATE_DATE, '+10 years')) = '2027'
```

**Gold first 3 rows:**
```json
[
  {
    "due_in_2027": 29
  }
]
```

**System first 3 rows:**
```json
[
  {
    "COUNT(*)": 29
  }
]
```

## G04 — FAIL

- **Question:** RBI allows low-risk individual customers some extra time after their periodic KYC updation falls due. How many of our low-risk individual customers have not updated their KYC even though that extra time is over?
- **Generated `data_question`:** How many customers with RISK_CATEGORY 'L' and CUST_GENDER IN ('M', 'F', 'T') have LAST_KYC_UPDATE_DATE more than 10 years before today, and also more than 1 year after that 10-year due date, and also before '2026-06-30'?
- **Coverage:** `partial`
- **Row counts:** gold=1 | system=1
- **Failure reason:** data: Unmatched gold column 0 (no system column with matching values)

**Gold SQL:**
```sql
SELECT COUNT(*) AS extra_time_over FROM customer WHERE RISK_CATEGORY = 'L' AND CUST_GENDER <> 'O' AND MAX(date(LAST_KYC_UPDATE_DATE, '+11 years'), '2026-06-30') < date('now')
```

**System SQL:**
```sql
SELECT COUNT(*) 
FROM customer 
WHERE RISK_CATEGORY = 'L' 
  AND CUST_GENDER IN ('M', 'F', 'T') 
  AND LAST_KYC_UPDATE_DATE < date('now', '-10 years') 
  AND LAST_KYC_UPDATE_DATE < date(date('now', '-10 years'), '+1 year') 
  AND LAST_KYC_UPDATE_DATE < '2026-06-30'
```

**Gold first 3 rows:**
```json
[
  {
    "extra_time_over": 100
  }
]
```

**System first 3 rows:**
```json
[
  {
    "COUNT(*)": 123
  }
]
```

## G05 — PASS

- **Question:** RBI requires fresh photographs when a customer whose account was opened as a minor becomes a major. How many such customers will turn 18 within the next 12 months?
- **Generated `data_question`:** How many customers who were minors at the time of account creation (computed from DOB_DOI and CUSTOMER_CREATION_DATE) will turn 18 between today and 12 months from today?
- **Coverage:** `partial`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS turning_18 FROM customer WHERE CUST_GENDER <> 'O' AND CUSTOMER_CREATION_DATE < date(DOB_DOI, '+18 years') AND date(DOB_DOI, '+18 years') > date('now') AND date(DOB_DOI, '+18 years') <= date('now', '+12 months')
```

**System SQL:**
```sql
SELECT COUNT(*) FROM customer WHERE CUST_GENDER <> 'O' AND (strftime('%Y', CUSTOMER_CREATION_DATE) - strftime('%Y', DOB_DOI)) - (strftime('%m-%d', CUSTOMER_CREATION_DATE) < strftime('%m-%d', DOB_DOI)) < 18 AND (strftime('%Y', 'now') - strftime('%Y', DOB_DOI)) - (strftime('%m-%d', 'now') < strftime('%m-%d', DOB_DOI)) = 17 AND date(DOB_DOI, '+18 years') >= date('now') AND date(DOB_DOI, '+18 years') <= date('now', '+12 months')
```

**Gold first 3 rows:**
```json
[
  {
    "turning_18": 10
  }
]
```

**System first 3 rows:**
```json
[
  {
    "COUNT(*)": 10
  }
]
```

## G06 — PASS

- **Question:** Have we given our customers as many advance reminders as RBI requires before their periodic KYC updation falls due?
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
