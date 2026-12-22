# Rules Mode Comparison Report

- **Generated:** 2026-12-22 10:46 UTC
- **Modes:** `rag`, `wiki`, `wiki_rag`
- **Questions planned:** 42
- **Live LLM calls:** 0 | **Cache hits:** 128

## Summary by Mode

| Mode | Questions | Avg Recall | Avg Precision | Unanswerable Pass | Avg Prompt Tokens | P50 Latency (ms) | LLM Calls (live / cache) | Invalid Cites Dropped | Empty Replies |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `rag` | 42 | 74.8% | 81.6% | 2/2 (100.0%) | 2233.3 | 32.3 | 42 (0 / 42) | 7 | 0 |
| `wiki` | 42 | 89.0% | 90.7% | 2/2 (100.0%) | 2443.9 | 91.6 | 42 (0 / 42) | 0 | 0 |
| `wiki_rag` | 42 | 89.0% | 90.7% | 2/2 (100.0%) | 2552.0 | 98.6 | 44 (0 / 44) | 0 | 0 |

## Per-Question Comparison

| ID | Question | Ans | Expected Paras | Normalised Expected | rag Recall | rag Prec | rag Cov | rag Tok | wiki Recall | wiki Prec | wiki Cov | wiki Tok | wiki_rag Recall | wiki_rag Prec | wiki_rag Cov | wiki_rag Tok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | What are the periodic KYC updation intervals for high, medium, and ... | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2173 | 1.00 | 1.00 | full | 2285 | 1.00 | 1.00 | full | 2285 |
| 2 | What is the minimum transaction threshold that triggers Customer Du... | Y | 5(2)(v), 21(2), 21(5) | 5(2)(v), 21 | 0.50 | 0.50 | full | 2327 | 1.00 | 1.00 | full | 2476 | 1.00 | 1.00 | full | 2476 |
| 3 | How long must a bank preserve customer identification and transacti... | Y | 50(1), 50(2) | 50(1), 50(2) | 0.50 | 1.00 | full | 2216 | 1.00 | 1.00 | full | 2456 | 1.00 | 1.00 | full | 2456 |
| 4 | Are accounts opened via non-face-to-face Aadhaar OTP e-KYC allowed ... | Y | 25(6), 25(7) | 25(6), 25(7) | 0.50 | 1.00 | full | 2157 | 1.00 | 1.00 | full | 2572 | 1.00 | 1.00 | full | 2572 |
| 5 | Within how many days must a bank upload a new customer's KYC record... | Y | 65(2) | 65(2) | 1.00 | 1.00 | full | 2094 | 1.00 | 1.00 | full | 2530 | 1.00 | 1.00 | full | 2530 |
| 6 | What ownership thresholds define a Beneficial Owner for a company v... | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2325 | 1.00 | 1.00 | full | 2493 | 1.00 | 1.00 | full | 2493 |
| 7 | What happens when an account was opened for a minor and the custome... | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 2354 | 1.00 | 1.00 | full | 2442 | 1.00 | 1.00 | full | 2442 |
| 8 | How many advance intimations and post-due-date reminders must a ban... | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2378 | 1.00 | 1.00 | full | 2405 | 1.00 | 1.00 | full | 2405 |
| 9 | What are the balance and credit caps on a Small Account? | Y | 28(1), 28(2), 28(3), 28 | 28(1), 28(2), 28(3), 28 | 0.00 | 0.00 | none | 2307 | 0.75 | 1.00 | full | 2515 | 0.75 | 1.00 | full | 2515 |
| 10 | Can banks debit-freeze a customer's account merely because it filed... | Y | 54, 68(2), 68(3) | 54, 68(2), 68(3) | 0.67 | 1.00 | full | 2383 | 0.33 | 1.00 | full | 2560 | 0.33 | 1.00 | full | 2560 |
| 11 | If a customer opens an account in Chennai using a passport showing ... | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 1.00 | 1.00 | full | 1981 | 1.00 | 1.00 | full | 2436 | 1.00 | 1.00 | full | 2436 |
| 12 | Under what conditions can a bank rely on CKYCR records instead of r... | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2318 | 0.50 | 1.00 | full | 2556 | 0.50 | 1.00 | full | 2556 |
| 13 | How do the rules treat non-face-to-face onboarding via V-CIP versus... | Y | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 0.50 | 1.00 | full | 2181 | 0.83 | 1.00 | full | 2461 | 0.83 | 1.00 | full | 2461 |
| 14 | What exact monetary fine (in rupees) does RBI impose on a bank per ... | N | — | — | N/A | N/A | none | 2259 | N/A | N/A | none | 2523 | N/A | N/A | none | 4782 |
| 15 | Does the document specify a minimum CIBIL credit score required to ... | N | — | — | N/A | N/A | none | 2282 | N/A | N/A | none | 2594 | N/A | N/A | none | 4876 |
| 16 | How often do banks need to do re-KYC for high, medium, and low risk... | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2362 | 1.00 | 1.00 | full | 2323 | 1.00 | 1.00 | full | 2323 |
| 17 | What's the rupee limit where a walk-in customer needs full CDD? | Y | 21(5) | 21 | 1.00 | 1.00 | full | 2256 | 1.00 | 0.50 | full | 2042 | 1.00 | 0.50 | full | 2042 |
| 18 | How many years must a bank keep customer ID and transaction records? | Y | 50(1) | 50(1) | 1.00 | 0.50 | full | 2181 | 1.00 | 0.50 | full | 2454 | 1.00 | 0.50 | full | 2454 |
| 19 | What's the deadline for uploading a new customer's KYC data to CKYCR? | Y | 65(2) | 65(2) | 1.00 | 1.00 | full | 2279 | 1.00 | 1.00 | full | 2517 | 1.00 | 1.00 | full | 2517 |
| 20 | What % ownership makes someone a BO in a company vs an unincorporat... | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2228 | 1.00 | 1.00 | full | 2482 | 1.00 | 1.00 | full | 2482 |
| 21 | What KYC steps are needed when a minor account holder turns 18? | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 2361 | 1.00 | 1.00 | full | 2614 | 1.00 | 1.00 | full | 2614 |
| 22 | How many notices before and reminders after the re-KYC due date mus... | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2263 | 1.00 | 1.00 | full | 2416 | 1.00 | 1.00 | full | 2416 |
| 23 | What are the balance, annual credit, and monthly withdrawal caps on... | Y | 28 | 28 | 0.00 | 0.00 | none | 2386 | 1.00 | 1.00 | full | 2577 | 1.00 | 1.00 | full | 2577 |
| 24 | Can a bank freeze an account just for filing an STR, or when can it... | Y | 54, 68(2) | 54, 68(2) | 1.00 | 0.50 | full | 2195 | 1.00 | 1.00 | full | 2559 | 1.00 | 1.00 | full | 2559 |
| 25 | How long do customers have to submit an updated OVD at onboarding v... | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 1.00 | 1.00 | full | 2247 | 1.00 | 1.00 | full | 2477 | 1.00 | 1.00 | full | 2477 |
| 26 | When can a bank download CKYCR records instead of collecting fresh ... | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2353 | 0.50 | 1.00 | full | 2547 | 0.50 | 1.00 | full | 2547 |
| 27 | How is V-CIP treated compared to non-V-CIP non-face-to-face onboard... | Y | 5(2)(xvi), 44(1) | 5(2)(xvi), 44(1) | 1.00 | 0.50 | full | 2283 | 1.00 | 0.29 | full | 2551 | 1.00 | 0.29 | full | 2551 |
| 28 | periodic KYC updation intervals | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2362 | 1.00 | 1.00 | full | 2264 | 1.00 | 1.00 | full | 2264 |
| 29 | walk-in customer CDD threshold | Y | 5(2)(v), 21(2), 21(5) | 5(2)(v), 21 | 0.00 | 0.00 | none | 2357 | 0.50 | 0.50 | full | 2502 | 0.50 | 0.50 | full | 2502 |
| 30 | record retention period | Y | 50(1), 50(2) | 50(1), 50(2) | 0.50 | 0.33 | full | 2038 | 1.00 | 0.40 | full | 2238 | 1.00 | 0.40 | full | 2238 |
| 31 | Aadhaar OTP e-KYC 1 year limit | Y | 25(6), 25(7) | 25(6), 25(7) | 0.50 | 1.00 | full | 2276 | 1.00 | 1.00 | full | 2579 | 1.00 | 1.00 | full | 2579 |
| 32 | CKYCR upload deadline | Y | 65(2) | 65(2) | 1.00 | 1.00 | full | 2070 | 1.00 | 1.00 | full | 2531 | 1.00 | 1.00 | full | 2531 |
| 33 | beneficial owner threshold | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2103 | 1.00 | 1.00 | full | 2118 | 1.00 | 1.00 | full | 2118 |
| 34 | minor turning major KYC | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 1491 | 1.00 | 1.00 | full | 2292 | 1.00 | 1.00 | full | 2292 |
| 35 | periodic KYC advance notices and reminders | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2365 | 1.00 | 1.00 | full | 2386 | 1.00 | 1.00 | full | 2386 |
| 36 | small account limits | Y | 28(1), 28(2), 28(3), 28 | 28(1), 28(2), 28(3), 28 | 0.25 | 1.00 | full | 2239 | 1.00 | 1.00 | full | 2485 | 1.00 | 1.00 | full | 2485 |
| 37 | STR filing account freeze | Y | 54, 68(2), 68(3) | 54, 68(2), 68(3) | 0.33 | 0.25 | full | 2360 | 0.33 | 1.00 | full | 2500 | 0.33 | 1.00 | full | 2500 |
| 38 | deemed OVD address update timeline | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 0.50 | 1.00 | full | 2119 | 0.50 | 1.00 | full | 2266 | 0.50 | 1.00 | full | 2266 |
| 39 | CKYCR reliance and verification responsibility | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2224 | 0.50 | 1.00 | full | 2522 | 0.50 | 1.00 | full | 2522 |
| 40 | V-CIP vs non-face-to-face onboarding | Y | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 0.67 | 0.57 | full | 2084 | 0.83 | 0.86 | full | 2481 | 0.83 | 0.86 | full | 2481 |
| 41 | re-KYC frequency high medium low risk | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2236 | 1.00 | 1.00 | full | 2266 | 1.00 | 1.00 | full | 2266 |
| 42 | debit hold suspicious transaction SOP | Y | 68(2), 68(3) | 68(2), 68(3) | 1.00 | 0.50 | partial | 2344 | 1.00 | 0.22 | full | 2349 | 1.00 | 0.22 | full | 2349 |

