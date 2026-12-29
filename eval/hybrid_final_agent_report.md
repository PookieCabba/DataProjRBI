# Hybrid Evaluation Report

- **Passed:** 4/6
- **LLM calls:** 21 live, 0 cache hits

## G01 — PASS

- **Question:** Under the RBI periodic KYC updation rules, which 3 medium-risk customers have been overdue for the longest time?
- **Generated `data_question`:** _(none)_
- **Coverage:** `full`
- **Row counts:** gold=3 | system=3
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME FROM customer WHERE RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE <= date('now', '-8 years') ORDER BY LAST_KYC_UPDATE_DATE ASC, UCIC ASC LIMIT 3
```

**System SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME, LAST_KYC_UPDATE_DATE FROM customer WHERE RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE <= date('now', '-8 years') ORDER BY LAST_KYC_UPDATE_DATE ASC LIMIT 3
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
    "LAST_KYC_UPDATE_DATE": "2002-11-11"
  },
  {
    "UCIC": "UC000231",
    "CUSTOMER_NAME": "Kothari Inc",
    "LAST_KYC_UPDATE_DATE": "2003-08-22"
  },
  {
    "UCIC": "UC000441",
    "CUSTOMER_NAME": "Dutt, Patla and Pradhan",
    "LAST_KYC_UPDATE_DATE": "2006-09-10"
  }
]
```

## G02 — PASS

- **Question:** How many of our non-individual customers are overdue for periodic KYC updation in total, if each one is checked against the RBI time limit for its own risk category?
- **Generated `data_question`:** _(none)_
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS overdue_entities FROM customer WHERE CUST_GENDER = 'O' AND ((RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE <= date('now', '-2 years')) OR (RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE <= date('now', '-8 years')) OR (RISK_CATEGORY = 'L' AND LAST_KYC_UPDATE_DATE <= date('now', '-10 years')))
```

**System SQL:**
```sql
SELECT COUNT(*) AS overdue_count FROM customer WHERE CUST_GENDER = 'O' AND (
  (RISK_CATEGORY = 'H' AND date(LAST_KYC_UPDATE_DATE) <= date('now', '-2 years')) OR
  (RISK_CATEGORY = 'M' AND date(LAST_KYC_UPDATE_DATE) <= date('now', '-8 years')) OR
  (RISK_CATEGORY = 'L' AND date(LAST_KYC_UPDATE_DATE) <= date('now', '-10 years'))
)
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
    "overdue_count": 31
  }
]
```

## G03 — PASS

- **Question:** Going by the RBI periodic KYC updation rules, how many of our low-risk customers have a KYC due date that falls in the calendar year 2027?
- **Generated `data_question`:** _(none)_
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS due_in_2027 FROM customer WHERE RISK_CATEGORY = 'L' AND date(LAST_KYC_UPDATE_DATE, '+10 years') BETWEEN '2027-01-01' AND '2027-12-31'
```

**System SQL:**
```sql
SELECT COUNT(*) AS cnt FROM customer WHERE RISK_CATEGORY = 'L' AND date(LAST_KYC_UPDATE_DATE, '+10 years') BETWEEN '2027-01-01' AND '2027-12-31'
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
    "cnt": 29
  }
]
```

## G04 — FAIL

- **Question:** RBI allows low-risk individual customers some extra time after their periodic KYC updation falls due. How many of our low-risk individual customers have not updated their KYC even though that extra time is over?
- **Generated `data_question`:** _(none)_
- **Coverage:** `partial`
- **Row counts:** gold=1 | system=0
- **Failure reason:** data: missing/failed SQL (error=None)

**Gold SQL:**
```sql
SELECT COUNT(*) AS extra_time_over FROM customer WHERE RISK_CATEGORY = 'L' AND CUST_GENDER <> 'O' AND MAX(date(LAST_KYC_UPDATE_DATE, '+11 years'), '2026-06-30') < date('now')
```

**System SQL:**
_(none)_

**Gold first 3 rows:**
```json
[
  {
    "extra_time_over": 100
  }
]
```

**System first 3 rows:**
_(none)_

## G05 — PASS

- **Question:** RBI requires fresh photographs when a customer whose account was opened as a minor becomes a major. How many such customers will turn 18 within the next 12 months?
- **Generated `data_question`:** _(none)_
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS turning_18 FROM customer WHERE CUST_GENDER <> 'O' AND CUSTOMER_CREATION_DATE < date(DOB_DOI, '+18 years') AND date(DOB_DOI, '+18 years') > date('now') AND date(DOB_DOI, '+18 years') <= date('now', '+12 months')
```

**System SQL:**
```sql
SELECT COUNT(*) AS cnt FROM customer WHERE CUST_GENDER <> 'O' AND ((strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))) < 18 AND ((strftime('%Y',CUSTOMER_CREATION_DATE) - strftime('%Y',DOB_DOI)) - (strftime('%m-%d',CUSTOMER_CREATION_DATE) < strftime('%m-%d',DOB_DOI))) < 18 AND date(DOB_DOI, '+18 years') <= date('now','+12 months') AND date(DOB_DOI, '+18 years') > date('now')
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
    "cnt": 10
  }
]
```

## G06 — FAIL

- **Question:** Have we given our customers as many advance reminders as RBI requires before their periodic KYC updation falls due?
- **Generated `data_question`:** _(none)_
- **Coverage:** `error`
- **Row counts:** gold=N/A | system=0
- **Failure reason:** citation: expected Para 42(7) not in cited=[]; assumptions: assumptions empty; missing_data: missing_data empty

**Gold SQL:**
_(none)_

**System SQL:**
_(none)_

**Gold first 3 rows:**
_(none)_

**System first 3 rows:**
_(none)_
