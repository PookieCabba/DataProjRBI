# Hybrid Evaluation Report

- **Passed:** 6/6
- **LLM calls:** 30 live, 0 cache hits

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
SELECT UCIC, CUSTOMER_NAME, CUSTOMER_CREATION_DATE, LAST_KYC_UPDATE_DATE,
       date(CASE WHEN LAST_KYC_UPDATE_DATE > CUSTOMER_CREATION_DATE THEN LAST_KYC_UPDATE_DATE ELSE CUSTOMER_CREATION_DATE END, '+8 years') AS DUE_DATE
FROM customer
WHERE RISK_CATEGORY = 'M'
  AND date('now') > date(CASE WHEN LAST_KYC_UPDATE_DATE > CUSTOMER_CREATION_DATE THEN LAST_KYC_UPDATE_DATE ELSE CUSTOMER_CREATION_DATE END, '+8 years')
ORDER BY DUE_DATE ASC, UCIC ASC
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
    "CUSTOMER_CREATION_DATE": "1993-09-09",
    "LAST_KYC_UPDATE_DATE": "2002-11-11",
    "DUE_DATE": "2010-11-11"
  },
  {
    "UCIC": "UC000231",
    "CUSTOMER_NAME": "Kothari Inc",
    "CUSTOMER_CREATION_DATE": "2003-08-22",
    "LAST_KYC_UPDATE_DATE": "2003-08-22",
    "DUE_DATE": "2011-08-22"
  },
  {
    "UCIC": "UC000441",
    "CUSTOMER_NAME": "Dutt, Patla and Pradhan",
    "CUSTOMER_CREATION_DATE": "2000-12-26",
    "LAST_KYC_UPDATE_DATE": "2006-09-10",
    "DUE_DATE": "2014-09-10"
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
SELECT COUNT(*) AS overdue_non_individual_kyc FROM customer WHERE CUST_GENDER = 'O' AND ( (RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE <= date('now','-2 years')) OR (RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE <= date('now','-8 years')) OR (RISK_CATEGORY = 'L' AND LAST_KYC_UPDATE_DATE <= date('now','-10 years')) )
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
    "overdue_non_individual_kyc": 31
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
SELECT COUNT(*) AS low_risk_kyc_due_2027
FROM customer
WHERE RISK_CATEGORY = 'L'
  AND date(LAST_KYC_UPDATE_DATE, '+10 years') BETWEEN '2027-01-01' AND '2027-12-31'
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
    "low_risk_kyc_due_2027": 29
  }
]
```

## G04 — PASS

- **Question:** RBI allows low-risk individual customers some extra time after their periodic KYC updation falls due. How many of our low-risk individual customers have not updated their KYC even though that extra time is over?
- **Generated `data_question`:** _(none)_
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS extra_time_over FROM customer WHERE RISK_CATEGORY = 'L' AND CUST_GENDER <> 'O' AND MAX(date(LAST_KYC_UPDATE_DATE, '+11 years'), '2026-06-30') < date('now')
```

**System SQL:**
```sql
SELECT COUNT(*) AS low_risk_overdue_count
FROM customer
WHERE CUST_GENDER <> 'O'
  AND RISK_CATEGORY = 'L'
  AND date('now') > max(date(LAST_KYC_UPDATE_DATE, '+10 years', '+1 year'), '2026-06-30')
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
    "low_risk_overdue_count": 100
  }
]
```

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
SELECT COUNT(*) AS count_turning_18_next_12_months FROM customer WHERE CUST_GENDER <> 'O' AND ((strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))) = 17 AND ((strftime('%Y','now','+12 months') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now','+12 months') < strftime('%m-%d',DOB_DOI))) >= 18 AND ((strftime('%Y',CUSTOMER_CREATION_DATE) - strftime('%Y',DOB_DOI)) - (strftime('%m-%d',CUSTOMER_CREATION_DATE) < strftime('%m-%d',DOB_DOI))) < 18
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
    "count_turning_18_next_12_months": 10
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