## Disagreements (Recall Delta >= 0.5)

### Q2 (recall delta: 0.50)

**Question:** What is the minimum transaction threshold that triggers Customer Due Diligence for a walk-in customer?
**Expected Paras:** 5(2)(v), 21(2), 21(5)
**Normalised Expected Paras:** 5(2)(v), 21

#### Mode `rag` (recall=0.50, precision=0.50, coverage=full)

The minimum transaction threshold that triggers Customer Due Diligence for a walk‑in customer is ₹50,000, applicable to single or multiple connected transactions.

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/customer-identification-procedure.md, sources/chapter-v-customer-identification-procedure-cip.md, topics/ongoing-transaction-monitoring.md)

Customer Due Diligence must be undertaken for a walk‑in (non‑account‑based) customer when the transaction amount is equal to or exceeds ₹50,000, whether as a single transaction or as several connected transactions.

#### Mode `wiki_rag` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/customer-identification-procedure.md, sources/chapter-v-customer-identification-procedure-cip.md, topics/ongoing-transaction-monitoring.md)

Customer Due Diligence must be undertaken for a walk‑in (non‑account‑based) customer when the transaction amount is equal to or exceeds ₹50,000, whether as a single transaction or as several connected transactions.

### Q3 (recall delta: 0.50)

**Question:** How long must a bank preserve customer identification and transaction records?
**Expected Paras:** 50(1), 50(2)
**Normalised Expected Paras:** 50(1), 50(2)

