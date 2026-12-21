---
title: UCIC-Level CDD and Statutory Verification Controls
type: topic
summary: Rules requiring UCIC-level CDD reuse for existing KYC-compliant customers, sanctions list screening, and verification of PAN, digital signatures, and GST numbers.
sources:
  - Para 17(6)
  - Para 17(9)
  - Para 17(10)
  - Para 17(11)
  - Para 17(12)
related:
  - data/definitions.md
  - sources/chapter-iii-customer-acceptance-policy.md
  - topics/customer-acceptance-policy.md
  - topics/customer-identification-procedure.md
  - topics/existing-customer-pan-or-form-60.md
  - topics/sanctions-screening-uapa-wmd-fatf.md
  - topics/secrecy-fatca-payments-ucic-and-staff-controls.md
updated: 2026-12-21
---

# UCIC-Level CDD and Statutory Verification Controls

## Overview

As part of its Customer Acceptance Policy, a commercial bank must apply Customer Due Diligence (CDD) at the Unique Customer Identification Code (UCIC) level and maintain screening and official-source verification controls for sanctions lists, PAN, digital signatures, and GST numbers [Para 17(6), p. 21] [Para 17(9), p. 21] [Para 17(10), p. 21] [Para 17(11), pp. 21-22] [Para 17(12), p. 22].

## Key Provisions

- **UCIC-level CDD reuse:** The bank must apply the CDD procedure at the UCIC level; if an existing KYC-compliant customer of a bank wishes to open another account or avail of any other product or service from the same bank, no fresh CDD exercise is needed as far as customer identification is concerned [Para 17(6), p. 21].
- **Sanctions list screening:** The bank must put in place a suitable system to ensure that the customer's identity does not match any person or entity whose name appears in the sanctions lists indicated in Chapter IX of the Directions [Para 17(9), p. 21].
- **PAN verification:** Where Permanent Account Number (PAN) is obtained, the bank must verify it using the verification facility of the issuing authority [Para 17(10), p. 21].
- **Digital signature verification:** Where an equivalent e-document is obtained, the bank must verify the customer's digital signature on it in accordance with the Information Technology Act, 2000 (21 of 2000) [Para 17(11), pp. 21-22].
- **GST number verification:** Where Goods and Services Tax (GST) details are available, the bank must verify the GST number using the search/verification facility of the issuing authority [Para 17(12), p. 22].

## Data mapping

- `CUSTOMER_NAME`: Customer identification and CDD are applied at the UCIC level and screened against Chapter IX sanctions lists [Para 17(6), p. 21] [Para 17(9), p. 21].

## Sources

- [Para 17(6), p. 21] — UCIC-level CDD and no fresh identification CDD for existing KYC-compliant customers (`chunk_0066`).
- [Para 17(9), p. 21] — Sanctions list screening system (`chunk_0069`).
- [Para 17(10), p. 21] — PAN verification via issuing authority (`chunk_0070`).
- [Para 17(11), pp. 21-22] — Digital signature verification under the IT Act, 2000 (`chunk_0071`).
- [Para 17(12), p. 22] — GST number verification via issuing authority (`chunk_0072`).
