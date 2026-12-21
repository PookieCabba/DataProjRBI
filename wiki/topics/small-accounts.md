---
title: Small Accounts
type: topic
summary: Simplified individual bank account rules under Para 28 with ₹1 lakh annual credit, ₹10,000 monthly withdrawal, and ₹50,000 balance limits, 12+12 month validity, prisoner provisions, and foreign remittance restrictions.
sources:
  - Para 28(1)
  - Para 28(2)
  - Para 28(3)
  - Para 28(4)(i)
  - Para 28(4)(ii)
  - Para 28(4)(iii)
  - Para 28(4)(iv)
  - Para 28(4)(v)
  - Para 28(4)(vi)
  - Para 28(4)(vii)
  - Para 28(4)(viii)
  - Para 28(4)(ix)
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - topics/individual-cdd-documents-and-aadhaar.md
  - topics/vcip-scope-and-infrastructure.md
  - topics/risk-categorisation-of-customers.md
updated: 2026-12-21
---

# Small Accounts

## Overview

As an alternative to standard individual CDD under Paragraph 23, a commercial bank must open a `'Small Account'` for an individual desiring to open a bank account, subject to statutory transaction and balance caps, simplified onboarding, time-bound validity, and foreign remittance restrictions [Para 28(1), p. 36] [Para 28(4)(i), p. 36] [Para 28(4)(ix), p. 37].

## Key Provisions

### Transaction and Balance Limitations

- **Annual credit cap:** Aggregate of all credits in a financial year must not exceed ₹1,00,000 [Para 28(1), p. 36].
- **Monthly withdrawal/transfer cap:** Aggregate of all withdrawals and transfers in a month must not exceed ₹10,000 [Para 28(2), p. 36].
- **Maximum balance cap:** Balance at any point of time must not exceed ₹50,000, except that this balance limit does not apply to deposits made through Government grants, welfare benefits, and payments against procurements [Para 28(3), p. 36].
- **Pre-transaction limit enforcement:** The bank must verify that stipulated monthly/annual transaction and balance limits are not breached before allowing any transaction [Para 28(4)(iv), p. 36].

### Onboarding, Branch Controls & Validity Period

- **Simplified identification:** The bank obtains a self-attested photograph from the customer [Para 28(4)(i), p. 36], and a designated bank officer certifies under signature that the customer affixed their signature or thumb impression in the officer's presence [Para 28(4)(ii), p. 36].
- **Prisoners in jail:** Where the individual is a prisoner in a jail, signature/thumbprint is affixed before and certified by the officer-in-charge of the jail, and the account remains operational only if the prisoner annually submits proof of address issued by the officer-in-charge of the jail [Para 28(4)(ii), p. 36].
- **Eligible branches:** Small accounts may be opened only at Core Banking Solution (CBS) linked branches or branches capable of manually monitoring and ensuring foreign remittances are not credited [Para 28(4)(iii), p. 36].
- **12-month validity and extension:** The account remains operational initially for 12 months, extendable for a further 12 months if the account holder applies and furnishes evidence of having applied for any OVD during the first 12 months [Para 28(4)(v), p. 36]. The bank must review the entire relaxation provisions after 24 months [Para 28(4)(vi), p. 36].
- **Government-notified operational periods:** Notwithstanding the 12-month/24-month provisions, small accounts remained operational between April 1, 2020 and June 30, 2020, and during such other periods as the Central Government may notify [Para 28(4)(vii), pp. 36-37].

### Monitoring, Foreign Remittances & Limit Breaches

- **ML/TF suspicion or high-risk scenarios:** The bank must monitor small accounts and, upon suspicion of ML/TF or other high-risk scenarios, establish customer identity under Para 23 or V-CIP (Paras 26 and 27) [Para 28(4)(viii), p. 37].
- **Foreign remittances:** Foreign remittances must not be credited to a small account unless customer identity is fully established under Para 23 or Paras 26 and 27 [Para 28(4)(ix), p. 37].
- **Withdrawals after credit/balance breach:** If an account becomes ineligible as a small account because credits or balance exceed permissible limits, the bank may still allow withdrawals within the prescribed small-account withdrawal limits where those withdrawal limits have not been breached [Para 28(4)(ix), p. 37].

## Data mapping

- `CUSTOMER_CREATION_DATE`: Governs the 12-month initial operational window, the 12-month extension upon OVD application proof, and the 24-month review of relaxation provisions [Para 28(4)(v), p. 36] [Para 28(4)(vi), p. 36].
- `RISK_CATEGORY`: High-risk scenarios in small accounts trigger full customer identification under Para 23 or V-CIP (Paras 26 and 27) [Para 28(4)(viii), p. 37].

## Sources

- [Para 28(1), p. 36] — ₹1 lakh annual aggregate credit limit (`chunk_0138`).
- [Para 28(2), p. 36] — ₹10,000 monthly withdrawal and transfer limit (`chunk_0139`).
- [Para 28(3), p. 36] — ₹50,000 balance limit and Government grant/welfare/procurement carve-out (`chunk_0140`).
- [Para 28(4)(i), p. 36] — Self-attested photograph requirement (`chunk_0141`).
- [Para 28(4)(ii), p. 36] — Designated officer certification and prisoner account rules (`chunk_0142`).
- [Para 28(4)(iii), p. 36] — CBS-linked or manually monitored branch requirement (`chunk_0143`).
- [Para 28(4)(iv), p. 36] — Pre-transaction limit breach check (`chunk_0144`).
- [Para 28(4)(v), p. 36] — 12-month initial validity and 12-month OVD-application extension (`chunk_0145`).
- [Para 28(4)(vi), p. 36] — 24-month review of relaxation provisions (`chunk_0146`).
- [Para 28(4)(vii), pp. 36-37] — April 1–June 30, 2020 and Government-notified operational windows (`chunk_0147`).
- [Para 28(4)(viii), p. 37] — Monitoring and full identification on ML/TF suspicion or high-risk scenarios (`chunk_0148`).
- [Para 28(4)(ix), p. 37] — Foreign remittance prohibition and post-breach withdrawal allowance (`chunk_0149`).
