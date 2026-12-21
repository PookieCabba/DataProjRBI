---
title: V-CIP Scope, Infrastructure, and Record Management
type: topic
summary: Permitted V-CIP use cases, minimum cybersecurity/hosting/encryption/liveness/geo-tagging/testing standards, forged-identity reporting, and India-only V-CIP data and activity-log retention rules.
sources:
  - Para 26
  - Para 27(1)(i)
  - Para 27(1)(ii)
  - Para 27(1)(iii)
  - Para 27(1)(iv)
  - Para 27(1)(v)
  - Para 27(1)(vi)
  - Para 27(1)(vii)
  - Para 27(1)(viii)
  - Para 27(1)(ix)
  - Para 27(3)
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - topics/vcip-procedure-and-controls.md
  - topics/aadhaar-otp-non-face-to-face-accounts.md
  - topics/individual-cdd-documents-and-aadhaar.md
  - topics/periodic-kyc-updation.md
updated: 2026-12-21
---

# V-CIP Scope, Infrastructure, and Record Management

## Overview

Commercial banks may use Video-based Customer Identification Process (V-CIP) for specified onboarding, conversion, and periodic updation use cases, subject to strict minimum infrastructure, cybersecurity, testing, and India-only record storage standards [Para 26, pp. 31-32] [Para 27(1)(i), p. 32] [Para 27(3), p. 35].

## Key Provisions

### Permitted V-CIP Use Cases

A bank may undertake V-CIP to carry out [Para 26, pp. 31-32]:

1. **New customer onboarding CDD:** For individual customers, proprietors of proprietorship firms (provided the bank also obtains equivalent e-documents of activity proofs under Paras 31 and 32), and authorised signatories and Beneficial Owners (BOs) of Legal Entity (LE) customers [Para 26, pp. 31-32].
2. **Conversion of OTP e-KYC accounts:** Conversion of existing non-face-to-face Aadhaar OTP e-KYC accounts opened under Para 25 [Para 26, pp. 31-32].
3. **Updation / Periodic updation of KYC:** For eligible customers [Para 26, pp. 31-32].

### V-CIP Infrastructure & Security Standards

- **Cybersecurity, hosting, and cloud data ownership:** Banks must comply with RBI minimum baseline cyber security and IT risk guidelines, house infrastructure on their own premises with connections originating from their own secured network domain, and follow RBI outsourcing guidelines [Para 27(1)(i), p. 32]. In cloud deployments, data ownership rests solely with the bank, all data including video recordings must transfer immediately to exclusively owned/leased bank servers upon completion, and no data may be retained by the cloud or third-party technology provider [Para 27(1)(i), p. 32].
- **Encryption and consent:** End-to-end encryption between customer device and hosting point is mandatory, and customer consent must be recorded in an auditable, alteration-proof manner [Para 27(1)(ii), p. 32].
- **IP restrictions and geo-tagging:** The application must block connections from IP addresses outside India or spoofed IPs [Para 27(1)(iii), p. 32], and video recordings must contain live GPS coordinates (geo-tagging), date/timestamp, and video quality adequate for identification beyond doubt [Para 27(1)(iv), p. 32].
- **Liveness, face matching, and AI:** The application must include high-accuracy face liveness/spoof detection and face matching (while ultimate identification responsibility remains with the bank); specific facial gestures (blinking, smiling, frowning) are not mandatory for liveness checks, and special needs of customers must be accommodated [Para 27(1)(v), pp. 32-33]. Appropriate AI technology may be used to strengthen V-CIP [Para 27(1)(vi), p. 33].
- **Forged identity updates and cyber reporting:** Banks must regularly update V-CIP software and workflows based on detected, attempted, or near-miss forged identity cases, and report any detected forged identity through V-CIP as a cyber event under extant regulatory guidelines [Para 27(1)(vii), p. 33].
- **CERT-In security audits and functional testing:** V-CIP infrastructure must undergo Vulnerability Assessment, Penetration Testing, and Security Audit by CERT-In empanelled auditors before rollout and periodically thereafter, with all critical gaps mitigated prior to rollout [Para 27(1)(viii), p. 33]. Application software and relevant APIs/webservices must also undergo functional, performance, and maintenance testing before live use and periodically, closing all critical gaps first [Para 27(1)(ix), p. 33].

### V-CIP Records & Data Management

- **India storage and searchability:** Entire V-CIP data and video recordings must be stored safely and securely in systems located in India, bearing date and time stamps for easy historical search, and complying with extant record management instructions [Para 27(3), p. 35].
- **Activity logs:** Banks must preserve the activity log along with the credentials of the official performing the V-CIP [Para 27(3), p. 35].

## Sources

- [Para 26, pp. 31-32] — Permitted V-CIP use cases (`chunk_0111`).
- [Para 27(1)(i), p. 32] — Cybersecurity compliance, premises hosting, and cloud data transfer (`chunk_0112`).
- [Para 27(1)(ii), p. 32] — End-to-end encryption and auditable consent (`chunk_0113`).
- [Para 27(1)(iii), p. 32] — Blocking foreign and spoofed IP addresses (`chunk_0114`).
- [Para 27(1)(iv), p. 32] — Live GPS geo-tagging, timestamps, and video quality (`chunk_0115`).
- [Para 27(1)(v), pp. 32-33] — Face liveness/matching and special-needs accommodation (`chunk_0116`).
- [Para 27(1)(vi), p. 33] — Optional AI technology for V-CIP robustness (`chunk_0117`).
- [Para 27(1)(vii), p. 33] — Workflow updates and cyber-event reporting for forged identities (`chunk_0118`).
- [Para 27(1)(viii), p. 33] — CERT-In VAPT and security audits (`chunk_0119`).
- [Para 27(1)(ix), p. 33] — Functional, performance, and maintenance testing of apps/APIs (`chunk_0120`).
- [Para 27(3), p. 35] — India-only data storage, timestamped video retention, and activity logs (`chunk_0137`).
