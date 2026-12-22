# Hybrid Evaluation Report

- **Passed:** 6/6
- **LLM calls:** 17 live, 0 cache hits

## H01 — PASS

- **Question:** Under the RBI KYC Directions, which customers were minors when their account was created and are 18 or older now, requiring fresh photographs and KYC updation?
- **Generated `data_question`:** List UCIC and CUSTOMER_NAME of individual customers (CUST_GENDER != 'O') whose age at account opening was less than 18 years (i.e., DATE_DIFF('year', DOB_DOI, CUSTOMER_CREATION_DATE) < 18) and who are now at least 18 years old (i.e., DATE_DIFF('year', DOB_DOI, TODAY) >= 18).
- **Coverage:** `partial`
- **Row counts:** gold=131 | system=131
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME, DOB_DOI, CUSTOMER_CREATION_DATE FROM customer WHERE CUST_GENDER <> 'O' AND ((strftime('%Y',CUSTOMER_CREATION_DATE) - strftime('%Y',DOB_DOI)) - (strftime('%m-%d',CUSTOMER_CREATION_DATE) < strftime('%m-%d',DOB_DOI))) < 18 AND ((strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))) >= 18 ORDER BY UCIC ASC
```

**System SQL:**
```sql
SELECT UCIC, CUSTOMER_NAME
FROM customer
WHERE CUST_GENDER <> 'O'
  AND ((strftime('%Y', CUSTOMER_CREATION_DATE) - strftime('%Y', DOB_DOI)) - (strftime('%m-%d', CUSTOMER_CREATION_DATE) < strftime('%m-%d', DOB_DOI))) < 18
  AND ((strftime('%Y', 'now') - strftime('%Y', DOB_DOI)) - (strftime('%m-%d', 'now') < strftime('%m-%d', DOB_DOI))) >= 18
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
```json
[
  {
    "UCIC": "UC000007",
    "CUSTOMER_NAME": "Saumya Mall"
  },
  {
    "UCIC": "UC000013",
    "CUSTOMER_NAME": "Tripti Yadav"
  },
  {
    "UCIC": "UC000022",
    "CUSTOMER_NAME": "Nihal Shere"
  }
]
```

## H02 — PASS

