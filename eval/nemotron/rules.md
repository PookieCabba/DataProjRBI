# Rules Mode Comparison Report

- **Generated:** 2026-12-29 11:43 UTC
- **Modes:** `rag`, `wiki`
- **Questions planned:** 42
- **Live LLM calls:** 84 | **Cache hits:** 3

## Summary by Mode

| Mode | Questions | Avg Recall | Avg Precision | Unanswerable Pass | Avg Prompt Tokens | P50 Latency (ms) | LLM Calls (live / cache) | Invalid Cites Dropped | Empty Replies |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `rag` | 42 | 68.5% | 59.8% | 2/2 (100.0%) | 2355.9 | 5681.5 | 45 (42 / 3) | 0 | 0 |
| `wiki` | 42 | 86.0% | 85.1% | 2/2 (100.0%) | 2746.0 | 3075.4 | 42 (42 / 0) | 0 | 0 |

## Per-Question Comparison

| ID | Question | Ans | Expected Paras | Normalised Expected | rag Recall | rag Prec | rag Cov | rag Tok | wiki Recall | wiki Prec | wiki Cov | wiki Tok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | What are the periodic KYC updation intervals for high, medium, and ... | Y | 42(1) | 42(1) | 1.00 | 0.50 | full | 2137 | 1.00 | 1.00 | full | 2618 |
| 2 | What is the minimum transaction threshold that triggers Customer Du... | Y | 5(2)(v), 21(2), 21(5) | 5(2)(v), 21 | 0.00 | 0.00 | error | 4572 | 0.50 | 1.00 | full | 2405 |
| 3 | How long must a bank preserve customer identification and transacti... | Y | 50(1), 50(2) | 50(1), 50(2) | 0.50 | 0.50 | full | 2112 | 1.00 | 0.40 | full | 2683 |
| 4 | Are accounts opened via non-face-to-face Aadhaar OTP e-KYC allowed ... | Y | 25(6), 25(7) | 25(6), 25(7) | 0.00 | 0.00 | error | 4343 | 1.00 | 1.00 | full | 3124 |
| 5 | Within how many days must a bank upload a new customer's KYC record... | Y | 65(2) | 65(2) | 1.00 | 1.00 | full | 2267 | 1.00 | 1.00 | full | 2977 |
| 6 | What ownership thresholds define a Beneficial Owner for a company v... | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2200 | 1.00 | 1.00 | full | 2720 |
| 7 | What happens when an account was opened for a minor and the custome... | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 2295 | 1.00 | 1.00 | full | 2497 |
| 8 | How many advance intimations and post-due-date reminders must a ban... | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2380 | 1.00 | 1.00 | full | 2763 |
| 9 | What are the balance and credit caps on a Small Account? | Y | 28(1), 28(2), 28(3), 28 | 28(1), 28(2), 28(3), 28 | 0.50 | 1.00 | partial | 2311 | 0.75 | 1.00 | full | 2990 |
| 10 | Can banks debit-freeze a customer's account merely because it filed... | Y | 54, 68(2), 68(3) | 54, 68(2), 68(3) | 1.00 | 0.75 | full | 2276 | 0.33 | 1.00 | full | 2614 |
| 11 | If a customer opens an account in Chennai using a passport showing ... | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 1.00 | 0.67 | full | 1905 | 1.00 | 0.67 | partial | 2769 |
| 12 | Under what conditions can a bank rely on CKYCR records instead of r... | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2265 | 0.50 | 1.00 | full | 2960 |
| 13 | How do the rules treat non-face-to-face onboarding via V-CIP versus... | Y | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 0.50 | 1.00 | full | 2159 | 0.83 | 1.00 | full | 2883 |
| 14 | What exact monetary fine (in rupees) does RBI impose on a bank per ... | N | — | — | N/A | N/A | none | 2203 | N/A | N/A | none | 2627 |
| 15 | Does the document specify a minimum CIBIL credit score required to ... | N | — | — | N/A | N/A | none | 2304 | N/A | N/A | none | 2888 |
| 16 | How often do banks need to do re-KYC for high, medium, and low risk... | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2211 | 1.00 | 1.00 | full | 2775 |
| 17 | What's the rupee limit where a walk-in customer needs full CDD? | Y | 21(5) | 21 | 1.00 | 1.00 | full | 2266 | 1.00 | 1.00 | full | 2046 |
| 18 | How many years must a bank keep customer ID and transaction records? | Y | 50(1) | 50(1) | 1.00 | 0.25 | full | 2034 | 1.00 | 0.20 | full | 2684 |
| 19 | What's the deadline for uploading a new customer's KYC data to CKYCR? | Y | 65(2) | 65(2) | 0.00 | 0.00 | error | 4657 | 1.00 | 1.00 | full | 2846 |
| 20 | What % ownership makes someone a BO in a company vs an unincorporat... | Y | 5(1)(iv) | 5(1)(iv) | 0.00 | 0.00 | none | 2123 | 1.00 | 1.00 | full | 2703 |
| 21 | What KYC steps are needed when a minor account holder turns 18? | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 2335 | 1.00 | 1.00 | full | 3034 |
| 22 | How many notices before and reminders after the re-KYC due date mus... | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2182 | 1.00 | 1.00 | full | 2511 |
| 23 | What are the balance, annual credit, and monthly withdrawal caps on... | Y | 28 | 28 | 1.00 | 1.00 | partial | 2369 | 1.00 | 1.00 | full | 3134 |
| 24 | Can a bank freeze an account just for filing an STR, or when can it... | Y | 54, 68(2) | 54, 68(2) | 1.00 | 0.33 | full | 2076 | 1.00 | 0.40 | full | 2614 |
| 25 | How long do customers have to submit an updated OVD at onboarding v... | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 1.00 | 1.00 | partial | 2181 | 1.00 | 1.00 | full | 2819 |
| 26 | When can a bank download CKYCR records instead of collecting fresh ... | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2330 | 0.50 | 1.00 | full | 2955 |
| 27 | How is V-CIP treated compared to non-V-CIP non-face-to-face onboard... | Y | 5(2)(xvi), 44(1) | 5(2)(xvi), 44(1) | 0.00 | 0.00 | none | 2269 | 0.50 | 0.17 | full | 2810 |
| 28 | periodic KYC updation intervals | Y | 42(1) | 42(1) | 1.00 | 0.50 | full | 2362 | 1.00 | 0.50 | full | 2594 |
| 29 | walk-in customer CDD threshold | Y | 5(2)(v), 21(2), 21(5) | 5(2)(v), 21 | 0.00 | 0.00 | none | 2105 | 0.50 | 1.00 | full | 2709 |
| 30 | record retention period | Y | 50(1), 50(2) | 50(1), 50(2) | 0.50 | 0.33 | full | 2023 | 1.00 | 0.40 | full | 2958 |
| 31 | Aadhaar OTP e-KYC 1 year limit | Y | 25(6), 25(7) | 25(6), 25(7) | 0.50 | 0.50 | full | 2316 | 1.00 | 1.00 | full | 3210 |
| 32 | CKYCR upload deadline | Y | 65(2) | 65(2) | 1.00 | 0.25 | full | 2248 | 1.00 | 1.00 | full | 3182 |
| 33 | beneficial owner threshold | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 1970 | 1.00 | 1.00 | full | 2132 |
| 34 | minor turning major KYC | Y | 42(3)(v) | 42(3)(v) | 1.00 | 0.50 | partial | 1529 | 1.00 | 1.00 | full | 2548 |
| 35 | periodic KYC advance notices and reminders | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2364 | 1.00 | 1.00 | full | 2776 |
| 36 | small account limits | Y | 28(1), 28(2), 28(3), 28 | 28(1), 28(2), 28(3), 28 | 0.25 | 1.00 | partial | 2167 | 1.00 | 1.00 | full | 2859 |
| 37 | STR filing account freeze | Y | 54, 68(2), 68(3) | 54, 68(2), 68(3) | 0.00 | 0.00 | full | 2271 | 0.33 | 1.00 | full | 2568 |
| 38 | deemed OVD address update timeline | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 0.50 | 0.25 | partial | 2108 | 0.50 | 1.00 | full | 2606 |
| 39 | CKYCR reliance and verification responsibility | Y | 23, 65(10) | 23, 65(10) | 0.50 | 0.50 | full | 2264 | 0.50 | 0.50 | full | 2850 |
| 40 | V-CIP vs non-face-to-face onboarding | Y | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 0.67 | 0.43 | full | 2059 | 0.67 | 0.60 | full | 2894 |
| 41 | re-KYC frequency high medium low risk | Y | 42(1) | 42(1) | 1.00 | 0.14 | full | 2121 | 1.00 | 1.00 | full | 2612 |
| 42 | debit hold suspicious transaction SOP | Y | 68(2), 68(3) | 68(2), 68(3) | 1.00 | 0.50 | full | 2278 | 1.00 | 0.22 | full | 2384 |

