# Rules Mode Comparison Report

- **Generated:** 2026-12-22 05:55 UTC
- **Modes:** `rag`, `wiki`
- **Questions planned:** 42
- **Live LLM calls:** 81 | **Cache hits:** 3

## Summary by Mode

| Mode | Questions | Avg Recall | Avg Precision | Unanswerable Pass | Avg Prompt Tokens | P50 Latency (ms) | LLM Calls (live / cache) | Invalid Cites Dropped |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `rag` | 42 | 74.8% | 81.6% | 2/2 (100.0%) | 2118.6 | 15913.4 | 42 (42 / 0) | 7 |
| `wiki` | 42 | 74.0% | 77.0% | 2/2 (100.0%) | 2277.5 | 16919.8 | 42 (39 / 3) | 6 |

## Per-Question Comparison

| ID | Question | Ans | Expected Paras | Normalised Expected | rag Recall | rag Prec | rag Cov | rag Tok | wiki Recall | wiki Prec | wiki Cov | wiki Tok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | What are the periodic KYC updation intervals for high, medium, and ... | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2079 | 1.00 | 1.00 | full | 2035 |
| 2 | What is the minimum transaction threshold that triggers Customer Du... | Y | 5(2)(v), 21(2), 21(5) | 5(2)(v), 21 | 0.50 | 0.50 | full | 2166 | 0.50 | 1.00 | full | 2159 |
| 3 | How long must a bank preserve customer identification and transacti... | Y | 50(1), 50(2) | 50(1), 50(2) | 0.50 | 1.00 | full | 2047 | 1.00 | 1.00 | full | 2176 |
| 4 | Are accounts opened via non-face-to-face Aadhaar OTP e-KYC allowed ... | Y | 25(6), 25(7) | 25(6), 25(7) | 0.50 | 1.00 | full | 2055 | 1.00 | 1.00 | full | 2563 |
| 5 | Within how many days must a bank upload a new customer's KYC record... | Y | 65(2) | 65(2) | 1.00 | 1.00 | full | 2182 | 1.00 | 1.00 | full | 2453 |
| 6 | What ownership thresholds define a Beneficial Owner for a company v... | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2151 | 0.00 | 0.00 | none | 2356 |
| 7 | What happens when an account was opened for a minor and the custome... | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 2212 | 1.00 | 1.00 | full | 2121 |
| 8 | How many advance intimations and post-due-date reminders must a ban... | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2310 | 1.00 | 1.00 | full | 2298 |
| 9 | What are the balance and credit caps on a Small Account? | Y | 28(1), 28(2), 28(3), 28 | 28(1), 28(2), 28(3), 28 | 0.00 | 0.00 | none | 2209 | 0.75 | 1.00 | full | 2540 |
| 10 | Can banks debit-freeze a customer's account merely because it filed... | Y | 54, 68(2), 68(3) | 54, 68(2), 68(3) | 0.67 | 1.00 | full | 2199 | 0.33 | 1.00 | full | 2162 |
| 11 | If a customer opens an account in Chennai using a passport showing ... | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 1.00 | 1.00 | full | 1864 | 0.50 | 0.50 | partial | 2290 |
| 12 | Under what conditions can a bank rely on CKYCR records instead of r... | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2191 | 0.00 | 0.00 | none | 2414 |
| 13 | How do the rules treat non-face-to-face onboarding via V-CIP versus... | Y | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 0.50 | 1.00 | full | 2070 | 0.83 | 1.00 | full | 2377 |
| 14 | What exact monetary fine (in rupees) does RBI impose on a bank per ... | N | — | — | N/A | N/A | none | 2120 | N/A | N/A | none | 2180 |
| 15 | Does the document specify a minimum CIBIL credit score required to ... | N | — | — | N/A | N/A | none | 2190 | N/A | N/A | none | 2411 |
| 16 | How often do banks need to do re-KYC for high, medium, and low risk... | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2152 | 1.00 | 1.00 | full | 2301 |
| 17 | What's the rupee limit where a walk-in customer needs full CDD? | Y | 21(5) | 21 | 1.00 | 1.00 | full | 2152 | 1.00 | 1.00 | full | 1742 |
| 18 | How many years must a bank keep customer ID and transaction records? | Y | 50(1) | 50(1) | 1.00 | 0.50 | full | 1979 | 1.00 | 0.50 | full | 2235 |
| 19 | What's the deadline for uploading a new customer's KYC data to CKYCR? | Y | 65(2) | 65(2) | 1.00 | 1.00 | full | 2283 | 1.00 | 1.00 | full | 2312 |
| 20 | What % ownership makes someone a BO in a company vs an unincorporat... | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2076 | 0.00 | 0.00 | none | 2247 |
| 21 | What KYC steps are needed when a minor account holder turns 18? | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 2235 | 1.00 | 1.00 | full | 2268 |
| 22 | How many notices before and reminders after the re-KYC due date mus... | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2113 | 1.00 | 1.00 | full | 2152 |
| 23 | What are the balance, annual credit, and monthly withdrawal caps on... | Y | 28 | 28 | 0.00 | 0.00 | none | 2263 | 1.00 | 1.00 | full | 2665 |
| 24 | Can a bank freeze an account just for filing an STR, or when can it... | Y | 54, 68(2) | 54, 68(2) | 1.00 | 0.50 | full | 2026 | 1.00 | 0.50 | full | 2126 |
| 25 | How long do customers have to submit an updated OVD at onboarding v... | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 1.00 | 1.00 | full | 2109 | 0.50 | 1.00 | partial | 2355 |
| 26 | When can a bank download CKYCR records instead of collecting fresh ... | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2244 | 0.50 | 1.00 | full | 2409 |
| 27 | How is V-CIP treated compared to non-V-CIP non-face-to-face onboard... | Y | 5(2)(xvi), 44(1) | 5(2)(xvi), 44(1) | 1.00 | 0.50 | full | 2177 | 0.50 | 0.17 | full | 2374 |
| 28 | periodic KYC updation intervals | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2298 | 1.00 | 1.00 | full | 2158 |
| 29 | walk-in customer CDD threshold | Y | 5(2)(v), 21(2), 21(5) | 5(2)(v), 21 | 0.00 | 0.00 | none | 2059 | 0.50 | 1.00 | full | 2322 |
| 30 | record retention period | Y | 50(1), 50(2) | 50(1), 50(2) | 0.50 | 0.33 | full | 1958 | 1.00 | 0.40 | full | 2402 |
| 31 | Aadhaar OTP e-KYC 1 year limit | Y | 25(6), 25(7) | 25(6), 25(7) | 0.50 | 1.00 | full | 2174 | 1.00 | 1.00 | full | 2612 |
| 32 | CKYCR upload deadline | Y | 65(2) | 65(2) | 1.00 | 1.00 | full | 2162 | 1.00 | 1.00 | full | 2621 |
| 33 | beneficial owner threshold | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 1932 | 0.00 | 0.00 | none | 1714 |
| 34 | minor turning major KYC | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 1488 | 1.00 | 1.00 | full | 2200 |
| 35 | periodic KYC advance notices and reminders | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2299 | 1.00 | 1.00 | full | 2302 |
| 36 | small account limits | Y | 28(1), 28(2), 28(3), 28 | 28(1), 28(2), 28(3), 28 | 0.25 | 1.00 | full | 2097 | 1.00 | 1.00 | full | 2356 |
| 37 | STR filing account freeze | Y | 54, 68(2), 68(3) | 54, 68(2), 68(3) | 0.33 | 0.25 | full | 2190 | 0.33 | 1.00 | full | 2147 |
| 38 | deemed OVD address update timeline | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 0.50 | 1.00 | full | 2044 | 0.00 | 0.00 | none | 2145 |
| 39 | CKYCR reliance and verification responsibility | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2166 | 0.50 | 1.00 | full | 2313 |
| 40 | V-CIP vs non-face-to-face onboarding | Y | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 0.67 | 0.57 | full | 1986 | 0.83 | 0.50 | full | 2445 |
| 41 | re-KYC frequency high medium low risk | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2073 | 1.00 | 1.00 | full | 2174 |
| 42 | debit hold suspicious transaction SOP | Y | 68(2), 68(3) | 68(2), 68(3) | 1.00 | 0.50 | partial | 2200 | 1.00 | 0.22 | full | 2021 |

