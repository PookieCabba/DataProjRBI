---
title: Identification of Beneficial Owner
type: topic
summary: Obligations to identify and verify beneficial owners of legal persons under Rule 9(3) of the PML Rules, listed-entity exemptions, and intermediary/principal verification for trust, nominee, and fiduciary accounts.
sources:
  - Para 38
related:
  - data/definitions.md
  - sources/chapter-vi-customer-due-diligence-cdd-procedure.md
  - topics/legal-entities-cdd.md
  - topics/peps-and-professional-intermediaries-edd.md
  - topics/periodic-kyc-updation.md
updated: 2026-12-21
---

# Identification of Beneficial Owner

## Overview

When opening an account for a legal person who is not a natural person, a commercial bank must identify the beneficial owner(s) and take all reasonable steps under Rule 9(3) of the PML Rules to verify their identity [Para 38, pp. 40-41].

## Key Provisions

- **General beneficial owner verification:** For every legal person (non-natural person) opening an account, the bank must identify the beneficial owner(s) and take all reasonable steps under sub-rule (3) of Rule 9 of the Rules to verify their identity [Para 38, pp. 40-41].
- **Trust, nominee, and fiduciary accounts:** The bank must determine whether the customer is acting on behalf of another person as trustee, nominee, or any other intermediary [Para 38, pp. 40-41]. Where so, the bank must obtain satisfactory evidence of the identity of both the intermediaries and the persons on whose behalf they are acting, as well as details of the nature of the trust or other arrangements in place [Para 38, pp. 40-41].

## Conditions & Exceptions

- **Listed-entity exemption:** It is not necessary to identify and verify the identity of any shareholder or beneficial owner where the customer or the owner of the controlling interest is: (i) an entity listed on a stock exchange in India, (ii) an entity resident in jurisdictions notified by the Central Government and listed on stock exchanges in such jurisdictions, or (iii) a subsidiary of such listed entities [Para 38, pp. 40-41].

## Data mapping

- `CUST_GENDER`: Applies to legal persons who are not natural persons (`CUST_GENDER = 'O'`) [Para 38, pp. 40-41].

## Sources

- [Para 38, pp. 40-41] — Chapter VI Section D – Identification of Beneficial Owner (`chunk_0159`).