## Disagreements (Recall Delta >= 0.5)

### Q2 (recall delta: 0.50)

**Question:** What is the minimum transaction threshold that triggers Customer Due Diligence for a walk-in customer?
**Expected Paras:** 5(2)(v), 21(2), 21(5)
**Normalised Expected Paras:** 5(2)(v), 21

#### Mode `rag` (recall=0.00, precision=0.00, coverage=error)

Unable to generate a complete answer (output truncated).

#### Mode `wiki` (recall=0.50, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/customer-identification-procedure.md, sources/chapter-v-customer-identification-procedure-cip.md, topics/ongoing-transaction-monitoring.md)

For a walk-in (non-account-based) customer, Customer Due Diligence is triggered when carrying out transactions where the amount involved is equal to or exceeds ₹50,000, whether conducted as a single transaction or several transactions that appear to be connected [Para 21, p. 24].

### Q3 (recall delta: 0.50)

**Question:** How long must a bank preserve customer identification and transaction records?
**Expected Paras:** 50(1), 50(2)
**Normalised Expected Paras:** 50(1), 50(2)

#### Mode `rag` (recall=0.50, precision=0.50, coverage=full)

At least five years after the business relationship has ended [Para 50(2), p. 53]. Records of identity and address and transaction records referred to in Rule 3 must be maintained in hard or soft format [Para 50(7), p. 54].

