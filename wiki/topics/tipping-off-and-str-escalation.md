---
title: Tipping-Off Safeguards and STR Escalation
type: topic
summary: Rules requiring banks to halt CDD and file an STR with FIU-IND when CDD would tip off a suspected customer, consider STRs on failed CDD, and keep risk categorisation confidential.
sources:
  - Para 17(2)
  - Para 19
  - Para 20
related:
  - data/definitions.md
  - sources/chapter-iii-customer-acceptance-policy.md
  - sources/chapter-iv-risk-management.md
  - topics/customer-acceptance-policy.md
  - topics/risk-categorisation-of-customers.md
  - topics/fiu-ind-reporting-and-alert-systems.md
updated: 2026-12-21
---

# Tipping-Off Safeguards and STR Escalation

## Overview

Chapters III and IV establish anti-tipping-off safeguards and Suspicious Transaction Report (STR) escalation obligations when Customer Due Diligence (CDD) cannot be completed or could alert a suspected customer, and when handling customer risk categorisation [Para 17(2), p. 21] [Para 19, p. 22] [Para 20, p. 23].

## Key Provisions

- **STR when CDD would tip off the customer:** Where the bank forms a suspicion of money laundering or terrorist financing and reasonably believes that performing the CDD process will tip off the customer, it must not pursue the CDD process and must instead file an STR with FIU-IND [Para 19, p. 22].
- **STR consideration when CDD fails:** When the bank cannot open an account because it is unable to apply appropriate CDD measures due to customer non-cooperation or unreliable documents/information, it must consider filing an STR if necessary [Para 17(2), p. 21].
- **Confidentiality of risk categorisation:** The bank must keep a customer's risk categorisation and the specific reasons for such categorisation confidential and must not reveal this information to the customer to avoid tipping off [Para 20, p. 23].

## Data mapping

- `RISK_CATEGORY`: A customer's risk categorisation and the specific reasons for it must be kept confidential and must not be disclosed to the customer to avoid tipping off [Para 20, p. 23].

## Sources

- [Para 17(2), p. 21] — Considering an STR when appropriate CDD cannot be applied (`chunk_0062`).
- [Para 19, p. 22] — Stopping CDD and filing an STR with FIU-IND to avoid tipping off (`chunk_0074`).
- [Para 20, p. 23] — Keeping customer risk categorisation and its reasons confidential (`chunk_0075`).
