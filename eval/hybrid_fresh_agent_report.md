# Hybrid Evaluation Report

- **Passed:** 4/6
- **LLM calls:** 31 live, 0 cache hits

## F01 — PASS

- **Question:** Under the RBI periodic KYC updation rules, how many high-risk customers are not overdue yet but will fall due for KYC updation within the next 12 months?
- **Generated `data_question`:** _(none)_
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS due_soon FROM customer WHERE RISK_CATEGORY = 'H' AND date(LAST_KYC_UPDATE_DATE, '+2 years') > date('now') AND date(LAST_KYC_UPDATE_DATE, '+2 years') <= date('now', '+12 months')
```

**System SQL:**
```sql
SELECT COUNT(*) AS cnt FROM customer WHERE RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE > date('now','-2 years') AND LAST_KYC_UPDATE_DATE <= date('now','-1 year')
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
    "cnt": 10
  }
]
```

## F02 — PASS

- **Question:** According to the RBI periodic KYC updation rules, what percentage of our medium-risk non-individual customers are overdue for KYC updation?
- **Generated `data_question`:** _(none)_
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT ROUND(100.0 * SUM(LAST_KYC_UPDATE_DATE <= date('now', '-8 years')) / COUNT(*), 2) AS overdue_pct FROM customer WHERE RISK_CATEGORY = 'M' AND CUST_GENDER = 'O'
```

**System SQL:**
```sql
SELECT ROUND(100.0 * SUM(CASE WHEN LAST_KYC_UPDATE_DATE <= date('now','-8 years') THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_overdue FROM customer WHERE RISK_CATEGORY='M' AND CUST_GENDER='O'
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
    "pct_overdue": 24.44
  }
]
```

## F03 — FAIL

- **Question:** RBI gives low-risk individual customers extra time after their periodic KYC updation falls due. How many of our low-risk individual customers are past their due date but still within that extra time today?
- **Generated `data_question`:** _(none)_
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** data: Unmatched gold column 0 (no system column with matching values)

**Gold SQL:**
```sql
SELECT COUNT(*) AS in_extra_time FROM customer WHERE RISK_CATEGORY = 'L' AND CUST_GENDER <> 'O' AND LAST_KYC_UPDATE_DATE <= date('now', '-10 years') AND LAST_KYC_UPDATE_DATE > date('now', '-11 years')
```

**System SQL:**
```sql
SELECT COUNT(*) AS cnt FROM customer WHERE CUST_GENDER <> 'O' AND RISK_CATEGORY = 'L' AND date('now') > date(LAST_KYC_UPDATE_DATE, '+1 year') AND date('now') <= date(LAST_KYC_UPDATE_DATE, '+2 years')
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
    "cnt": 102
  }
]
```

## F04 — PASS

- **Question:** RBI asks banks to get fresh photographs and current CDD documents when a customer whose account was opened as a minor becomes a major. How many such customers are 18 or older now but have had no KYC update since turning 18?
- **Generated `data_question`:** _(none)_
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS not_updated_since_18 FROM customer WHERE CUST_GENDER <> 'O' AND CUSTOMER_CREATION_DATE < date(DOB_DOI, '+18 years') AND date(DOB_DOI, '+18 years') <= date('now') AND LAST_KYC_UPDATE_DATE < date(DOB_DOI, '+18 years')
```

**System SQL:**
```sql
SELECT COUNT(*) AS cnt FROM customer WHERE CUST_GENDER <> 'O' AND (strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI)) >= 18 AND (strftime('%Y',CUSTOMER_CREATION_DATE) - strftime('%Y',DOB_DOI)) - (strftime('%m-%d',CUSTOMER_CREATION_DATE) < strftime('%m-%d',DOB_DOI)) < 18 AND LAST_KYC_UPDATE_DATE <= date(DOB_DOI, '+18 years')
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
    "cnt": 80
  }
]
```

## F05 — PASS

- **Question:** Which high-risk customers have never updated their KYC since their account was created and are now overdue under the RBI periodic KYC updation rules?
- **Generated `data_question`:** _(none)_
- **Coverage:** `full`
- **Row counts:** gold=16 | system=16
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME FROM customer WHERE RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE = CUSTOMER_CREATION_DATE AND LAST_KYC_UPDATE_DATE <= date('now', '-2 years') ORDER BY UCIC ASC
```

**System SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME, CUSTOMER_CREATION_DATE, LAST_KYC_UPDATE_DATE FROM customer WHERE RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE = CUSTOMER_CREATION_DATE AND CUSTOMER_CREATION_DATE <= date('now','-2 years')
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
    "CUSTOMER_NAME": "Kashvi Edwin",
    "CUSTOMER_CREATION_DATE": "2014-01-04",
    "LAST_KYC_UPDATE_DATE": "2014-01-04"
  },
  {
    "UCIC": "UC000154",
    "CUSTOMER_NAME": "Sehgal-Dutt",
    "CUSTOMER_CREATION_DATE": "2020-06-16",
    "LAST_KYC_UPDATE_DATE": "2020-06-16"
  },
  {
    "UCIC": "UC000183",
    "CUSTOMER_NAME": "Yug Iyengar",
    "CUSTOMER_CREATION_DATE": "2014-10-21",
    "LAST_KYC_UPDATE_DATE": "2014-10-21"
  }
]
```

## F06 — FAIL

- **Question:** Are we reviewing the risk category of our customers as often as the RBI KYC Directions require?
- **Generated `data_question`:** _(none)_
- **Coverage:** `full`
- **Row counts:** gold=N/A | system=1
- **Failure reason:** data: unexpected non-empty SQL result (1 rows); missing_data: missing_data empty

**Gold SQL:**
_(none)_

**System SQL:**
```sql
SELECT COUNT(*) AS total FROM customer
```

**Gold first 3 rows:**
_(none)_

**System first 3 rows:**
```json
[
  {
    "total": 1000
  }
]
```