#### Mode `wiki` (recall=1.00, precision=0.40, coverage=full | **Wiki pages:** data/definitions.md, sources/chapter-vii-record-management.md, topics/record-management-and-npo-darpan.md, topics/highly-suspicious-accounts-debit-hold-sop.md)

Banks must preserve customer identification and address records for at least five years after the business relationship has ended [Para 50(2), p. 53]. Transaction records (domestic and international) must be maintained for at least five years from the date of transaction [Para 50(1), p. 53]. Debit hold records must be maintained for five years from the date of placing the debit hold (w.e.f. November 27, 2026) [Para 50(1A), p. 53] [Para 50(6), pp. 53-54]. NPO DARPAN Portal registration records must be maintained for five years after the business relationship ends or the account is closed, whichever is later [Para 51, p. 54].

### Q4 (recall delta: 1.00)

**Question:** Are accounts opened via non-face-to-face Aadhaar OTP e-KYC allowed to operate indefinitely without full KYC?
**Expected Paras:** 25(6), 25(7)
**Normalised Expected Paras:** 25(6), 25(7)

#### Mode `rag` (recall=0.00, precision=0.00, coverage=error)

Unable to generate a complete answer (output truncated).

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/aadhaar-otp-non-face-to-face-accounts.md, topics/periodic-kyc-updation.md, topics/non-face-to-face-edd.md)

No. Accounts opened via non-face-to-face Aadhaar OTP e-KYC cannot operate for more than one year unless the bank completes identification under Para 23 or V-CIP under Paras 26 and 27 [Para 25(6), p. 31]. If the bank does not complete the required CDD within one year, it must immediately close deposit accounts and disallow any further debits in borrowal accounts [Para 25(7), p. 31].

### Q10 (recall delta: 0.67)

