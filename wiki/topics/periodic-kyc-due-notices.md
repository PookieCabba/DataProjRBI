---
title: Periodic KYC Due Notices and Reminders
type: topic
summary: Mandatory advance intimations and post-due-date reminders (including physical letters), required audit trail logging, and the January 1, 2026 implementation deadline for periodic KYC updation.
sources:
  - Para 42(7)
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - topics/periodic-kyc-updation.md
  - topics/risk-categorisation-of-customers.md
updated: 2026-12-21
---

# Periodic KYC Due Notices and Reminders

## Overview

Commercial banks must proactively intimate customers in advance to update their KYC and follow up with reminders after the due date, maintaining a per-customer audit trail of all intimations and reminders issued [Para 42(7), pp. 45-46].

## Key Provisions

- **Advance intimations before due date:** Prior to the due date of periodic KYC updation, the bank must send at least three advance intimations, including at least one intimation by letter, at appropriate intervals through available communication options/channels [Para 42(7), pp. 45-46].
- **Reminders after due date:** Subsequent to the due date, the bank must send at least three reminders, including at least one reminder by letter, at appropriate intervals to customers who have still not complied despite advance intimations [Para 42(7), pp. 45-46].
- **Contents of intimation/reminder letters:** The letter of intimation or reminder may include easy-to-understand instructions for updating KYC, an escalation mechanism for seeking help if required, and the consequences, if any, of failure to update KYC in time [Para 42(7), pp. 45-46].
- **Audit trail:** The issue of every advance intimation and reminder must be duly recorded in the bank's system against each customer for audit trail purposes [Para 42(7), pp. 45-46].
- **Implementation deadline:** Banks must expeditiously implement these notice and reminder requirements no later than January 01, 2026 [Para 42(7), pp. 45-46].

## Data mapping

- `LAST_KYC_UPDATE_DATE`: Used with `CUSTOMER_CREATION_DATE` and `RISK_CATEGORY` to determine each customer's periodic KYC due date for triggering advance intimations and post-due reminders [Para 42(7), pp. 45-46].
- `CUSTOMER_CREATION_DATE`: Fallback anchor date when a customer has no prior periodic KYC update [Para 42(7), pp. 45-46].
- `RISK_CATEGORY`: Determines the applicable periodic KYC cycle whose due date governs advance intimations and reminders [Para 42(7), pp. 45-46].

## Sources

- [Para 42(7), pp. 45-46] — Due notices, reminders, audit trail, and implementation deadline for periodic KYC updation (`chunk_0179`).
