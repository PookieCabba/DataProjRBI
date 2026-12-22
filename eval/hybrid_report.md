# Hybrid Evaluation Report

- **Passed:** 1/1
- **LLM calls:** 3 live, 0 cache hits

## H01 — PASS

- **Question:** Under the RBI KYC Directions, which customers were minors when their account was created and are 18 or older now, requiring fresh photographs and KYC updation?
- **Generated `data_question`:** List UCIC and CUSTOMER_NAME of customers where the difference between CUSTOMER_CREATION_DATE and DOB_DOI is less than 18 years (account opened while minor) and the difference between today and DOB_DOI is at least 18 years (now 18 or older).
- **Coverage:** `full`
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
  AND ((strftime('%Y', CUSTOMER_CREATION_DATE) - strftime('%Y', DOB_DOI))
       - (strftime('%m-%d', CUSTOMER_CREATION_DATE) < strftime('%m-%d', DOB_DOI))) < 18
  AND ((strftime('%Y','now') - strftime('%Y', DOB_DOI))
       - (strftime('%m-%d','now') < strftime('%m-%d', DOB_DOI))) >= 18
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