## Disagreements (Recall Delta >= 0.5)

### Q3 (recall delta: 0.50)

**Question:** How long must a bank preserve customer identification and transaction records?
**Expected Paras:** 50(1), 50(2)
**Normalised Expected Paras:** 50(1), 50(2)

#### Mode `rag` (recall=0.50, precision=1.00, coverage=full)

The bank must preserve customer identification and transaction records for at least five years after the business relationship ends, as stipulated in the Directions [Para 50(2), p. 53].

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** sources/chapter-vii-record-management.md, topics/record-management-and-npo-darpan.md, topics/highly-suspicious-accounts-debit-hold-sop.md)

Banks must retain transaction records (domestic and international) for at least five years from the date of the transaction, and must preserve customer identification and address records for at least five years after the business relationship has ended.

### Q4 (recall delta: 0.50)

**Question:** Are accounts opened via non-face-to-face Aadhaar OTP e-KYC allowed to operate indefinitely without full KYC?
**Expected Paras:** 25(6), 25(7)
**Normalised Expected Paras:** 25(6), 25(7)

#### Mode `rag` (recall=0.50, precision=1.00, coverage=full)

No. The Directions state that such accounts shall not be allowed to operate for more than one year unless the bank carries out identification as per paragraph 23 or as per paragraphs 26 and 27 (V‑CIP) and follows the full process, including fresh Aadhaar OTP authentication [Para 25(6), p. 31].

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** topics/aadhaar-otp-non-face-to-face-accounts.md, topics/periodic-kyc-updation.md, topics/non-face-to-face-edd.md)