#### Mode `rag` (recall=0.50, precision=1.00, coverage=full)

The bank must preserve customer identification and transaction records for at least five years after the business relationship ends, as stipulated in the Directions [Para 50(2), p. 53].

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, sources/chapter-vii-record-management.md, topics/record-management-and-npo-darpan.md, topics/highly-suspicious-accounts-debit-hold-sop.md)

Banks must retain transaction records (both domestic and international) for at least five years from the date of the transaction, and must preserve customer identification and address records for at least five years after the business relationship has ended.

#### Mode `wiki_rag` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, sources/chapter-vii-record-management.md, topics/record-management-and-npo-darpan.md, topics/highly-suspicious-accounts-debit-hold-sop.md)

Banks must retain transaction records (both domestic and international) for at least five years from the date of the transaction, and must preserve customer identification and address records for at least five years after the business relationship has ended.

### Q4 (recall delta: 0.50)

**Question:** Are accounts opened via non-face-to-face Aadhaar OTP e-KYC allowed to operate indefinitely without full KYC?
**Expected Paras:** 25(6), 25(7)
**Normalised Expected Paras:** 25(6), 25(7)

#### Mode `rag` (recall=0.50, precision=1.00, coverage=full)

No. The Directions state that such accounts shall not be allowed to operate for more than one year unless the bank carries out identification as per paragraph 23 or as per paragraphs 26 and 27 (V‑CIP) and follows the full process, including fresh Aadhaar OTP authentication [Para 25(6), p. 31].

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/aadhaar-otp-non-face-to-face-accounts.md, topics/periodic-kyc-updation.md, topics/non-face-to-face-edd.md)

