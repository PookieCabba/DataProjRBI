---
title: Individual CDD Documents, Aadhaar, and Inter-Branch Validity
type: topic
summary: Core CDD documents required from individuals (Aadhaar, OVD, CKYCR KYC Identifier, PAN/Form 60), verification modes, Aadhaar redaction and voluntary status, infirmity exception handling, and inter-branch KYC transfer validity.
sources:
  - Para 23(1)
  - Para 23(2)
  - Para 23(3)
  - Para 23(4)
  - Para 23(5)
  - Para 23(6)(i)
  - Para 23(6)(ii)
  - Para 23(6)(iii)
  - Para 23(6)(iv)
  - Para 23(6)(v)
  - Para 29
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - topics/digital-kyc-process.md
  - topics/aadhaar-otp-non-face-to-face-accounts.md
  - topics/vcip-scope-and-infrastructure.md
  - topics/small-accounts.md
  - topics/ucic-level-cdd-and-verification.md
  - topics/periodic-kyc-updation.md
  - topics/existing-customer-pan-or-form-60.md
updated: 2026-12-21
---

# Individual CDD Documents, Aadhaar, and Inter-Branch Validity

## Overview

When establishing an account-based relationship with an individual—or dealing with an individual who is a beneficial owner, authorised signatory, or power of attorney holder of a legal entity—a commercial bank must obtain specified identity, address, and tax documents and verify them according to the submission channel [Para 23(1), p. 26] [Para 23(5), p. 26] [Para 23(6)(i), p. 26]. Completed full KYC verification at one branch or office remains valid when transferring the account to another branch or office of the same bank [Para 29, p. 37].

## Key Provisions

### Documents Required from Individuals

The bank must obtain one of the following identification options [Para 23(1), p. 26] [Para 23(2), p. 26] [Para 23(3), p. 26] [Para 23(4), p. 26]:

- **Aadhaar number:** Where the individual wishes to receive a benefit or subsidy under a scheme notified under Section 7 of the Aadhaar Act, 2016, or voluntarily submits Aadhaar to a bank or RE notified under the first proviso to Section 11A(1) of the PML Act [Para 23(1), p. 26].
- **Proof of possession of Aadhaar (offline verifiable):** Where the bank can carry out offline verification [Para 23(2), p. 26].
- **OVD or non-offline Aadhaar proof:** Proof of possession of Aadhaar where offline verification cannot be carried out, or any Officially Valid Document (OVD) or its equivalent e-document containing identity and address details [Para 23(3), p. 26].
- **KYC Identifier:** The KYC Identifier with explicit consent to download records from CKYCR [Para 23(4), p. 26].

In addition, the bank must obtain [Para 23(5), p. 26] [Para 23(6)(i), p. 26]:

- **PAN or Form No. 60:** PAN, its equivalent e-document, or Form No. 60 under the Income-tax Rules, 1962 [Para 23(5), p. 26].
- **Other supporting documents:** Such other documents (or equivalent e-documents), including regarding the nature of business and financial status of the customer, as the bank may require [Para 23(6)(i), p. 26].

### Verification Rules by Submission Type

- **Aadhaar e-KYC authentication:** Where an Aadhaar number is submitted under Para 23(1), the bank must authenticate it using UIDAI's e-KYC authentication facility; if the customer wants to provide a current address different from the Central Identities Data Repository address, they may submit a self-declaration [Para 23(6)(i), p. 26]. A bank official, business correspondent, or business facilitator may perform biometric-based e-KYC authentication, including Aadhaar Face Authentication [Para 23(6)(v), pp. 27-28].
- **Offline verification:** Where proof of possession of Aadhaar is submitted under Para 23(2), the bank must carry out offline verification [Para 23(6)(ii), p. 27].
- **Equivalent e-document of OVD:** The bank must verify the digital signature under the Information Technology Act, 2000 and take a live photo as specified under Para 24 [Para 23(6)(iii), p. 27].
- **Physical OVD or non-offline Aadhaar proof:** The bank must verify via Digital KYC under Para 24 [Para 23(6)(iv), p. 27], or—for a period not beyond the date notified by the Government for a class of REs—obtain a certified copy of the proof of possession of Aadhaar or OVD and a recent photograph where no equivalent e-document is submitted [Para 23(6)(v), pp. 27-28].
- **CKYCR retrieval:** Where a KYC Identifier is submitted under Para 23(4), the bank must retrieve KYC records online from CKYCR in accordance with Para 65 [Para 23(6)(v), pp. 27-28].