No. Accounts opened using Aadhaar OTP‑based e‑KYC in non‑face‑to‑face mode may operate for at most one year; they must be fully identified under Para 23 or undergo V‑CIP identification within that period, otherwise the bank must close deposit accounts and freeze borrowal debits.

### Q6 (recall delta: 1.00)

**Question:** What ownership thresholds define a Beneficial Owner for a company versus an unincorporated association?
**Expected Paras:** 5(1)(iv)
**Normalised Expected Paras:** 5(1)(iv)

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

For a company, a Beneficial Owner is a natural person who has ownership of or entitlement to more than 10 percent of the shares or capital or profits of the company. For an unincorporated association or body of individuals, a Beneficial Owner is a natural person who has ownership of or entitlement to more than 15 percent of the property or capital or profits of the association or body of individuals [Para 5(1)(iv), p. 5-6].

#### Mode `wiki` (recall=0.00, precision=0.00, coverage=none | **Wiki pages:** topics/beneficial-owner-identification.md, topics/simplified-due-diligence-shgs-foreign-students-fpis.md, topics/legal-entities-cdd.md, data/definitions.md)

The provided pages do not specify ownership thresholds that define a Beneficial Owner for a company versus an unincorporated association.

### Q9 (recall delta: 0.75)

**Question:** What are the balance and credit caps on a Small Account?
**Expected Paras:** 28(1), 28(2), 28(3), 28
**Normalised Expected Paras:** 28(1), 28(2), 28(3), 28

#### Mode `rag` (recall=0.00, precision=0.00, coverage=none)

No clause in the Directions defines 'balance and credit caps on a Small Account' itself. Nearest definitions:
- Para 28(3) (p. 36): A. CDD Procedure in case of Individuals — (3) the balance at any point of time does not exceed ₹50,000. Provided that the bank shall not consider this limit on balance when making deposits through Government grants, welfare benefits and payment against procurements.
- Para 28(4)(iv) (p. 36): A. CDD Procedure in case of Individuals — (iv) The bank shall ensure that the stipulated monthly and annual limits on aggregate of transactions and balance requirements in such accounts are not breached, before it allows a transaction to take place.
- Para 28(4)(ix) (p. 37): A. CDD Procedure in case of Individuals — (ix) The bank shall not allow foreign remittance to be credited into the account unless it fully establishes the identity of the customer as per paragraph 23 or paragraphs 26 and 27. Provided that if the bank renders any account ineligible for bei...

#### Mode `wiki` (recall=0.75, precision=1.00, coverage=full | **Wiki pages:** topics/small-accounts.md, topics/aadhaar-otp-non-face-to-face-accounts.md, sources/chapter-vii-record-management.md, data/definitions.md)

The balance cap for a Small Account is ₹50,000 (with an exception for deposits from Government grants, welfare benefits, and procurement payments). The annual credit cap is ₹1,00,000.

### Q11 (recall delta: 0.50)

