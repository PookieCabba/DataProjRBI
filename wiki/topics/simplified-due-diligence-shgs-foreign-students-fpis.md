---
title: Simplified Due Diligence for SHGs, Foreign Students, and FPIs
type: topic
summary: Simplified KYC norms for Self Help Groups (SHGs), Non-Resident Ordinary (NRO) accounts of foreign students, and SEBI-registered Foreign Portfolio Investors (FPIs) under the Portfolio Investment Scheme.
sources:
  - Para 47
  - Para 48
  - Para 49(1)
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - data/fpi-kyc-documents-table.md
  - topics/legal-entities-cdd.md
  - topics/individual-cdd-documents-and-aadhaar.md
updated: 2026-12-21
---

# Simplified Due Diligence for SHGs, Foreign Students, and FPIs

## Overview

Chapter VI Section F.2 prescribes Simplified Due Diligence (SDD) norms for Self Help Groups (SHGs), foreign students opening NRO accounts, and SEBI-eligible Foreign Portfolio Investors (FPIs) investing under the Portfolio Investment Scheme (PIS) [Para 47, p. 49] [Para 48, pp. 49-50] [Para 49(1), p. 50].

## Key Provisions

### Self Help Groups (SHGs)

- **Savings account opening:** Banks are not required to conduct CDD on all members of an SHG when opening the SHG's savings bank account; CDD of all office bearers suffices [Para 47, p. 49].
- **Credit linking:** The bank may undertake CDD of all SHG members at the time of credit linking of SHGs [Para 47, p. 49].

### Foreign Students (NRO Accounts)

- **Initial opening documents:** At its option, a bank may open a Non-Resident Ordinary (NRO) bank account for a foreign student using their passport (with visa and immigration endorsement) showing home-country identity and address, a photograph, and an admission offer letter from the educational institution in India [Para 48, pp. 49-50].
- **30-day local address verification and temporary caps:** The bank must obtain a local address declaration within 30 days of account opening and verify it; pending verification, foreign remittances into the account may not exceed USD 1,000 (or equivalent) and aggregate withdrawals of the same are capped at ₹50,000 during the 30-day period [Para 48, pp. 49-50].
- **FEMA/NRO governance and prior RBI approval:** The account is treated as a normal NRO account governed by RBI NRO instructions and FEMA 1999 [Para 48, pp. 49-50]. Students with Pakistani nationality require prior RBI approval to open the account [Para 48, pp. 49-50].

### Foreign Portfolio Investors (FPIs)

- **SEBI-eligible FPIs under PIS:** Accounts of FPIs eligible/registered under SEBI guidelines for investment under the Portfolio Investment Scheme (PIS) are opened using the category-wise document schedule in Para 49(2), subject to Income Tax (FATCA/CRS) Rules [Para 49(1), p. 50] (see [FPI Simplified KYC Document Schedule & Categories](../data/fpi-kyc-documents-table.md)).
- **Undertaking for exempted documents:** The bank must obtain an undertaking from the FPI or its Global Custodian that exempted documents listed in Para 49(2) will be submitted as and when required [Para 49(1), p. 50].

## Data mapping

- `CUST_GENDER`: Non-individual SHG and FPI entity accounts are coded `'O'` [Para 47, p. 49] [Para 49(1), p. 50].
- `CUSTOMER_CREATION_DATE`: Starts the 30-day period for a foreign student to submit and have their local address verified under the temporary remittance/withdrawal caps [Para 48, pp. 49-50].

## Sources

- [Para 47, p. 49] — Simplified norms for Self Help Groups (SHGs) (`chunk_0189`).
- [Para 48, pp. 49-50] — Opening NRO accounts for foreign students (`chunk_0190`).
- [Para 49(1), p. 50] — Simplified KYC norms and undertaking for Foreign Portfolio Investors (FPIs) (`chunk_0191`).
