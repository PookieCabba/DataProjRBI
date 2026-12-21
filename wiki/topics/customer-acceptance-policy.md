---
title: Customer Acceptance Policy
type: topic
summary: Mandatory Customer Acceptance Policy rules governing prohibited accounts, CDD preconditions, KYC information collection, joint accounts, representation, and non-denial safeguards.
sources:
  - Para 16
  - Para 17(1)
  - Para 17(2)
  - Para 17(3)
  - Para 17(4)
  - Para 17(5)
  - Para 17(7)
  - Para 17(8)
  - Para 18
related:
  - data/definitions.md
  - sources/chapter-iii-customer-acceptance-policy.md
  - topics/ucic-level-cdd-and-verification.md
  - topics/tipping-off-and-str-escalation.md
  - topics/customer-identification-procedure.md
  - topics/periodic-kyc-updation.md
updated: 2026-12-21
---

# Customer Acceptance Policy

## Overview

Every commercial bank must frame a Customer Acceptance Policy [Para 16, p. 21]. The policy sets mandatory entry gates before establishing an account-based relationship or conducting a transaction, while ensuring that banking facilities are not unfairly denied to the general public [Para 17(3), p. 21] [Para 18, p. 22].

## Key Provisions

- **No anonymous or benami accounts:** The bank must not open any account in an anonymous or fictitious/benami name [Para 17(1), p. 21].
- **Refusal when CDD cannot be applied:** The bank must not open an account where it is unable to apply appropriate CDD measures due to customer non-cooperation or unreliability of documents or information furnished, and must consider filing an STR if necessary [Para 17(2), p. 21].
- **CDD prerequisite for transactions and relationships:** The bank must not undertake a transaction or commence an account-based relationship without following the CDD procedure [Para 17(3), p. 21].
- **Mandatory and optional KYC information:** The bank must specify the mandatory information to be sought for KYC purposes during account opening and periodic updation [Para 17(4), p. 21]. Any additional information not specified in the bank's internal KYC policy may only be obtained with the explicit consent of the customer [Para 17(5), p. 21].
- **Joint accounts:** While opening a joint account, the bank must follow the CDD procedure for all joint account holders [Para 17(7), p. 21].
- **Acting on behalf of another:** The bank must clearly spell out the circumstances in which a customer is permitted to act on behalf of another person or entity [Para 17(8), p. 21].

## Governance & Documentation

- **Non-denial of banking facilities:** The Customer Acceptance Policy must not result in denial of a banking or financial facility to members of the general public, especially those who are financially or socially disadvantaged, including Persons with Disabilities (PwDs) [Para 18, p. 22].
- **Reasoned rejections:** The bank must not reject an application for onboarding or periodic updation of KYC without application of mind, and the officer concerned must duly record the reason(s) for rejection [Para 18, p. 22].

## Data mapping

- `CUSTOMER_NAME`: Banks must not open any account in an anonymous or fictitious/benami name [Para 17(1), p. 21].
- `CUSTOMER_CREATION_DATE`: An account-based relationship may not be commenced without following the CDD procedure [Para 17(3), p. 21].
- `LAST_KYC_UPDATE_DATE`: The Customer Acceptance Policy must specify mandatory KYC information to be sought both at account opening and during periodic updation, and periodic updation applications cannot be rejected without application of mind and recorded reasons [Para 17(4), p. 21] [Para 18, p. 22].

## Sources

- [Para 16, p. 21] — Requirement to frame a Customer Acceptance Policy (`chunk_0060`).
- [Para 17(1), p. 21] — Prohibition on anonymous or fictitious/benami accounts (`chunk_0061`).
- [Para 17(2), p. 21] — Prohibition on opening accounts when CDD cannot be applied (`chunk_0062`).
- [Para 17(3), p. 21] — CDD required before transactions or account-based relationships (`chunk_0063`).
- [Para 17(4), p. 21] — Mandatory KYC information at onboarding and periodic updation (`chunk_0064`).
- [Para 17(5), p. 21] — Explicit consent for additional unspecified information (`chunk_0065`).
- [Para 17(7), p. 21] — CDD for all joint account holders (`chunk_0067`).
- [Para 17(8), p. 21] — Rules for acting on behalf of another person or entity (`chunk_0068`).
- [Para 18, p. 22] — Financial inclusion safeguard and recorded rejection reasons (`chunk_0073`).