**Question:** If a customer opens an account in Chennai using a passport showing a New Delhi address, and later updates their address during periodic KYC, how do the verification timelines differ?
**Expected Paras:** 5(1)(xiv), 42(3)(ii)
**Normalised Expected Paras:** 5(1)(xiv), 42(3)(ii)

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

The Directions require the customer to submit a current‑address OVD within three months of opening the account with a passport showing a different address, and the bank must verify any later address change within two months.

#### Mode `wiki` (recall=0.50, precision=0.50, coverage=partial | **Wiki pages:** topics/periodic-kyc-due-notices.md, topics/periodic-kyc-updation.md, topics/third-party-cdd-reliance.md)

When the customer updates only the address during periodic KYC, the bank must obtain a self‑declaration of the new address through the customer's registered channels and then verify the declared address through positive confirmation within two months (e.g., via address verification letter, contact point verification, deliverables, etc.) [Para 42(3)(ii), pp. 42-43]. If the customer’s KYC information otherwise remains unchanged, the bank only needs to obtain a self‑declaration without a specified verification timeline [Para 42(3)(i), p. 42].

### Q12 (recall delta: 0.50)

**Question:** Under what conditions can a bank rely on CKYCR records instead of re-verifying identity, and which institution bears responsibility for identity verification?
**Expected Paras:** 23, 65(10)
**Normalised Expected Paras:** 23, 65(10)

#### Mode `rag` (recall=0.50, precision=1.00, coverage=full)

A bank may rely on CKYCR records without re‑verifying identity if the records are current, compliant with the PML Act/Rules, and there is no change in the customer's information, incompleteness, lapsed validity, or a bank‑determined need for further verification; the RE that last uploaded or updated the KYC records in CKYCR bears responsibility for identity verification, while the bank remains responsible for the rest of the CDD procedure. [Para 65(10), p. 62-63]

#### Mode `wiki` (recall=0.00, precision=0.00, coverage=none | **Wiki pages:** topics/ckycr-uploading-and-retrieval.md, topics/third-party-cdd-reliance.md, topics/individual-cdd-documents-and-aadhaar.md)

The Directions do not specify this.

### Q20 (recall delta: 1.00)

**Question:** What % ownership makes someone a BO in a company vs an unincorporated association?
**Expected Paras:** 5(1)(iv)
**Normalised Expected Paras:** 5(1)(iv)

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

A beneficial owner in a company is any natural person with more than 10 % ownership or entitlement to shares, capital or profits, while for an unincorporated association or body of individuals the threshold is more than 15 % ownership or entitlement to property, capital or profits.

#### Mode `wiki` (recall=0.00, precision=0.00, coverage=none | **Wiki pages:** topics/simplified-due-diligence-shgs-foreign-students-fpis.md, topics/beneficial-owner-identification.md, topics/correspondent-banking-and-wire-transfers.md)

The provided reference pages do not contain information on the percentage ownership threshold that defines a beneficial owner in a company versus an unincorporated association.

### Q23 (recall delta: 1.00)

**Question:** What are the balance, annual credit, and monthly withdrawal caps on a Small Account?
**Expected Paras:** 28
**Normalised Expected Paras:** 28

#### Mode `rag` (recall=0.00, precision=0.00, coverage=none)

No clause in the Directions defines 'balance, annual credit, and monthly withdrawal caps on a Small Account' itself. Nearest definitions:
- Para 28(4)(ix) (p. 37): A. CDD Procedure in case of Individuals — (ix) The bank shall not allow foreign remittance to be credited into the account unless it fully establishes the identity of the customer as per paragraph 23 or paragraphs 26 and 27. Provided that if the bank renders any account ineligible for bei...
- Para 28(4)(iv) (p. 36): A. CDD Procedure in case of Individuals — (iv) The bank shall ensure that the stipulated monthly and annual limits on aggregate of transactions and balance requirements in such accounts are not breached, before it allows a transaction to take place.
- Para 28(3) (p. 36): A. CDD Procedure in case of Individuals — (3) the balance at any point of time does not exceed ₹50,000. Provided that the bank shall not consider this limit on balance when making deposits through Government grants, welfare benefits and payment against procurements.

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** topics/small-accounts.md, topics/periodic-kyc-updation.md, sources/chapter-vii-record-management.md, data/definitions.md)

