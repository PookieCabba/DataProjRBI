---
title: Bank Terms and SQL Mappings
type: data
summary: Bank terms used in customer data questions, their exact SQL mapping, and the related KYC rule where one exists. Source for llm/glossary.md.
sources:
  - Para 20
  - Para 38
  - Para 42(1)
  - Para 42(3)(v)
  - Para 70
related:
  - data/definitions.md
  - topics/risk-categorisation-of-customers.md
  - topics/minor-becoming-major-kyc.md
updated: 2026-12-23
---

# Bank Terms and SQL Mappings

## Overview

This page is the single place to edit bank terms. After any change, run `venv/bin/python scripts/build_glossary.py` to regenerate `llm/glossary.md`, which the SQL generator reads. The SQL mappings and notes are project conventions for the `customer` table, not RBI text. The last column names the related paragraph of the Directions, or — when there is none.

## Reference Table

| Business Term / Synonym | Exact SQLite Mapping | Notes | KYC Rule |
| :--- | :--- | :--- | :--- |
| **senior** / senior citizen | `SENIOR_CITIZEN_FLAG IN ('S', 'SS')` | Includes both regular seniors (`S`) and super-seniors (`SS`) unless explicitly excluded. | — |
| **regular senior** (excluding super-seniors) | `SENIOR_CITIZEN_FLAG = 'S'` | Use only when super-seniors are explicitly excluded. | — |
| **super senior** / super-senior citizen | `SENIOR_CITIZEN_FLAG = 'SS'` | Sub-classification for super-senior citizens. | — |
| **minor** / underage / youth | `MINOR_FLAG = 'Y'` | Individual customer reported as a minor. | — |
| **adult non-senior** / standard adult | `MINOR_FLAG = 'N' AND SENIOR_CITIZEN_FLAG = 'N'` | Individual customer who is neither minor nor senior. | — |
| **non-individual** / company / corporate / entity | `CUST_GENDER = 'O'` | Non-individual accounts also have `MINOR_FLAG = 'NA'` and `SENIOR_CITIZEN_FLAG = 'NA'`. | [Para 38, pp. 40-41] |
| **individual** / retail / personal customer | `CUST_GENDER <> 'O'` | Equivalently `CUST_GENDER IN ('M', 'F', 'T')`. | — |
| **male** / **female** / **transgender** | `CUST_GENDER = 'M'` / `'F'` / `'T'` | Allowed individual gender codes from data dictionary. | — |
| **age in completed years** (as of today) | `(strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))` | Exact completed years from `DOB_DOI`. Age- and minor-based conditions apply to individuals only (`CUST_GENDER <> 'O'`), since `DOB_DOI` is Date of Incorporation for non-individuals. | — |
| **age- and minor-based conditions** | `CUST_GENDER <> 'O'` | Always filter to individual customers (`CUST_GENDER <> 'O'`) when filtering or computing by age or minor status. | — |
| **Age at account opening / minor at opening** | `(strftime('%Y',CUSTOMER_CREATION_DATE) - strftime('%Y',DOB_DOI)) - (strftime('%m-%d',CUSTOMER_CREATION_DATE) < strftime('%m-%d',DOB_DOI))` | Completed years between `DOB_DOI` and `CUSTOMER_CREATION_DATE` (only when the question says at opening or at onboarding). "Was a minor when the account was opened" = this expression `< 18`, individuals only (`CUST_GENDER <> 'O'`). Note: `MINOR_FLAG` and `SENIOR_CITIZEN_FLAG` describe status TODAY — never use them for "at the time of account opening" or together with a "now 18+" condition. | [Para 42(3)(v), pp. 43-44] |
| **tenure** / with the bank for / customer since / how long ago joined | `(strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE))` | Completed years since `CUSTOMER_CREATION_DATE`. | — |
| **numeric / date ranges** (e.g. `2-5 years`) | `val >= lower AND val < upper` | Numeric and date ranges include the lower bound and exclude the upper bound (`2-5 years` means 2 to under 5) unless the question explicitly states otherwise (e.g. inclusive). | — |
| **percentage** / share / proportion | `ROUND(100.0 * part / total, 2)` | Always use the denominator stated by the question (e.g. all customers, individuals only, or within each group). | — |
| **recent** or **new customers** | `CUSTOMER_CREATION_DATE >= date('now', '-12 months')` | Created in the last 12 months unless the question states a different period. | — |
| **pincode prefix** | `COM_AREA_PINCODE LIKE '<digits>%'` or `SUBSTR(COM_AREA_PINCODE, 1, n)` | Use as many digits `n` as the question gives (e.g. `LIKE '38%'` or `SUBSTR(COM_AREA_PINCODE, 1, 2)` for a 2-digit prefix); default to `SUBSTR(COM_AREA_PINCODE, 1, 3)` when no digit length is stated. | — |
| **UCIC** / customer ID | `UCIC` | Unique customer identifier (primary key). | [Para 70, p. 66] |
| **primary mobile** / registered phone | `MOBILE_NUMBER` | 10-digit text field with no leading zero, country code, or special characters. | — |
| **onboarding date** / signup / account creation date | `CUSTOMER_CREATION_DATE` | Stored as ISO text `YYYY-MM-DD`. | — |
| **low risk** / **medium risk** / **high risk** customer | `RISK_CATEGORY = 'L'` / `'M'` / `'H'` | Customer KYC risk category (`L` = Low, `M` = Medium, `H` = High). | [Para 20, p. 23] |
| **last KYC update** / periodic updation date | `LAST_KYC_UPDATE_DATE` | Stored as ISO text `YYYY-MM-DD`, always `>= CUSTOMER_CREATION_DATE` and `<= today`. | [Para 42(1), p. 42] |
| **never updated KYC** / KYC unchanged since onboarding | `LAST_KYC_UPDATE_DATE = CUSTOMER_CREATION_DATE` | Customers whose KYC has not been updated since account creation. | — |
| **Not Applicable (`NA`)** vs missing (`NULL`) | `MINOR_FLAG = 'NA'` / `SENIOR_CITIZEN_FLAG = 'NA'` | String `'NA'` marks non-individual accounts; missing values are SQL `IS NULL` or `TRIM(col) = ''`. | — |

## Sources

- [Para 20, p. 23]
- [Para 38, pp. 40-41]
- [Para 42(1), p. 42]
- [Para 42(3)(v), pp. 43-44]
- [Para 70, p. 66]
