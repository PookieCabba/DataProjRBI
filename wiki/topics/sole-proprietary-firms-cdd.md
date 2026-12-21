---
title: CDD Measures for Sole Proprietary Firms
type: topic
summary: CDD requirements for sole proprietary firms covering proprietor individual CDD, two business/activity proof documents from eight prescribed options, and single-document discretion with contact point verification.
sources:
  - Para 30
  - Para 31
  - Para 32
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - topics/individual-cdd-documents-and-aadhaar.md
  - topics/vcip-scope-and-infrastructure.md
  - topics/legal-entities-cdd.md
updated: 2026-12-21
---

# CDD Measures for Sole Proprietary Firms

## Overview

When opening an account in the name of a sole proprietary firm, a commercial bank must perform individual CDD on the proprietor and obtain proof of the firm's business or activity [Para 30, p. 37] [Para 31, pp. 37-38].

## Key Provisions

- **Proprietor CDD:** For opening an account in the name of a sole proprietary firm, the bank must carry out the CDD of the individual proprietor [Para 30, p. 37].
- **Proof of business/activity (two documents):** In addition to proprietor CDD, the bank must obtain any two of the following documents (or their equivalent e-documents) in the name of the proprietary firm [Para 31, pp. 37-38]:
  1. Registration certificate including Udyam Registration Certificate (URC) issued by the Government [Para 31, pp. 37-38].
  2. Certificate/licence issued by municipal authorities under the Shop and Establishment Act [Para 31, pp. 37-38].
  3. Sales and income tax returns [Para 31, pp. 37-38].
  4. CST/VAT/GST certificate [Para 31, pp. 37-38].
  5. Certificate/registration document issued by Sales Tax, Service Tax, or Professional Tax authorities [Para 31, pp. 37-38].
  6. IEC (Importer Exporter Code) issued by DGFT or licence/certificate of practice issued in the firm's name by a statutory professional body [Para 31, pp. 37-38].
  7. Complete Income Tax Return (not just the acknowledgement) in the name of the sole proprietor where the firm's income is reflected, duly authenticated/acknowledged by Income Tax authorities [Para 31, pp. 37-38].
  8. Utility bills such as electricity, water, or landline telephone bills [Para 31, pp. 37-38].

## Conditions & Exceptions

- **Single-document discretion:** Where the bank is satisfied that it is not possible to furnish two documents under Para 31, it may at its discretion accept only one of those documents as proof of business/activity, provided it undertakes contact point verification, collects any further information/clarifications needed to establish the firm's existence, and confirms and satisfies itself that it has verified the business activity from the address of the proprietary concern [Para 32, p. 38].

## Data mapping

- `CUST_GENDER`: Non-individual accounts are coded `'O'` in the customer table; for sole proprietary firms, the bank performs individual CDD on the proprietor alongside business/activity verification of the firm [Para 30, p. 37] [Para 31, pp. 37-38].

## Sources

- [Para 30, p. 37] — Proprietor individual CDD requirement (`chunk_0151`).
- [Para 31, pp. 37-38] — List of eight acceptable business/activity proof documents (`chunk_0152`).
- [Para 32, p. 38] — Discretion to accept one proof document with contact point verification (`chunk_0153`).
