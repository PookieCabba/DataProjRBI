# Hybrid Evaluation Report

- **Passed:** 4/6
- **LLM calls:** 32 live, 5 cache hits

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
SELECT UCIC, CUSTOMER_NAME, LAST_KYC_UPDATE_DATE, date(LAST_KYC_UPDATE_DATE, '+8 years') AS due_date, julianday('now') - julianday(date(LAST_KYC_UPDATE_DATE, '+8 years')) AS overdue_days FROM customer WHERE RISK_CATEGORY = 'M' AND date(LAST_KYC_UPDATE_DATE, '+8 years') < date('now') ORDER BY overdue_days DESC, UCIC LIMIT 3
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
    "LAST_KYC_UPDATE_DATE": "2002-11-11",
    "due_date": "2010-11-11",
    "overdue_days": 5892.489433761686
  },
  {
    "UCIC": "UC000231",
    "CUSTOMER_NAME": "Kothari Inc",
    "LAST_KYC_UPDATE_DATE": "2003-08-22",
    "due_date": "2011-08-22",
    "overdue_days": 5608.489433761686
  },
  {
    "UCIC": "UC000441",
    "CUSTOMER_NAME": "Dutt, Patla and Pradhan",
    "LAST_KYC_UPDATE_DATE": "2006-09-10",
    "due_date": "2014-09-10",
    "overdue_days": 4493.489433761686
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
SELECT COUNT(*) AS overdue_count FROM customer WHERE CUST_GENDER = 'O' AND ( (RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE <= date('now', '-2 years')) OR (RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE <= date('now', '-8 years')) OR (RISK_CATEGORY = 'L' AND LAST_KYC_UPDATE_DATE <= date('now', '-10 years')) )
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

## G03 — FAIL

- **Question:** Going by the RBI periodic KYC updation rules, how many of our low-risk customers have a KYC due date that falls in the calendar year 2027?
- **Generated `data_question`:** _(none)_
- **Coverage:** `error`
- **Row counts:** gold=1 | system=0
- **Failure reason:** data: missing/failed SQL (error='The AI service encountered an unexpected error. Please contact the administrator.'); citation: expected Para 42(1) not in cited=[]; assumptions: assumptions empty

**Gold SQL:**
```sql
SELECT COUNT(*) AS due_in_2027 FROM customer WHERE RISK_CATEGORY = 'L' AND date(LAST_KYC_UPDATE_DATE, '+10 years') BETWEEN '2027-01-01' AND '2027-12-31'
```

**System SQL:**
_(none)_

**Gold first 3 rows:**
```json
[
  {
    "due_in_2027": 29
  }
]
```

**System first 3 rows:**
_(none)_

## G04 — FAIL

- **Question:** RBI allows low-risk individual customers some extra time after their periodic KYC updation falls due. How many of our low-risk individual customers have not updated their KYC even though that extra time is over?
- **Generated `data_question`:** _(none)_
- **Coverage:** `error`
- **Row counts:** gold=1 | system=0
- **Failure reason:** data: missing/failed SQL (error='The AI service encountered an unexpected error. Please contact the administrator.'); citation: expected Para 42(2) not in cited=[]; assumptions: assumptions empty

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
SELECT COUNT(*) AS customers_turning_18_within_12_months FROM customer WHERE CUST_GENDER <> 'O' AND MINOR_FLAG = 'Y' AND (strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI)) BETWEEN 17 AND 17 AND date(DOB_DOI, '+18 years') <= date('now', '+12 months') AND date(DOB_DOI, '+18 years') > date('now')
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
    "customers_turning_18_within_12_months": 10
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