### Aadhaar Privacy, Voluntary Status & Inter-Branch Validity

- **Voluntary except Section 7 schemes:** Aadhaar number is not mandatory for KYC; it must be provided only when the customer wishes to receive a benefit or subsidy under a scheme notified under Section 7 of the Aadhaar Act, 2016, and may otherwise be provided voluntarily [Para 23(6)(v), pp. 27-28]. All use of Aadhaar must comply with the Aadhaar Act, 2016 and its regulations [Para 23(6)(v), pp. 27-28].
- **Redaction/blackout:** Where a customer submits proof of possession of Aadhaar containing the Aadhaar number and e-KYC authentication under Para 23(6)(i) is not required, the bank must ensure the customer redacts or blacks out the Aadhaar number [Para 23(6)(v), pp. 27-28].
- **Inter-branch transfer validity:** KYC verification done by one branch/office of the bank is valid for transferring the account to any other branch/office of the same bank, provided full KYC verification has already been completed and the account is not due for periodic updation [Para 29, p. 37].

## Conditions & Exceptions

- **Exception handling for Section 7 subsidy/benefit recipients:** If the bank cannot perform e-KYC authentication for an individual seeking a Section 7 benefit or subsidy due to injury, illness, or infirmity on account of old age or otherwise, the bank must—apart from obtaining the Aadhaar number—identify the customer preferably via offline verification or alternatively via a certified copy of another OVD or its equivalent e-document [Para 23(6)(v), pp. 27-28].
- **Audit and centralised exception database:** Such exception CDD must invariably be carried out by a bank official, included in concurrent audit (as mandated in Paras 12 and 13), recorded in a centralised exception database (capturing grounds for exception, customer details, authorising designated official's name, and additional details), and subjected to periodic internal audit/inspection and supervisory review [Para 23(6)(v), pp. 27-28].

## Data mapping

- `LAST_KYC_UPDATE_DATE`: Inter-branch transfer without re-KYC requires that full KYC has been completed and the account is not due for periodic updation [Para 29, p. 37].

## Sources

- [Para 23(1), p. 26] — Aadhaar number submission for Section 7 benefits or voluntary use (`chunk_0078`).
- [Para 23(2), p. 26] — Proof of possession of Aadhaar for offline verification (`chunk_0079`).
- [Para 23(3), p. 26] — Non-offline Aadhaar proof or OVD / equivalent e-document (`chunk_0080`).
- [Para 23(4), p. 26] — KYC Identifier with explicit consent for CKYCR download (`chunk_0081`).
- [Para 23(5), p. 26] — PAN, equivalent e-document, or Form No. 60 (`chunk_0082`).
- [Para 23(6)(i), p. 26] — Additional business/financial documents and UIDAI e-KYC authentication with address self-declaration (`chunk_0083`).
- [Para 23(6)(ii), p. 27] — Offline verification requirement (`chunk_0084`).
- [Para 23(6)(iii), p. 27] — Digital signature verification and live photo for equivalent e-documents (`chunk_0085`).
- [Para 23(6)(iv), p. 27] — Digital KYC verification for OVD / non-offline Aadhaar proof (`chunk_0086`).
- [Para 23(6)(v), pp. 27-28] — CKYCR retrieval, certified copy transitional option, infirmity exception handling, and Aadhaar Explanations 1–4 (`chunk_0087`).
- [Para 29, p. 37] — Validity of completed KYC verification across branches/offices of the same bank (`chunk_0150`).