No. Accounts opened using Aadhaar OTP‑based e‑KYC in non‑face‑to‑face mode may operate for at most one year. They must be fully identified under Para 23 or undergo V‑CIP as per Paras 26‑27 within that year; otherwise the bank must close deposit accounts and stop debits on borrowal accounts.

#### Mode `wiki_rag` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/aadhaar-otp-non-face-to-face-accounts.md, topics/periodic-kyc-updation.md, topics/non-face-to-face-edd.md)

No. Accounts opened using Aadhaar OTP‑based e‑KYC in non‑face‑to‑face mode may operate for at most one year. They must be fully identified under Para 23 or undergo V‑CIP as per Paras 26‑27 within that year; otherwise the bank must close deposit accounts and stop debits on borrowal accounts.

### Q9 (recall delta: 0.75)

**Question:** What are the balance and credit caps on a Small Account?
**Expected Paras:** 28(1), 28(2), 28(3), 28
**Normalised Expected Paras:** 28(1), 28(2), 28(3), 28

#### Mode `rag` (recall=0.00, precision=0.00, coverage=none)

No clause in the Directions defines 'balance and credit caps on a Small Account' itself. Nearest definitions:
- Para 28(3) (p. 36): A. CDD Procedure in case of Individuals — (3) the balance at any point of time does not exceed ₹50,000. Provided that the bank shall not consider this limit on balance when making deposits through Government grants, welfare benefits and payment against procurements.
- Para 28(4)(iv) (p. 36): A. CDD Procedure in case of Individuals — (iv) The bank shall ensure that the stipulated monthly and annual limits on aggregate of transactions and balance requirements in such accounts are not breached, before it allows a transaction to take place.
- Para 28(4)(ix) (p. 37): A. CDD Procedure in case of Individuals — (ix) The bank shall not allow foreign remittance to be credited into the account unless it fully establishes the identity of the customer as per paragraph 23 or paragraphs 26 and 27. Provided that if the bank renders any account ineligible for bei...

#### Mode `wiki` (recall=0.75, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/small-accounts.md, topics/aadhaar-otp-non-face-to-face-accounts.md, sources/chapter-vii-record-management.md)

A Small Account may not have a balance exceeding ₹50,000 at any time, and the aggregate of all credits in a financial year must not exceed ₹1,00,000.

#### Mode `wiki_rag` (recall=0.75, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/small-accounts.md, topics/aadhaar-otp-non-face-to-face-accounts.md, sources/chapter-vii-record-management.md)

A Small Account may not have a balance exceeding ₹50,000 at any time, and the aggregate of all credits in a financial year must not exceed ₹1,00,000.

### Q23 (recall delta: 1.00)

**Question:** What are the balance, annual credit, and monthly withdrawal caps on a Small Account?
**Expected Paras:** 28
**Normalised Expected Paras:** 28

#### Mode `rag` (recall=0.00, precision=0.00, coverage=none)

