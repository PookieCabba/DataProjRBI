---
title: CDD Measures for Legal Entities
type: topic
summary: Certified document and equivalent e-document requirements for opening accounts of companies, partnership firms, trusts, unincorporated associations/bodies of individuals, and other juridical persons.
sources:
  - Para 33
  - Para 34
  - Para 35
  - Para 36
  - Para 37
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - topics/beneficial-owner-identification.md
  - topics/individual-cdd-documents-and-aadhaar.md
  - topics/sole-proprietary-firms-cdd.md
  - topics/periodic-kyc-updation.md
updated: 2026-12-21
---

# CDD Measures for Legal Entities

## Overview

Chapter VI Section C specifies the certified copies (or equivalent e-documents) that a commercial bank must obtain when opening accounts for companies, partnership firms, trusts, unincorporated associations or bodies of individuals, and other juridical persons [Para 33, p. 38] [Para 34, pp. 38-39] [Para 35, p. 39] [Para 36, pp. 39-40] [Para 37, p. 40].

## Key Provisions

- **Companies:** Obtain certified copies (or equivalent e-documents) of: (1) Certificate of incorporation, (2) Memorandum and Articles of Association, (3) PAN of the company, (4) Board of Directors resolution and power of attorney granted to managers/officers/employees to transact, (5) Para 23 documents for beneficial owners and managers/officers/employees holding an attorney to transact, (6) names of relevant persons holding a senior management position, and (7) registered office address and principal place of business if different [Para 33, p. 38].
- **Partnership firms:** Obtain certified copies (or equivalent e-documents) of: (1) Registration certificate, (2) Partnership deed, (3) PAN of the partnership firm, (4) Para 23 documents for beneficial owners and managers/officers/employees holding an attorney to transact, (5) names of all partners, and (6) registered office address and principal place of business if different [Para 34, pp. 38-39].
- **Trusts:** Obtain certified copies (or equivalent e-documents) of: (1) Registration certificate, (2) Trust deed, (3) PAN or Form No. 60 of the trust, (4) Para 23 documents for beneficial owners and managers/officers/employees holding an attorney to transact, (5) names of beneficiaries, trustees, settlor, protector (if any), and authors of the trust, (6) registered office address of the trust, and (7) list of trustees and Para 23 documents for those discharging the role of trustee and authorised to transact [Para 35, p. 39].
- **Unincorporated associations or bodies of individuals:** Obtain certified copies (or equivalent e-documents) of: (1) Resolution of the managing body, (2) PAN or Form No. 60 of the association/body, (3) Power of attorney to transact, (4) Para 23 documents for beneficial owners and managers/officers/employees holding an attorney to transact, and (5) information required by the bank to collectively establish legal existence [Para 36, pp. 39-40]. Unregistered trusts and partnership firms are included under `'unincorporated association'`, and `'body of individuals'` includes societies [Para 36, pp. 39-40].
- **Other juridical persons (e.g. societies, universities, village panchayats):** Obtain and verify certified copies (or equivalent e-documents) of: (1) document showing the name of the person authorised to act on behalf of the entity, (2) Para 23 documents of the person holding an attorney to transact, and (3) documents required to establish the legal existence of the entity/juridical person [Para 37, p. 40]. For trusts, the bank must ensure trustees disclose their status at commencement of an account-based relationship or when carrying out transactions under Para 21(2), (5), and (6) [Para 37, p. 40].

## Data mapping

- `CUST_GENDER`: Non-individual legal entities (companies, partnerships, trusts, unincorporated associations, and other juridical persons) are represented with `CUST_GENDER = 'O'` [Para 33, p. 38] [Para 34, pp. 38-39] [Para 35, p. 39] [Para 36, pp. 39-40] [Para 37, p. 40].
- `DOB_DOI`: For non-individual legal entities, stores the Date of Incorporation / registration corresponding to the Certificate of Incorporation or registration certificate obtained during CDD [Para 33, p. 38] [Para 34, pp. 38-39] [Para 35, p. 39].

## Sources

- [Para 33, p. 38] — CDD documents for companies (`chunk_0154`).
- [Para 34, pp. 38-39] — CDD documents for partnership firms (`chunk_0155`).
- [Para 35, p. 39] — CDD documents for trusts (`chunk_0156`).
- [Para 36, pp. 39-40] — CDD documents for unincorporated associations and bodies of individuals (`chunk_0157`).
- [Para 37, p. 40] — CDD documents for other juridical persons and trustee status disclosure (`chunk_0158`).
