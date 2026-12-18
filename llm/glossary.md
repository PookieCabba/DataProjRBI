# Banking Term Glossary (`customer` table, SQLite)

Use these exact SQL mappings when translating bank-analyst questions against the `customer` table:

| Business Term / Synonym | Exact SQLite Mapping | Notes |
| :--- | :--- | :--- |
| **senior** / senior citizen | `SENIOR_CITIZEN_FLAG IN ('S', 'SS')` | Includes both regular seniors (`S`) and super-seniors (`SS`) unless explicitly excluded. |
| **regular senior** (excluding super-seniors) | `SENIOR_CITIZEN_FLAG = 'S'` | Use only when super-seniors are explicitly excluded. |
| **super senior** / super-senior citizen | `SENIOR_CITIZEN_FLAG = 'SS'` | Sub-classification for super-senior citizens. |
| **minor** / underage / youth | `MINOR_FLAG = 'Y'` | Individual customer reported as a minor. |
| **adult non-senior** / standard adult | `MINOR_FLAG = 'N' AND SENIOR_CITIZEN_FLAG = 'N'` | Individual customer who is neither minor nor senior. |
| **non-individual** / company / corporate / entity | `CUST_GENDER = 'O'` | Non-individual accounts also have `MINOR_FLAG = 'NA'` and `SENIOR_CITIZEN_FLAG = 'NA'`. |
| **individual** / retail / personal customer | `CUST_GENDER <> 'O'` | Equivalently `CUST_GENDER IN ('M', 'F', 'T')`. |
| **male** / **female** / **transgender** | `CUST_GENDER = 'M'` / `'F'` / `'T'` | Allowed individual gender codes from data dictionary. |
| **age in completed years** (as of today) | `(strftime('%Y','now') - strftime('%Y',DOB_DOI)) - (strftime('%m-%d','now') < strftime('%m-%d',DOB_DOI))` | Exact completed years from `DOB_DOI` (Date of Birth for individuals, Date of Incorporation for non-individuals). |
| **age at onboarding** | `(strftime('%Y',CUSTOMER_CREATION_DATE) - strftime('%Y',DOB_DOI)) - (strftime('%m-%d',CUSTOMER_CREATION_DATE) < strftime('%m-%d',DOB_DOI))` | Completed years between `DOB_DOI` and `CUSTOMER_CREATION_DATE` (only when the question says at opening or at onboarding). |
| **tenure** / with the bank for / customer since / how long ago joined | `(strftime('%Y','now') - strftime('%Y',CUSTOMER_CREATION_DATE)) - (strftime('%m-%d','now') < strftime('%m-%d',CUSTOMER_CREATION_DATE))` | Completed years since `CUSTOMER_CREATION_DATE`. |
| **percentage** / share / proportion | `ROUND(100.0 * part / total, 2)` | Always use the denominator stated by the question (e.g. all customers, individuals only, or within each group). |
| **recent** or **new customers** | `CUSTOMER_CREATION_DATE >= date('now', '-12 months')` | Created in the last 12 months unless the question states a different period. |
| **pincode prefix** | `SUBSTR(COM_AREA_PINCODE, 1, 3)` | First 3 digits of `COM_AREA_PINCODE` unless another length (e.g. 1-digit region or 2-digit zone) is explicitly stated. |
| **UCIC** / customer ID | `UCIC` | Unique customer identifier (primary key). |
| **primary mobile** / registered phone | `MOBILE_NUMBER` | 10-digit text field with no leading zero, country code, or special characters. |
| **onboarding date** / signup / account creation date | `CUSTOMER_CREATION_DATE` | Stored as ISO text `YYYY-MM-DD`. |
| **low risk** / **medium risk** / **high risk** customer | `RISK_CATEGORY = 'L'` / `'M'` / `'H'` | Customer KYC risk category (`L` = Low, `M` = Medium, `H` = High). |
| **last KYC update** / periodic updation date | `LAST_KYC_UPDATE_DATE` | Stored as ISO text `YYYY-MM-DD`, always `>= CUSTOMER_CREATION_DATE` and `<= today`. |
| **never updated KYC** / KYC unchanged since onboarding | `LAST_KYC_UPDATE_DATE = CUSTOMER_CREATION_DATE` | Customers whose KYC has not been updated since account creation. |
| **Not Applicable (`NA`)** vs missing (`NULL`) | `MINOR_FLAG = 'NA'` / `SENIOR_CITIZEN_FLAG = 'NA'` | String `'NA'` marks non-individual accounts; missing values are SQL `IS NULL` or `TRIM(col) = ''`. |

