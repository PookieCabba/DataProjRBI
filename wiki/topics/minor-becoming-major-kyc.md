---
title: Minors Becoming Major — KYC Requirements
type: topic
summary: KYC updation rules for customers whose accounts were opened when they were minors upon attaining majority, requiring fresh photographs, current-standard CDD documents, and fresh KYC where needed.
sources:
  - Para 42(3)(v)
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - topics/periodic-kyc-updation.md
  - topics/customer-acceptance-policy.md
updated: 2026-12-21
---

# Minors Becoming Major — KYC Requirements

## Overview

Chapter VI Section E establishes specific KYC requirements for customers whose accounts were opened while they were minors when those customers become majors [Para 42(3)(v), pp. 43-44].

## Key Provisions

- **Fresh photographs:** Where a bank opened an account for a customer when the customer was a minor, the bank must obtain fresh photographs upon the customer becoming a major [Para 42(3)(v), pp. 43-44].
- **Current CDD standards:** At the time the customer becomes a major, the bank must ensure that CDD documents conforming to current CDD standards are available [Para 42(3)(v), pp. 43-44].
- **Fresh KYC where required:** Wherever required, the bank may carry out fresh KYC of customers for whom it opened an account when they were minors upon their becoming a major [Para 42(3)(v), pp. 43-44].

## Data mapping

- `DOB_DOI`: Records the individual customer's date of birth, used to determine when the customer attained majority and (compared against `CUSTOMER_CREATION_DATE`) whether the customer was a minor when the account was opened [Para 42(3)(v), pp. 43-44].
- `CUSTOMER_CREATION_DATE`: Records when the customer relationship was created, used alongside `DOB_DOI` to identify customers who were minors at the time of opening the account [Para 42(3)(v), pp. 43-44].
- `MINOR_FLAG`: Reflects the customer's **current** minor status (`Y` if currently a minor, `N` otherwise, `NA` for non-individuals); therefore, customers who were minors at account opening and have already become majors carry current status `N` rather than `Y` and must be identified via `DOB_DOI` and `CUSTOMER_CREATION_DATE` rather than `MINOR_FLAG` alone [Para 42(3)(v), pp. 43-44].
- `LAST_KYC_UPDATE_DATE`: Indicates whether KYC / CDD documents have been updated on or after the date the customer became a major [Para 42(3)(v), pp. 43-44].

## Sources

- [Para 42(3)(v), pp. 43-44] — Accounts of customers who were minors at account opening upon becoming major (`chunk_0169`).