The balance cap for a Small Account is ₹50,000 (with carve‑outs for government grants, welfare benefits and procurement payments). The annual credit cap is ₹1,00,000. The monthly withdrawal/transfer cap is ₹10,000.

### Q25 (recall delta: 0.50)

**Question:** How long do customers have to submit an updated OVD at onboarding vs positive confirmation during re-KYC address change?
**Expected Paras:** 5(1)(xiv), 42(3)(ii)
**Normalised Expected Paras:** 5(1)(xiv), 42(3)(ii)

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

Customers must submit an updated OVD with current address within three months of onboarding, and the bank must obtain positive confirmation of a re‑KYC address change within two months.

#### Mode `wiki` (recall=0.50, precision=1.00, coverage=partial | **Wiki pages:** topics/non-face-to-face-edd.md, topics/periodic-kyc-updation.md, topics/third-party-cdd-reliance.md)

During a periodic KYC address‑only change, the bank must obtain a positive confirmation (such as an address verification letter, contact‑point verification, or deliverable) within two months of the change. The provided excerpts do not contain any provision specifying how long a customer has to submit an updated OVD at onboarding.

### Q27 (recall delta: 0.50)

**Question:** How is V-CIP treated compared to non-V-CIP non-face-to-face onboarding?
**Expected Paras:** 5(2)(xvi), 44(1)
**Normalised Expected Paras:** 5(2)(xvi), 44(1)

#### Mode `rag` (recall=1.00, precision=0.50, coverage=full)

V‑CIP is treated on par with face‑to‑face CIP and must be offered as the first option for remote onboarding, whereas non‑V‑CIP non‑face‑to‑face onboarding requires enhanced due diligence, high‑risk categorisation, enhanced monitoring, and a credit‑first transaction from an existing KYC‑compliant account.

#### Mode `wiki` (recall=0.50, precision=0.17, coverage=full | **Wiki pages:** topics/non-face-to-face-edd.md, topics/customer-identification-procedure.md, topics/vcip-procedure-and-controls.md)

For remote onboarding, the bank must offer V‑CIP as the first option and the compliant V‑CIP process is treated on par with face‑to‑face CIP. By contrast, non‑V‑CIP non‑face‑to‑face onboarding is subject to Enhanced Due Diligence (EDD) requirements, including mandatory PAN verification, positive address confirmation, a first‑transaction credit rule, a single‑mobile‑number lock, and the customer must be categorised as high‑risk and monitored until identity is verified face‑to‑face or through V‑CIP.

### Q29 (recall delta: 0.50)

**Question:** walk-in customer CDD threshold
**Expected Paras:** 5(2)(v), 21(2), 21(5)
**Normalised Expected Paras:** 5(2)(v), 21

#### Mode `rag` (recall=0.00, precision=0.00, coverage=none)

The Directions do not give a direct answer to this. Closest related sections:
- Para 27(2)(iv) (p. 34): A. CDD Procedure in case of Individuals — (iv) The bank shall reject the account opening process if it observes any prompting at the customer end.
- Para 5(2)(iv) (p. 11): C. Definitions — (iv) ‘Walk-in Customer’ means a person who does not have an account-based relationship with the bank, but undertakes transactions with the bank.
- Para 5(2)(xvii) (p. 14-16): C. Definitions — (xvii) ‘Wire transfer’ related definitions: (a) Batch transfer: A batch transfer is a transfer comprised of a number of individual wire transfers that are being sent to the same financial institutions but may / may not be ultimately intended for d...

#### Mode `wiki` (recall=0.50, precision=1.00, coverage=full | **Wiki pages:** sources/chapter-v-customer-identification-procedure-cip.md, topics/third-party-cdd-reliance.md, sources/chapter-iii-customer-acceptance-policy.md)

Banks must conduct customer due diligence for walk‑in customer transactions of ₹50,000 or more (single or connected).

### Q30 (recall delta: 0.50)

**Question:** record retention period
**Expected Paras:** 50(1), 50(2)
**Normalised Expected Paras:** 50(1), 50(2)

#### Mode `rag` (recall=0.50, precision=0.33, coverage=full)

The Directions require banks to retain transaction records for at least five years, retain debit‑hold information for five years from the hold date, and keep non‑profit registration records on the DARPAN Portal for five years after the relationship ends or the account closes, whichever is later.

