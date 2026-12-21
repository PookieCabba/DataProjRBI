---
title: Enhanced Due Diligence for Non-Face-to-Face Onboarding
type: topic
summary: EDD controls under Para 44 for non-face-to-face onboarding (other than Para 25), including V-CIP priority, opening-mobile lock, pre-operation address confirmation, PAN verification, first-credit rule, and high-risk classification.
sources:
  - Para 44(1)
  - Para 44(2)
  - Para 44(3)
  - Para 44(4)
  - Para 44(5)
  - Para 44(6)
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - topics/aadhaar-otp-non-face-to-face-accounts.md
  - topics/vcip-scope-and-infrastructure.md
  - topics/risk-categorisation-of-customers.md
  - topics/ongoing-transaction-monitoring.md
updated: 2026-12-21
---

# Enhanced Due Diligence for Non-Face-to-Face Onboarding

## Overview

Paragraph 44 sets Enhanced Due Diligence (EDD) requirements for non-face-to-face customer onboarding other than Para 25 Aadhaar OTP accounts—covering digital channels (such as CKYCR, DigiLocker, equivalent e-documents) and non-digital modes (such as OVDs certified by additional certifying authorities allowed for NRIs and PIOs) where the bank does not meet the customer physically or through V-CIP [Para 44(1), p. 47].

## Key Provisions

- **V-CIP as first option:** If the bank has introduced V-CIP, it must offer V-CIP as the first option for remote onboarding, and compliant V-CIP processes are treated on par with face-to-face CIP [Para 44(1), p. 47].
- **Single mobile-number lock:** Alternate mobile numbers must not be linked post-CDD for transaction OTPs or transaction updates; transactions must be permitted only from the mobile number used for account opening, and the bank must have a Board-approved policy detailing a robust due diligence process for requests to change the registered mobile number [Para 44(2), p. 47].
- **Pre-operation positive address confirmation:** Beyond obtaining current address proof, the bank must verify the current address through positive confirmation (such as address verification letter, contact point verification, or deliverables) before allowing operations in the account [Para 44(3), p. 47].
- **Mandatory PAN verification:** The bank must obtain PAN from the customer and verify it from the issuing authority's verification facility [Para 44(4), p. 47].
- **First-transaction credit rule:** The first transaction in the account must be a credit from an existing KYC-complied bank account of the customer [Para 44(5), p. 47].
- **High-risk categorisation and enhanced monitoring:** The bank must categorise such customers as high-risk customers and subject non-face-to-face accounts to enhanced monitoring until the customer's identity is verified face-to-face or through V-CIP [Para 44(6), p. 47].

## Data mapping

- `MOBILE_NUMBER`: Transactions are permitted only from the mobile number used at account opening; alternate mobile numbers may not be linked post-CDD for OTPs/updates, and changes require Board-approved due diligence [Para 44(2), p. 47].
- `RISK_CATEGORY`: Customers onboarded via non-face-to-face mode under Para 44 must be categorised as high-risk (`'H'`) until identity is verified face-to-face or through V-CIP [Para 44(6), p. 47].

## Sources

- [Para 44(1), p. 47] — V-CIP as first remote-onboarding option and parity with face-to-face CIP (`chunk_0181`).
- [Para 44(2), p. 47] — Opening-mobile lock and Board-approved mobile-change policy (`chunk_0182`).
- [Para 44(3), p. 47] — Positive address confirmation prior to allowing account operations (`chunk_0183`).
- [Para 44(4), p. 47] — Mandatory PAN collection and issuing-authority verification (`chunk_0184`).
- [Para 44(5), p. 47] — First transaction must be a credit from an existing KYC-complied bank account (`chunk_0185`).
- [Para 44(6), p. 47] — High-risk categorisation and enhanced monitoring until face-to-face or V-CIP verification (`chunk_0186`).
