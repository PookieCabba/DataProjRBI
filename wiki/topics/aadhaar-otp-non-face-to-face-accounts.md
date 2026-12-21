---
title: Aadhaar OTP Non-Face-to-Face Accounts
type: topic
summary: Strict consent, mobile-number, balance/credit/loan caps, one-year full-CDD deadline, CKYCR tagging, and alert-monitoring conditions for accounts opened via non-face-to-face Aadhaar OTP e-KYC.
sources:
  - Para 25(1)
  - Para 25(2)
  - Para 25(3)
  - Para 25(4)
  - Para 25(5)
  - Para 25(6)
  - Para 25(7)
  - Para 25(8)
  - Para 25(9)
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - topics/individual-cdd-documents-and-aadhaar.md
  - topics/non-face-to-face-edd.md
  - topics/vcip-scope-and-infrastructure.md
  - topics/periodic-kyc-updation.md
updated: 2026-12-21
---

# Aadhaar OTP Non-Face-to-Face Accounts

## Overview

Accounts opened using Aadhaar OTP-based e-KYC in non-face-to-face mode are subject to strict risk-mitigating conditions, transaction/balance caps, a one-year full-identification deadline, and CKYCR tagging rules [Para 25(1), p. 30] [Para 25(3), pp. 30-31] [Para 25(6), p. 31] [Para 25(8), p. 31].

## Key Provisions

### Consent, Mobile Controls & Financial Limits

- **Specific consent:** The customer must give specific consent for authentication through OTP [Para 25(1), p. 30].
- **Aadhaar-registered mobile only:** The bank must send transaction alerts, OTPs, etc., only to the customer's mobile number registered with Aadhaar, and must maintain a Board-approved policy detailing a robust due diligence process for requests to change the mobile number in such accounts [Para 25(2), p. 30].
- **Deposit balance cap:** The aggregate balance across all deposit accounts of the customer must not exceed ₹1,00,000; if exceeded, the bank must cease account operations until full CDD under Para 25(6) is completed [Para 25(3), pp. 30-31].
- **Annual deposit credit cap:** The aggregate of all credits in a financial year across all deposit accounts taken together must not exceed ₹2,00,000 [Para 25(4), p. 31].
- **Borrowal account limits:** For borrowal accounts, only term loans may be sanctioned, and the aggregate amount of term loans sanctioned must not exceed ₹60,000 in a year [Para 25(5), p. 31].

### One-Year Conversion Deadline & Non-Compliance Consequences

- **One-year operating limit:** Neither deposit nor borrowal accounts opened using OTP-based e-KYC may operate for more than one year unless the bank completes identification under Para 23 or V-CIP under Paras 26 and 27 [Para 25(6), p. 31]. If Aadhaar details are used under V-CIP, the entire process—including fresh Aadhaar OTP authentication—must be followed [Para 25(6), p. 31].
- **Failure to complete CDD within one year:** If the bank does not complete the required CDD within one year, it must immediately close deposit accounts and disallow any further debits in borrowal accounts [Para 25(7), p. 31].

### Exclusivity Declaration, CKYCR Tagging & Monitoring

- **No-other-RE declaration and CKYCR flag:** The bank must obtain a customer declaration that no other account has been or will be opened using non-face-to-face OTP-based KYC with any other RE, and must clearly indicate when uploading to CKYCR that the account was opened using OTP-based e-KYC; other REs must not open accounts based on such CKYCR records [Para 25(8), p. 31].
- **Strict monitoring and alerts:** The bank must maintain strict monitoring procedures, including systems to generate alerts for any non-compliance or violation of these conditions [Para 25(9), p. 31].

## Data mapping

- `MOBILE_NUMBER`: Transaction alerts and OTPs must be sent exclusively to the Aadhaar-registered mobile number, and changes to the mobile number require Board-approved due diligence [Para 25(2), p. 30].
- `CUSTOMER_CREATION_DATE`: Accounts opened via non-face-to-face Aadhaar OTP e-KYC cannot operate beyond one year from opening without completing full Para 23 or V-CIP identification [Para 25(6), p. 31] [Para 25(7), p. 31].

## Sources

- [Para 25(1), p. 30] — Specific customer consent for OTP authentication (`chunk_0102`).
- [Para 25(2), p. 30] — Aadhaar-registered mobile alerts and Board-approved mobile change policy (`chunk_0103`).
- [Para 25(3), pp. 30-31] — ₹1 lakh aggregate deposit balance cap (`chunk_0104`).
- [Para 25(4), p. 31] — ₹2 lakh annual aggregate deposit credit cap (`chunk_0105`).
- [Para 25(5), p. 31] — Term-loan-only and ₹60,000 annual borrowal cap (`chunk_0106`).
- [Para 25(6), p. 31] — One-year limit before mandatory Para 23 or V-CIP identification (`chunk_0107`).
- [Para 25(7), p. 31] — Immediate deposit closure or borrowal debit freeze after one year (`chunk_0108`).
- [Para 25(8), p. 31] — Customer declaration and CKYCR OTP-eKYC tagging (`chunk_0109`).
- [Para 25(9), p. 31] — Strict monitoring and violation alert systems (`chunk_0110`).