**Question:** Can banks debit-freeze a customer's account merely because it filed an STR with FIU-IND?
**Expected Paras:** 54, 68(2), 68(3)
**Normalised Expected Paras:** 54, 68(2), 68(3)

#### Mode `rag` (recall=1.00, precision=0.75, coverage=full)

No, banks cannot debit-freeze a customer's account merely because it filed an STR with FIU-IND; the Directions state that the bank shall not put any restriction on operations in the accounts merely on the basis of the STR filed [Para 54, p. 55]. A debit hold may only be placed under the Highly Suspicious Transaction/Account SOP when there is a high degree of suspicion that the transaction or account is related to a scheduled offence, financial fraud, or terrorist financing, with higher-level approval and no mechanical account-level holds [Para 68(2), p. 64]. After placing a hold, the bank must promptly notify the account holder and seek an explanation within seven calendar days [Para 68(3), p. 64]; if no explanation is received within that period, the bank must continue the hold and report to the Jurisdictional Police Authority with reasons [Para 68(4), p. 64-65].

#### Mode `wiki` (recall=0.33, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/highly-suspicious-accounts-debit-hold-sop.md, topics/fiu-ind-reporting-and-alert-systems.md, topics/tipping-off-and-str-escalation.md)

No. Banks must not place any restriction on account operations merely on the basis of an STR being filed [Para 54, p. 55].

### Q19 (recall delta: 1.00)

**Question:** What's the deadline for uploading a new customer's KYC data to CKYCR?
**Expected Paras:** 65(2)
**Normalised Expected Paras:** 65(2)

#### Mode `rag` (recall=0.00, precision=0.00, coverage=error)

Unable to generate a complete answer (output truncated).

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/ckycr-uploading-and-retrieval.md, topics/periodic-kyc-due-notices.md, topics/minor-becoming-major-kyc.md)

Banks must capture customer KYC records and upload them onto CKYCR within 10 days of commencement of an account-based relationship [Para 65(2), pp. 60-61].

### Q20 (recall delta: 1.00)

**Question:** What % ownership makes someone a BO in a company vs an unincorporated association?
**Expected Paras:** 5(1)(iv)
**Normalised Expected Paras:** 5(1)(iv)

#### Mode `rag` (recall=0.00, precision=0.00, coverage=none)

The Directions do not give a direct answer to this. Closest related sections:
- Para 36 (p. 39-40): C. CDD Measures for Legal Entities — 36. For opening an account of an unincorporated association or a body of individuals, the bank shall obtain the certified copies of each of the following documents or the equivalent e-documents thereof: (1) Resolution of the managing body of such...
- Para 5(1)(iv) (p. 5-6): C. Definitions — (iv) Beneficial Owner (BO) (a) Where the customer is a company, the beneficial owner is the natural person(s), who, whether acting alone or together, or through one or more juridical persons, has / have a controlling ownership interest or who exer...
- Para Annex-II 5(vi) (p. 97-98): (vi) In addition, a member of the ICSI shall, if he/she is Company Secretary or is holding any managerial position where any of designated individual/ entity is a Director and/or Shareholder or having beneficial ownership of any such juridical per...

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/simplified-due-diligence-shgs-foreign-students-fpis.md, topics/beneficial-owner-identification.md, topics/correspondent-banking-and-wire-transfers.md)

For a company, a natural person with controlling ownership interest of more than 10% shares/capital/profits is a beneficial owner. For an unincorporated association/body of individuals including societies, a natural person with controlling ownership interest of more than 15% property/capital/profits is a beneficial owner.

### Q27 (recall delta: 0.50)

**Question:** How is V-CIP treated compared to non-V-CIP non-face-to-face onboarding?
**Expected Paras:** 5(2)(xvi), 44(1)
**Normalised Expected Paras:** 5(2)(xvi), 44(1)

#### Mode `rag` (recall=0.00, precision=0.00, coverage=none)

