# Hybrid Evaluation Report

- **Passed:** 5/6
- **LLM calls:** 20 live, 0 cache hits

## G01 — PASS

- **Question:** Under the RBI periodic KYC updation rules, which 3 medium-risk customers have been overdue for the longest time?
- **Generated `data_question`:** List the UCIC and CUSTOMER_NAME of the three medium‑risk customers whose LAST_KYC_UPDATE_DATE is more than 8 years before today, ordered by the length of overdue time (longest first).
- **Coverage:** `full`
- **Row counts:** gold=3 | system=3
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME FROM customer WHERE RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE <= date('now', '-8 years') ORDER BY LAST_KYC_UPDATE_DATE ASC, UCIC ASC LIMIT 3
```

**System SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME
FROM customer
WHERE RISK_CATEGORY = 'M'
  AND LAST_KYC_UPDATE_DATE < date('now', '-8 years')
ORDER BY (julianday('now') - julianday(LAST_KYC_UPDATE_DATE)) DESC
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

## G02 — PASS

- **Question:** How many of our non-individual customers are overdue for periodic KYC updation in total, if each one is checked against the RBI time limit for its own risk category?
- **Generated `data_question`:** How many customers where CUST_GENDER = 'O' and ( (RISK_CATEGORY = 'H' and LAST_KYC_UPDATE_DATE is more than 2 years before today) or (RISK_CATEGORY = 'M' and LAST_KYC_UPDATE_DATE is more than 8 years before today) or (RISK_CATEGORY = 'L' and LAST_KYC_UPDATE_DATE is more than 10 years before today) )?
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS overdue_entities FROM customer WHERE CUST_GENDER = 'O' AND ((RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE <= date('now', '-2 years')) OR (RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE <= date('now', '-8 years')) OR (RISK_CATEGORY = 'L' AND LAST_KYC_UPDATE_DATE <= date('now', '-10 years')))
```

**System SQL:**
```sql
SELECT COUNT(*) AS customer_count
FROM customer
WHERE CUST_GENDER = 'O'
  AND (
        (RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE < date('now','-2 years'))
     OR (RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE < date('now','-8 years'))
     OR (RISK_CATEGORY = 'L' AND LAST_KYC_UPDATE_DATE < date('now','-10 years'))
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
    "customer_count": 31
  }
]
```

## G03 — PASS

- **Question:** Going by the RBI periodic KYC updation rules, how many of our low-risk customers have a KYC due date that falls in the calendar year 2027?
- **Generated `data_question`:** How many customers with RISK_CATEGORY = 'L' have LAST_KYC_UPDATE_DATE plus 10 years falling in the calendar year 2027?
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS due_in_2027 FROM customer WHERE RISK_CATEGORY = 'L' AND date(LAST_KYC_UPDATE_DATE, '+10 years') BETWEEN '2027-01-01' AND '2027-12-31'
```

**System SQL:**
```sql
SELECT COUNT(*) AS low_risk_customer_count
FROM customer
WHERE RISK_CATEGORY = 'L'
  AND strftime('%Y', date(LAST_KYC_UPDATE_DATE, '+10 years')) = '2027'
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
    "low_risk_customer_count": 29
  }
]
```

## G04 — FAIL

- **Question:** RBI allows low-risk individual customers some extra time after their periodic KYC updation falls due. How many of our low-risk individual customers have not updated their KYC even though that extra time is over?
- **Generated `data_question`:** How many customers with RISK_CATEGORY = 'L', CUST_GENDER in ('M','F','T'), MINOR_FLAG = 'N' have LAST_KYC_UPDATE_DATE more than 10 years before today, and also more than 11 years before today, and today is after 2026-06-30?
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** data: Unmatched gold column 0 (no system column with matching values)

**Gold SQL:**
```sql
SELECT COUNT(*) AS extra_time_over FROM customer WHERE RISK_CATEGORY = 'L' AND CUST_GENDER <> 'O' AND MAX(date(LAST_KYC_UPDATE_DATE, '+11 years'), '2026-06-30') < date('now')
```

**System SQL:**
```sql
SELECT 
  SUM(CASE WHEN LAST_KYC_UPDATE_DATE <= date('now','-10 years') THEN 1 ELSE 0 END) AS over_10_years,
  SUM(CASE WHEN LAST_KYC_UPDATE_DATE <= date('now','-11 years') THEN 1 ELSE 0 END) AS over_11_years
FROM customer
WHERE RISK_CATEGORY = 'L'
  AND CUST_GENDER IN ('M','F','T')
  AND MINOR_FLAG = 'N'
  AND date('now') > '2026-06-30'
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
    "over_10_years": 118,
    "over_11_years": 96
  }
]
```

## G05 — PASS

- **Question:** RBI requires fresh photographs when a customer whose account was opened as a minor becomes a major. How many such customers will turn 18 within the next 12 months?
- **Generated `data_question`:** How many customers have DOB_DOI between (today minus 18 years) and (today minus 17 years) and whose DOB_DOI is after CUSTOMER_CREATION_DATE (i.e., they were minors at account opening)?
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS turning_18 FROM customer WHERE CUST_GENDER <> 'O' AND CUSTOMER_CREATION_DATE < date(DOB_DOI, '+18 years') AND date(DOB_DOI, '+18 years') > date('now') AND date(DOB_DOI, '+18 years') <= date('now', '+12 months')
```

**System SQL:**
```sql
SELECT COUNT(*) 
FROM customer 
WHERE CUST_GENDER <> 'O' 
  AND DOB_DOI >= date('now','-18 years') 
  AND DOB_DOI < date('now','-17 years') 
  AND ((strftime('%Y',CUSTOMER_CREATION_DATE) - strftime('%Y',DOB_DOI)) - (strftime('%m-%d',CUSTOMER_CREATION_DATE) < strftime('%m-%d',DOB_DOI))) < 18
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
