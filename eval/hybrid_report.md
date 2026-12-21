# Hybrid Evaluation Report

- **Passed:** 2/3
- **LLM calls:** 6 live, 0 cache hits

## H01 — FAIL

- **Question:** Under the RBI KYC Directions, which customers were minors when their account was created and are 18 or older now, requiring fresh photographs and KYC updation?
- **Generated `data_question`:** List UCIC and CUSTOMER_NAME of customers where MINOR_FLAG = 'Y' and the customer is at least 18 years old today (i.e., today minus DOB_DOI is 18 years or more).
- **Coverage:** `partial`
- **Row counts:** gold=131 | system=0
- **Failure reason:** data: Row count mismatch: gold=131, system=0

**Gold SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME, DOB_DOI, CUSTOMER_CREATION_DATE FROM customer WHERE CUST_GENDER <> 'O' AND ((strftime('%Y',CUSTOMER_CREATION_DATE) - strftime('%Y',DOB_DOI)) - (strftime('%m-%d',CUSTOMER_CREATION_DATE) < strftime('%m-%d',DOB_DOI))) < 18 AND ((strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))) >= 18 ORDER BY UCIC ASC
```

**System SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME
FROM customer
WHERE MINOR_FLAG = 'Y'
  AND CUST_GENDER <> 'O'
  AND ((strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))) >= 18
```

**Gold first 3 rows:**
```json
[
  {
    "UCIC": "UC000007",
    "CUSTOMER_NAME": "Saumya Mall",
    "DOB_DOI": "1979-12-04",
    "CUSTOMER_CREATION_DATE": "1990-05-14"
  },
  {
    "UCIC": "UC000013",
    "CUSTOMER_NAME": "Tripti Yadav",
    "DOB_DOI": "2000-11-04",
    "CUSTOMER_CREATION_DATE": "2014-05-26"
  },
  {
    "UCIC": "UC000022",
    "CUSTOMER_NAME": "Nihal Shere",
    "DOB_DOI": "2007-04-19",
    "CUSTOMER_CREATION_DATE": "2014-08-27"
  }
]
```

**System first 3 rows:**
_(none)_

## H04 — PASS

- **Question:** Under the RBI periodic KYC updation rules, how many low-risk senior citizen customers are overdue for KYC updation?
- **Generated `data_question`:** How many customers with RISK_CATEGORY = L and SENIOR_CITIZEN_FLAG in (S, SS) have LAST_KYC_UPDATE_DATE more than 10 years before today?
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS overdue_low_risk_seniors FROM customer WHERE RISK_CATEGORY = 'L' AND SENIOR_CITIZEN_FLAG IN ('S', 'SS') AND ((strftime('%Y','now') - strftime('%Y',LAST_KYC_UPDATE_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',LAST_KYC_UPDATE_DATE))) >= 10
```

**System SQL:**
```sql
SELECT COUNT(*) AS customer_count
FROM customer
WHERE RISK_CATEGORY = 'L'
  AND SENIOR_CITIZEN_FLAG IN ('S', 'SS')
  AND LAST_KYC_UPDATE_DATE < date('now', '-10 years')
```

**Gold first 3 rows:**
```json
[
  {
    "overdue_low_risk_seniors": 37
  }
]
```

**System first 3 rows:**
```json
[
  {
    "customer_count": 37
  }
]
```

## H06 — PASS

- **Question:** How many customers have a credit score below 600?
- **Generated `data_question`:** _(none)_
- **Coverage:** `none`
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