The Directions do not give a direct answer to this. Closest related sections:
- Para 44(1) (p. 47): F.1 Enhanced Due Diligence — (1) If the bank has introduced the process of V-CIP, it shall provide the same as the first option to the customer for remote onboarding. It is reiterated that the bank shall treat processes complying with prescribed standards and procedures for V...
- Para 44(6) (p. 47): F.1 Enhanced Due Diligence — (6) The bank shall categorise such customers as high-risk customers and shall subject accounts opened in non-face-to-face mode to enhanced monitoring until the identity of the customer is verified in face-to-face manner or through V-CIP.
- Para 5(2)(xvi) (p. 14): C. Definitions — (xvi) ‘Video based Customer Identification Process (V-CIP)’: an alternative method by which an authorised official of the bank conducts customer identification with facial recognition and customer due diligence. This process involves a seamless, s...

#### Mode `wiki` (recall=0.50, precision=0.17, coverage=full | **Wiki pages:** data/definitions.md, topics/non-face-to-face-edd.md, topics/customer-identification-procedure.md, topics/vcip-procedure-and-controls.md)

V-CIP is treated on par with face-to-face CIP when compliant [Para 44(1), p. 47]. Non-V-CIP non-face-to-face onboarding under Para 44 requires Enhanced Due Diligence, including mandatory high-risk categorisation and enhanced monitoring until the customer's identity is verified face-to-face or through V-CIP [Para 44(6), p. 47], along with additional controls such as a single mobile-number lock [Para 44(2), p. 47], pre-operation positive address confirmation [Para 44(3), p. 47], mandatory PAN verification [Para 44(4), p. 47], and a first-transaction credit rule [Para 44(5), p. 47].

### Q29 (recall delta: 0.50)

**Question:** walk-in customer CDD threshold
**Expected Paras:** 5(2)(v), 21(2), 21(5)
**Normalised Expected Paras:** 5(2)(v), 21

#### Mode `rag` (recall=0.00, precision=0.00, coverage=none)

The Directions do not give a direct answer to this. Closest related sections:
- Para 27(2)(iv) (p. 34): A. CDD Procedure in case of Individuals — (iv) The bank shall reject the account opening process if it observes any prompting at the customer end.
- Para 5(2)(iv) (p. 11): C. Definitions — (iv) ‘Walk-in Customer’ means a person who does not have an account-based relationship with the bank, but undertakes transactions with the bank.
- Para 5(2)(xvii) (p. 14-16): C. Definitions — (xvii) ‘Wire transfer’ related definitions: (a) Batch transfer: A batch transfer is a transfer comprised of a number of individual wire transfers that are being sent to the same financial institutions but may / may not be ultimately intended for d...

#### Mode `wiki` (recall=0.50, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, sources/chapter-v-customer-identification-procedure-cip.md, topics/third-party-cdd-reliance.md, sources/chapter-iii-customer-acceptance-policy.md)

Banks must conduct customer identification for walk-in customer transactions of ₹50,000 or more (single or connected) [Para 21, p. 24].

### Q30 (recall delta: 0.50)

**Question:** record retention period
**Expected Paras:** 50(1), 50(2)
**Normalised Expected Paras:** 50(1), 50(2)

#### Mode `rag` (recall=0.50, precision=0.33, coverage=full)

The bank must maintain all necessary records of transactions between the bank and the customer, both domestic and international, for at least five years from the date of transaction [Para 50(1), p. 53]. It must maintain all necessary information with respect to amounts and accounts put on debit hold, including the date of placing debit hold and its release, reasons, details of correspondence with the account holder and the jurisdictional police authority, for a period of five years from the date of placing the debit hold [Para 50(1A), p. 53]. For non-profit organisation customers, the bank must maintain registration records on the DARPAN Portal for a period of five years after the business relationship has ended or the account has been closed, whichever is later [Para 51, p. 54].

#### Mode `wiki` (recall=1.00, precision=0.40, coverage=full | **Wiki pages:** data/definitions.md, data/retention-deadlines-and-thresholds.md, sources/chapter-vii-record-management.md, topics/record-management-and-npo-darpan.md)