- **Question:** According to the RBI periodic KYC updation timelines by risk category (high, medium, and low risk), how many customers are overdue for KYC updation in each risk category?
- **Generated `data_question`:** How many customers have LAST_KYC_UPDATE_DATE more than 2 years before today for RISK_CATEGORY H, more than 8 years before today for RISK_CATEGORY M, and more than 10 years before today for RISK_CATEGORY L, grouped by RISK_CATEGORY?
- **Coverage:** `full`
- **Row counts:** gold=3 | system=3
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT RISK_CATEGORY, COUNT(*) AS overdue_customers FROM customer WHERE (RISK_CATEGORY = 'H' AND ((strftime('%Y','now') - strftime('%Y',LAST_KYC_UPDATE_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',LAST_KYC_UPDATE_DATE))) >= 2) OR (RISK_CATEGORY = 'M' AND ((strftime('%Y','now') - strftime('%Y',LAST_KYC_UPDATE_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',LAST_KYC_UPDATE_DATE))) >= 8) OR (RISK_CATEGORY = 'L' AND ((strftime('%Y','now') - strftime('%Y',LAST_KYC_UPDATE_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',LAST_KYC_UPDATE_DATE))) >= 10) GROUP BY RISK_CATEGORY ORDER BY RISK_CATEGORY ASC
```

**System SQL:**
```sql
SELECT RISK_CATEGORY,
       COUNT(*) AS customer_count
FROM customer
WHERE (RISK_CATEGORY = 'H' AND LAST_KYC_UPDATE_DATE < date('now', '-2 years'))
   OR (RISK_CATEGORY = 'M' AND LAST_KYC_UPDATE_DATE < date('now', '-8 years'))
   OR (RISK_CATEGORY = 'L' AND LAST_KYC_UPDATE_DATE < date('now', '-10 years'))
GROUP BY RISK_CATEGORY
ORDER BY RISK_CATEGORY
```

**Gold first 3 rows:**
```json
[
  {
    "RISK_CATEGORY": "H",
    "overdue_customers": 54
  },
  {
    "RISK_CATEGORY": "L",
    "overdue_customers": 125
  },
  {
    "RISK_CATEGORY": "M",
    "overdue_customers": 33
  }
]
```

**System first 3 rows:**
```json
[
  {
    "RISK_CATEGORY": "H",
    "customer_count": 54
  },
  {
    "RISK_CATEGORY": "L",
    "customer_count": 125
  },
  {
    "RISK_CATEGORY": "M",
    "customer_count": 33
  }
]
```

## H03 — PASS

- **Question:** Under the RBI periodic KYC updation rules, which 5 pincodes have the most overdue high-risk customers?
- **Generated `data_question`:** Which 5 COM_AREA_PINCODE have the highest number of high‑risk customers whose LAST_KYC_UPDATE_DATE is more than 2 years before today?
- **Coverage:** `full`
- **Row counts:** gold=5 | system=5
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COM_AREA_PINCODE, COUNT(*) AS overdue_high_risk_customers FROM customer WHERE RISK_CATEGORY = 'H' AND ((strftime('%Y','now') - strftime('%Y',LAST_KYC_UPDATE_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',LAST_KYC_UPDATE_DATE))) >= 2 GROUP BY COM_AREA_PINCODE ORDER BY overdue_high_risk_customers DESC, COM_AREA_PINCODE ASC LIMIT 5
```

**System SQL:**
```sql
SELECT COM_AREA_PINCODE, COUNT(*) AS high_risk_count
FROM customer
WHERE RISK_CATEGORY = 'H'
  AND LAST_KYC_UPDATE_DATE < date('now', '-2 years')
GROUP BY COM_AREA_PINCODE
ORDER BY high_risk_count DESC
LIMIT 5
```

**Gold first 3 rows:**
```json
[
  {
    "COM_AREA_PINCODE": "110001",
    "overdue_high_risk_customers": 4
  },
  {
    "COM_AREA_PINCODE": "411014",
    "overdue_high_risk_customers": 4
  },
  {
    "COM_AREA_PINCODE": "500001",
    "overdue_high_risk_customers": 4
  }
]
```

**System first 3 rows:**
```json
[
  {
    "COM_AREA_PINCODE": "600020",
    "high_risk_count": 4
  },
  {
    "COM_AREA_PINCODE": "600001",
    "high_risk_count": 4
  },
  {
    "COM_AREA_PINCODE": "500001",
    "high_risk_count": 4
  }
]
```

## H04 — PASS

- **Question:** Under the RBI periodic KYC updation rules, how many low-risk senior citizen customers are overdue for KYC updation?
- **Generated `data_question`:** How many customers with RISK_CATEGORY = 'L' and SENIOR_CITIZEN_FLAG IN ('S', 'SS') have LAST_KYC_UPDATE_DATE more than 10 years before today?
- **Coverage:** `full`
- **Row counts:** gold=1 | system=1
- **Failure reason:** None

**Gold SQL:**
```sql
SELECT COUNT(*) AS overdue_low_risk_seniors FROM customer WHERE RISK_CATEGORY = 'L' AND SENIOR_CITIZEN_FLAG IN ('S', 'SS') AND ((strftime('%Y','now') - strftime('%Y',LAST_KYC_UPDATE_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',LAST_KYC_UPDATE_DATE))) >= 10
```

**System SQL:**
```sql
SELECT COUNT(*) AS low_risk_senior_count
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
    "low_risk_senior_count": 37
  }
]
```

## H05 — PASS

- **Question:** Check beneficial ownership compliance of our non-individual customers under the RBI KYC Directions.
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