No clause in the Directions defines 'balance, annual credit, and monthly withdrawal caps on a Small Account' itself. Nearest definitions:
- Para 28(4)(ix) (p. 37): A. CDD Procedure in case of Individuals — (ix) The bank shall not allow foreign remittance to be credited into the account unless it fully establishes the identity of the customer as per paragraph 23 or paragraphs 26 and 27. Provided that if the bank renders any account ineligible for bei...
- Para 28(4)(iv) (p. 36): A. CDD Procedure in case of Individuals — (iv) The bank shall ensure that the stipulated monthly and annual limits on aggregate of transactions and balance requirements in such accounts are not breached, before it allows a transaction to take place.
- Para 28(3) (p. 36): A. CDD Procedure in case of Individuals — (3) the balance at any point of time does not exceed ₹50,000. Provided that the bank shall not consider this limit on balance when making deposits through Government grants, welfare benefits and payment against procurements.

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/small-accounts.md, topics/periodic-kyc-updation.md, sources/chapter-vii-record-management.md)

A Small Account may have a maximum balance of ₹50,000, an annual aggregate credit limit of ₹1,00,000, and a monthly aggregate withdrawal/transfer limit of ₹10,000.

#### Mode `wiki_rag` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/small-accounts.md, topics/periodic-kyc-updation.md, sources/chapter-vii-record-management.md)

A Small Account may have a maximum balance of ₹50,000, an annual aggregate credit limit of ₹1,00,000, and a monthly aggregate withdrawal/transfer limit of ₹10,000.

### Q29 (recall delta: 0.50)

**Question:** walk-in customer CDD threshold
**Expected Paras:** 5(2)(v), 21(2), 21(5)
**Normalised Expected Paras:** 5(2)(v), 21

#### Mode `rag` (recall=0.00, precision=0.00, coverage=none)

The Directions do not give a direct answer to this. Closest related sections:
- Para 27(2)(iv) (p. 34): A. CDD Procedure in case of Individuals — (iv) The bank shall reject the account opening process if it observes any prompting at the customer end.
- Para 5(2)(iv) (p. 11): C. Definitions — (iv) ‘Walk-in Customer’ means a person who does not have an account-based relationship with the bank, but undertakes transactions with the bank.
- Para 5(2)(xvii) (p. 14-16): C. Definitions — (xvii) ‘Wire transfer’ related definitions: (a) Batch transfer: A batch transfer is a transfer comprised of a number of individual wire transfers that are being sent to the same financial institutions but may / may not be ultimately intended for d...

#### Mode `wiki` (recall=0.50, precision=0.50, coverage=full | **Wiki pages:** data/definitions.md, sources/chapter-v-customer-identification-procedure-cip.md, topics/third-party-cdd-reliance.md, sources/chapter-iii-customer-acceptance-policy.md)

For walk‑in customers, banks must carry out Customer Due Diligence when the transaction amount is ₹50,000 or more (single or connected transactions).

#### Mode `wiki_rag` (recall=0.50, precision=0.50, coverage=full | **Wiki pages:** data/definitions.md, sources/chapter-v-customer-identification-procedure-cip.md, topics/third-party-cdd-reliance.md, sources/chapter-iii-customer-acceptance-policy.md)

For walk‑in customers, banks must carry out Customer Due Diligence when the transaction amount is ₹50,000 or more (single or connected transactions).

### Q30 (recall delta: 0.50)

**Question:** record retention period
**Expected Paras:** 50(1), 50(2)
**Normalised Expected Paras:** 50(1), 50(2)

#### Mode `rag` (recall=0.50, precision=0.33, coverage=full)

The Directions require banks to retain transaction records for at least five years, retain debit‑hold information for five years from the hold date, and keep non‑profit registration records on the DARPAN Portal for five years after the relationship ends or the account closes, whichever is later.

#### Mode `wiki` (recall=1.00, precision=0.40, coverage=full | **Wiki pages:** data/definitions.md, data/retention-deadlines-and-thresholds.md, sources/chapter-vii-record-management.md, topics/record-management-and-npo-darpan.md)