Domestic and international customer transaction records: at least 5 years from date of transaction [Para 50(1), p. 53]. Debit hold records (dates, reasons, correspondence with account holder and police): 5 years from date of placing debit hold [Para 50(1A), p. 53]. Customer identification and address records: at least 5 years after business relationship ends [Para 50(2), p. 53]. NPO DARPAN Portal registration records: 5 years after business relationship ends or account closed, whichever is later [Para 51, p. 54]. Intermediary bank retention of cross-border wire info when technical limits prevent domestic forwarding: at least 5 years [Para 74(2)(ii), p. 70].

### Q31 (recall delta: 0.50)

**Question:** Aadhaar OTP e-KYC 1 year limit
**Expected Paras:** 25(6), 25(7)
**Normalised Expected Paras:** 25(6), 25(7)

#### Mode `rag` (recall=0.50, precision=0.50, coverage=full)

The bank shall not allow accounts, both deposit and borrowal, opened using OTP based e-KYC to operate for more than one year unless it carries out identification as per paragraph 23 or as per paragraphs 26 and 27 (V-CIP). If the bank uses Aadhaar details under paragraphs 26 and 27, it shall follow the process in its entirety, including fresh Aadhaar OTP authentication. [Para 25(6), p. 31] This one-year limit does not apply to updation or periodic updation of KYC through Aadhaar OTP based e-KYC in non-face-to-face mode, as conditions stipulated in paragraph 25 are not applicable in such cases. [Para 42(3)(vi), p. 44]

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/aadhaar-otp-non-face-to-face-accounts.md, topics/periodic-kyc-updation.md, topics/small-accounts.md)

Accounts opened using Aadhaar OTP-based e-KYC in non-face-to-face mode may not operate for more than one year unless the bank completes identification under Para 23 or V-CIP under Paras 26 and 27 [Para 25(6), p. 31]. If Aadhaar details are used under V-CIP, the entire process—including fresh Aadhaar OTP authentication—must be followed [Para 25(6), p. 31]. If the bank does not complete the required CDD within one year, it must immediately close deposit accounts and disallow any further debits in borrowal accounts [Para 25(7), p. 31].

### Q36 (recall delta: 0.75)

**Question:** small account limits
**Expected Paras:** 28(1), 28(2), 28(3), 28
**Normalised Expected Paras:** 28(1), 28(2), 28(3), 28

#### Mode `rag` (recall=0.25, precision=1.00, coverage=partial)

The Directions do not specify the monthly and annual limits on aggregate of transactions and balance for small accounts. Conditions that apply to small accounts include: obtaining a self-attested photograph [Para 28(4)(i), p. 36]; certification by a designated officer that the person affixed their signature or thumb impression in their presence, with special rules for prisoners [Para 28(4)(ii), p. 36]; ensuring monthly and annual limits on aggregate of transactions and balance are not breached before allowing a transaction [Para 28(4)(iv), p. 36]; remaining operational only between April 1, 2020, and June 30, 2020, and such other periods as the Central Government may notify [Para 28(4)(vii), p. 36-37]; and not allowing foreign remittance to be credited unless the bank fully establishes the customer's identity as per paragraph 23 or paragraphs 26 and 27 [Para 28(4)(ix), p. 37].

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/small-accounts.md, topics/customer-acceptance-policy.md, sources/chapter-v-customer-identification-procedure-cip.md)

Small accounts are subject to the following limits: (i) aggregate of all credits in a financial year must not exceed ₹1,00,000 [Para 28(1), p. 36]; (ii) aggregate of all withdrawals and transfers in a month must not exceed ₹10,000 [Para 28(2), p. 36]; (iii) balance at any point of time must not exceed ₹50,000, except that this balance limit does not apply to deposits made through Government grants, welfare benefits, and payments against procurements [Para 28(3), p. 36]. The bank must verify that stipulated monthly/annual transaction and balance limits are not breached before allowing any transaction [Para 28(4)(iv), p. 36]. If an account becomes ineligible as a small account because credits or balance exceed permissible limits, the bank may still allow withdrawals within the prescribed small-account withdrawal limits where those withdrawal limits have not been breached [Para 28(4)(ix), p. 37].

