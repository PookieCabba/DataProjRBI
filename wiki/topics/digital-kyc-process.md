---
title: Digital KYC Process
type: topic
summary: End-to-end Digital KYC workflow covering authenticated bank apps, watermarked live customer and OVD photography, QR auto-population, customer and officer OTP signatures, CAF verification, and Business Correspondent support.
sources:
  - Para 24(1)
  - Para 24(2)
  - Para 24(3)
  - Para 24(4)
  - Para 24(5)
  - Para 24(6)
  - Para 24(7)
  - Para 24(8)
  - Para 24(9)
  - Para 24(10)
  - Para 24(11)
  - Para 24(12)
  - Para 24(13)
  - Para 24(14)
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - topics/individual-cdd-documents-and-aadhaar.md
  - topics/vcip-procedure-and-controls.md
  - topics/customer-identification-procedure.md
updated: 2026-12-21
---

# Digital KYC Process

## Overview

Paragraph 24 defines the authenticated in-person Digital KYC process that commercial banks must operate through a bank-developed application when verifying physical OVDs or non-offline Aadhaar proofs [Para 24(1), p. 28] [Para 24(3), p. 28] [Para 24(6), p. 29].

## Key Provisions

### Application Access & In-Person Presence

- **Authenticated application:** The bank must develop a Digital KYC application, deploy it at customer touch points, and undertake the Digital KYC process only through this authenticated application [Para 24(1), p. 28].
- **Access control:** Access must be restricted to authorised officials using a bank-provided login-id and password, Live OTP, or Time OTP mechanism [Para 24(2), p. 28].
- **Physical presence and original OVD:** The customer must visit the authorised official's location (or vice-versa) with the original OVD in their possession [Para 24(3), p. 28].
- **Use of Business Correspondents:** The bank may use the services of a Business Correspondent (BC) for the Digital KYC process [Para 24(14), p. 30].

### Live Photograph & Document Capture

- **Watermarked live customer photo:** The authorised officer must capture a live photograph of the customer and embed it in the Customer Application Form (CAF) with a readable watermark showing the CAF number, GPS coordinates, authorised official's name, bank-assigned unique employee code, date (`DD:MM:YYYY`), and timestamp (`HH:MM:SS`) [Para 24(4), p. 28].
- **Live-only capture rules:** The application must capture only a live photograph (never a printed or videographed photo), against a white background, with no other person in the frame [Para 24(5), p. 29].
- **Original document capture:** The authorised officer must capture a live photograph of the original OVD (or non-offline Aadhaar proof) placed horizontally, taken vertically from above with no device skew or tilt, applying the same readable watermark [Para 24(6), p. 29]. Both customer and document photos must be taken in proper light so they are clearly readable and identifiable [Para 24(7), p. 29].

### CAF Population, OTP Signatures & Activation

- **CAF data entry and QR auto-population:** The authorised officer fills all CAF entries per the customer's documents; where a QR code is available (such as on physical Aadhaar or e-Aadhaar downloaded from UIDAI), details such as name, gender, date of birth, and address may be auto-populated by scanning the QR code [Para 24(8), p. 29].
- **Customer OTP signature:** An OTP containing the text `'Please verify the details filled in form before sharing OTP'` is sent to the customer's own mobile number and treated as the customer's signature on the CAF upon validation [Para 24(9), p. 29]. If the customer lacks their own mobile number, a family member's, relative's, or known person's mobile number may be used and clearly noted in the CAF, but the authorised officer's registered mobile number must never be used (and the bank must verify this) [Para 24(9), p. 29].
- **Authorised officer declaration:** The authorised officer provides a declaration confirming capture of live customer and original document photos, verified by OTP to the officer's bank-registered mobile number (serving as signature) along with the officer's live photograph [Para 24(10), pp. 29-30].
- **Activation request and reference ID:** The application submits the activation request to the bank's activation officer and generates a transaction-id/reference-id, which the authorised officer must communicate to the customer for future reference [Para 24(11), p. 30].
- **Verification and signed CAF upload:** The authorised officer must verify that (i) document picture details match CAF entries, (ii) the live customer photo matches the document photo, and (iii) all mandatory CAF details are properly filled [Para 24(12), p. 30]. Upon successful verification, the authorised officer digitally signs the CAF, prints it, obtains the customer's signature or thumb-impression at the appropriate place, scans and uploads it to the system, and may return the original hard copy to the customer [Para 24(13), p. 30].

## Data mapping

- `CUSTOMER_NAME`, `CUST_GENDER`, `DOB_DOI`: Name, gender, and date of birth may be auto-populated into the CAF by scanning the QR code on physical Aadhaar or UIDAI-downloaded e-Aadhaar [Para 24(8), p. 29].
- `MOBILE_NUMBER`: The customer's own mobile number is used for OTP validation as the customer's CAF signature (with documented family/relative/known-person fallback if the customer has no mobile, and strict prohibition against using the authorised officer's registered mobile number) [Para 24(9), p. 29].

## Sources

- [Para 24(1), p. 28] — Authenticated Digital KYC application at touch points (`chunk_0088`).
- [Para 24(2), p. 28] — Access control via login/password or Live/Time OTP (`chunk_0089`).
- [Para 24(3), p. 28] — Physical meeting with original OVD (`chunk_0090`).
- [Para 24(4), p. 28] — Live customer photo and CAF watermark metadata (`chunk_0091`).
- [Para 24(5), p. 29] — Live-only photo, white background, single person in frame (`chunk_0092`).
- [Para 24(6), p. 29] — Vertical capture of horizontal original OVD with watermark (`chunk_0093`).
- [Para 24(7), p. 29] — Proper lighting for readability and identification (`chunk_0094`).
- [Para 24(8), p. 29] — CAF filling and QR code auto-population (`chunk_0095`).
- [Para 24(9), p. 29] — Customer OTP signature and mobile-number safeguards (`chunk_0096`).
- [Para 24(10), pp. 29-30] — Authorised officer declaration, OTP, and live photo (`chunk_0097`).
- [Para 24(11), p. 30] — Activation request submission and reference-id intimation (`chunk_0098`).
- [Para 24(12), p. 30] — Officer verification checklist on CAF and photos (`chunk_0099`).
- [Para 24(13), p. 30] — Digital signature, printed customer signature/thumb-impression, scan and upload (`chunk_0100`).
- [Para 24(14), p. 30] — Optional use of Business Correspondents (`chunk_0101`).
