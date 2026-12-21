---
title: Ongoing Transaction Monitoring and Risk Review
type: topic
summary: Ongoing due diligence rules requiring transaction monitoring against customer profiles, four mandatory red-flag patterns, six-monthly risk-category reviews, and MLM company scrutiny.
sources:
  - Para 39
  - Para 40
  - Para 41
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - topics/risk-categorisation-of-customers.md
  - topics/periodic-kyc-updation.md
  - topics/tipping-off-and-str-escalation.md
  - topics/fiu-ind-reporting-and-alert-systems.md
  - topics/highly-suspicious-accounts-debit-hold-sop.md
updated: 2026-12-21
---

# Ongoing Transaction Monitoring and Risk Review

## Overview

Commercial banks must undertake ongoing due diligence of customers to ensure that their transactions remain consistent with the bank's knowledge about the customers, their business and risk profile, and their source of funds or wealth [Para 39, p. 41]. The extent of monitoring must be aligned with the risk category of the customer [Para 41, pp. 41-42].

## Key Provisions

### Mandatory Transaction Monitoring Patterns

Without limiting other factors that require close monitoring, the bank must necessarily monitor the following transaction types [Para 40, p. 41]:

- **Large, complex, or unusual transactions:** Large and complex transactions including RTGS transactions, and those with unusual patterns inconsistent with normal and expected customer activity that have no apparent economic rationale or legitimate purpose [Para 40, p. 41].
- **Account threshold breaches:** Transactions exceeding thresholds prescribed for specific categories of accounts [Para 40, p. 41].
- **Turnover-to-balance mismatch:** High account turnover inconsistent with the size of the balance maintained [Para 40, p. 41].
- **Third-party instruments followed by large cash withdrawals:** Deposit of third-party cheques, drafts, etc. in existing and newly opened accounts followed by cash withdrawals for large amounts [Para 40, p. 41].
- **Use of technology:** For ongoing due diligence, the bank may consider adopting appropriate innovations including artificial intelligence and machine learning (AI and ML) technologies to support effective monitoring [Para 40, p. 41].

### Risk-Aligned Monitoring, Periodic Risk Review & MLM Accounts

- **Six-monthly risk categorisation review:** The bank must put in place a system for periodic review of the risk categorisation of accounts at least once in every six months and establish the need for applying enhanced due diligence measures [Para 41, pp. 41-42].
- **Intensified monitoring for high-risk accounts:** High-risk accounts must be subjected to more intensified monitoring [Para 41, pp. 41-42].
- **Marketing firms and MLM companies:** The bank must closely monitor transactions in accounts of marketing firms, especially Multi-level Marketing (MLM) companies [Para 41, pp. 41-42]. Cases where a large number of cheque books are sought by the company, multiple small deposits (generally in cash) are made across the country into one bank account, or a large number of cheques are issued bearing similar amounts/dates must be immediately reported to the RBI and other appropriate authorities such as FIU-IND [Para 41, pp. 41-42].

## Data mapping

- `RISK_CATEGORY`: Determines the intensity of ongoing transaction monitoring (high-risk accounts require more intensified monitoring) and must be reviewed periodically at least once in every six months to assess the need for enhanced due diligence [Para 41, pp. 41-42].

## Sources

- [Para 39, p. 41] — General obligation for ongoing due diligence of customer transactions (`chunk_0160`).
- [Para 40, p. 41] — Mandatory transaction monitoring triggers and optional AI/ML adoption (`chunk_0161`).
- [Para 41, pp. 41-42] — Risk-aligned monitoring, six-monthly risk categorisation review, high-risk intensification, and MLM reporting (`chunk_0162`).