#### Mode `wiki` (recall=1.00, precision=0.40, coverage=full | **Wiki pages:** data/retention-deadlines-and-thresholds.md, sources/chapter-vii-record-management.md, topics/record-management-and-npo-darpan.md)

The RBI KYC Directions require that domestic and international customer transaction records be retained for at least 5 years from the date of the transaction; debit hold records (including dates, reasons, correspondence with the account holder and police) must be retained for 5 years from the date the hold is placed; customer identification and address records must be kept for at least 5 years after the business relationship ends; NPO DARPAN Portal registration records must be retained for 5 years after the business relationship ends or the account is closed, whichever is later; and intermediary banks must retain cross‑border wire information for at least 5 years when technical limits prevent domestic forwarding.

### Q31 (recall delta: 0.50)

**Question:** Aadhaar OTP e-KYC 1 year limit
**Expected Paras:** 25(6), 25(7)
**Normalised Expected Paras:** 25(6), 25(7)

#### Mode `rag` (recall=0.50, precision=1.00, coverage=full)

Accounts opened using Aadhaar OTP based e‑KYC in non‑face‑to‑face mode may operate for up to one year only; to continue beyond that the bank must re‑identify the customer under paragraph 23 or the V‑CIP procedures of paragraphs 26 and 27, repeating fresh Aadhaar OTP authentication if Aadhaar details are used. [Para 25(6), p. 31]

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** topics/aadhaar-otp-non-face-to-face-accounts.md, topics/periodic-kyc-updation.md, topics/small-accounts.md)

Accounts opened using Aadhaar OTP‑based e‑KYC in non‑face‑to‑face mode may operate for a maximum of one year. They must not operate beyond one year unless the bank completes full identification under Para 23 or V‑CIP identification as per Paras 26 and 27. If the required CDD is not completed within that one‑year period, the bank must immediately close the deposit accounts and disallow any further debits on borrowal accounts.

### Q33 (recall delta: 1.00)

**Question:** beneficial owner threshold
**Expected Paras:** 5(1)(iv)
**Normalised Expected Paras:** 5(1)(iv)

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

The beneficial owner threshold is more than 10 percent for companies and partnership firms, and more than 15 percent for unincorporated associations or bodies of individuals, as defined in the Directions [Para 5(1)(iv), p. 5-6].

#### Mode `wiki` (recall=0.00, precision=0.00, coverage=none | **Wiki pages:** topics/beneficial-owner-identification.md, sources/chapter-v-customer-identification-procedure-cip.md, topics/customer-identification-procedure.md)

The provided pages do not specify any monetary threshold for identifying beneficial owners.

### Q36 (recall delta: 0.75)

**Question:** small account limits
**Expected Paras:** 28(1), 28(2), 28(3), 28
**Normalised Expected Paras:** 28(1), 28(2), 28(3), 28

#### Mode `rag` (recall=0.25, precision=1.00, coverage=full)

The Small Account limits are the monthly and annual caps on total transactions and balances that must not be exceeded before any transaction is permitted, and the account is only operational from April 1 2020 to June 30 2020 unless extended by the Central Government.

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** topics/small-accounts.md, topics/customer-acceptance-policy.md, sources/chapter-v-customer-identification-procedure-cip.md)

For a Small Account, the limits are: 
- Annual aggregate credit must not exceed ₹1,00,000. 
- Monthly aggregate withdrawals and transfers must not exceed ₹10,000. 
- The balance at any time must not exceed ₹50,000, except for deposits from Government grants, welfare benefits, and payments against procurements.

### Q38 (recall delta: 0.50)

**Question:** deemed OVD address update timeline
**Expected Paras:** 5(1)(xiv), 42(3)(ii)
**Normalised Expected Paras:** 5(1)(xiv), 42(3)(ii)

#### Mode `rag` (recall=0.50, precision=1.00, coverage=full)

The customer must provide an OVD showing the current address within three months of using a deemed OVD for proof of address. [Para 5(1)(xiv), p. 8-9]

#### Mode `wiki` (recall=0.00, precision=0.00, coverage=none | **Wiki pages:** topics/periodic-kyc-updation.md, topics/periodic-kyc-due-notices.md, topics/third-party-cdd-reliance.md)

The provided pages do not contain any information on a specific timeline for updating an address using a deemed OVD.