Record retention periods prescribed are: 
- Domestic and international customer transaction records must be retained for at least 5 years from the date of transaction. 
- Debit hold records (including dates, reasons, correspondence with the account holder and police) must be retained for 5 years from the date the debit hold is placed. 
- Customer identification and address records must be retained for at least 5 years after the business relationship ends. 
- NPO DARPAN Portal registration records must be retained for 5 years after the business relationship ends or the account is closed, whichever is later. 
- Intermediary banks must retain cross‑border wire information for at least 5 years when technical limits prevent domestic forwarding.

#### Mode `wiki_rag` (recall=1.00, precision=0.40, coverage=full | **Wiki pages:** data/definitions.md, data/retention-deadlines-and-thresholds.md, sources/chapter-vii-record-management.md, topics/record-management-and-npo-darpan.md)

Record retention periods prescribed are: 
- Domestic and international customer transaction records must be retained for at least 5 years from the date of transaction. 
- Debit hold records (including dates, reasons, correspondence with the account holder and police) must be retained for 5 years from the date the debit hold is placed. 
- Customer identification and address records must be retained for at least 5 years after the business relationship ends. 
- NPO DARPAN Portal registration records must be retained for 5 years after the business relationship ends or the account is closed, whichever is later. 
- Intermediary banks must retain cross‑border wire information for at least 5 years when technical limits prevent domestic forwarding.

### Q31 (recall delta: 0.50)

**Question:** Aadhaar OTP e-KYC 1 year limit
**Expected Paras:** 25(6), 25(7)
**Normalised Expected Paras:** 25(6), 25(7)

#### Mode `rag` (recall=0.50, precision=1.00, coverage=full)

Accounts opened using Aadhaar OTP based e‑KYC in non‑face‑to‑face mode may operate for up to one year only; to continue beyond that the bank must re‑identify the customer under paragraph 23 or the V‑CIP procedures of paragraphs 26 and 27, repeating fresh Aadhaar OTP authentication if Aadhaar details are used. [Para 25(6), p. 31]

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/aadhaar-otp-non-face-to-face-accounts.md, topics/periodic-kyc-updation.md, topics/small-accounts.md)

Accounts opened using Aadhaar OTP‑based e‑KYC in non‑face‑to‑face mode may operate for a maximum of one year. They must complete full identification under Para 23 or V‑CIP (Paras 26 and 27) before the one‑year period expires; otherwise, the bank must immediately close deposit accounts and disallow any further debits in borrowal accounts.

#### Mode `wiki_rag` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/aadhaar-otp-non-face-to-face-accounts.md, topics/periodic-kyc-updation.md, topics/small-accounts.md)

Accounts opened using Aadhaar OTP‑based e‑KYC in non‑face‑to‑face mode may operate for a maximum of one year. They must complete full identification under Para 23 or V‑CIP (Paras 26 and 27) before the one‑year period expires; otherwise, the bank must immediately close deposit accounts and disallow any further debits in borrowal accounts.

### Q36 (recall delta: 0.75)

**Question:** small account limits
**Expected Paras:** 28(1), 28(2), 28(3), 28
**Normalised Expected Paras:** 28(1), 28(2), 28(3), 28

#### Mode `rag` (recall=0.25, precision=1.00, coverage=full)

The Small Account limits are the monthly and annual caps on total transactions and balances that must not be exceeded before any transaction is permitted, and the account is only operational from April 1 2020 to June 30 2020 unless extended by the Central Government.

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/small-accounts.md, topics/customer-acceptance-policy.md, sources/chapter-v-customer-identification-procedure-cip.md)

A Small Account is subject to the following limits: 
- Annual aggregate credit limit of ₹1,00,000 [Para 28(1), p. 36].
- Monthly aggregate withdrawal and transfer limit of ₹10,000 [Para 28(2), p. 36].
- Maximum balance at any time of ₹50,000, except for deposits from Government grants, welfare benefits, and procurement payments [Para 28(3), p. 36].

#### Mode `wiki_rag` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/small-accounts.md, topics/customer-acceptance-policy.md, sources/chapter-v-customer-identification-procedure-cip.md)

A Small Account is subject to the following limits: 
- Annual aggregate credit limit of ₹1,00,000 [Para 28(1), p. 36].
- Monthly aggregate withdrawal and transfer limit of ₹10,000 [Para 28(2), p. 36].
- Maximum balance at any time of ₹50,000, except for deposits from Government grants, welfare benefits, and procurement payments [Para 28(3), p. 36].

