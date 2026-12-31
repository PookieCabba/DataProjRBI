# Rules Mode Comparison Report

- **Generated:** 2026-12-31 11:34 UTC
- **Modes:** `rag`, `wiki`
- **Questions planned:** 42
- **Live LLM calls:** 84 | **Cache hits:** 0

## Summary by Mode

| Mode | Questions | Avg Recall | Avg Precision | Unanswerable Pass | Avg Prompt Tokens | P50 Latency (ms) | LLM Calls (live / cache) | Invalid Cites Dropped | Empty Replies |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `rag` | 42 | 78.5% | 83.7% | 2/2 (100.0%) | 2161.6 | 8650.6 | 42 (42 / 0) | 0 | 0 |
| `wiki` | 42 | 88.5% | 92.0% | 2/2 (100.0%) | 2708.8 | 8639.3 | 42 (42 / 0) | 4 | 0 |

## Per-Question Comparison

| ID | Question | Ans | Expected Paras | Normalised Expected | rag Recall | rag Prec | rag Cov | rag Tok | wiki Recall | wiki Prec | wiki Cov | wiki Tok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | What are the periodic KYC updation intervals for high, medium, and ... | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2106 | 1.00 | 1.00 | full | 2574 |
| 2 | What is the minimum transaction threshold that triggers Customer Du... | Y | 5(2)(v), 21(2), 21(5) | 5(2)(v), 21 | 0.50 | 0.50 | full | 2229 | 1.00 | 1.00 | full | 2387 |
| 3 | How long must a bank preserve customer identification and transacti... | Y | 50(1), 50(2) | 50(1), 50(2) | 0.50 | 0.50 | partial | 2083 | 1.00 | 1.00 | full | 2633 |
| 4 | Are accounts opened via non-face-to-face Aadhaar OTP e-KYC allowed ... | Y | 25(6), 25(7) | 25(6), 25(7) | 0.50 | 1.00 | full | 2113 | 1.00 | 1.00 | full | 3085 |
| 5 | Within how many days must a bank upload a new customer's KYC record... | Y | 65(2) | 65(2) | 1.00 | 1.00 | full | 2231 | 1.00 | 1.00 | full | 2921 |
| 6 | What ownership thresholds define a Beneficial Owner for a company v... | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2150 | 1.00 | 1.00 | full | 2655 |
| 7 | What happens when an account was opened for a minor and the custome... | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 2278 | 1.00 | 1.00 | full | 2474 |
| 8 | How many advance intimations and post-due-date reminders must a ban... | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2334 | 1.00 | 1.00 | full | 2707 |
| 9 | What are the balance and credit caps on a Small Account? | Y | 28(1), 28(2), 28(3), 28 | 28(1), 28(2), 28(3), 28 | 0.50 | 1.00 | partial | 2299 | 0.75 | 1.00 | full | 2957 |
| 10 | Can banks debit-freeze a customer's account merely because it filed... | Y | 54, 68(2), 68(3) | 54, 68(2), 68(3) | 0.33 | 1.00 | full | 2248 | 0.33 | 1.00 | full | 2590 |
| 11 | If a customer opens an account in Chennai using a passport showing ... | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 1.00 | 1.00 | full | 1864 | 0.50 | 1.00 | partial | 2703 |
| 12 | Under what conditions can a bank rely on CKYCR records instead of r... | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2224 | 0.50 | 1.00 | full | 2891 |
| 13 | How do the rules treat non-face-to-face onboarding via V-CIP versus... | Y | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 0.50 | 1.00 | full | 2147 | 1.00 | 1.00 | full | 2883 |
| 14 | What exact monetary fine (in rupees) does RBI impose on a bank per ... | N | — | — | N/A | N/A | none | 2180 | N/A | N/A | none | 2609 |
| 15 | Does the document specify a minimum CIBIL credit score required to ... | N | — | — | N/A | N/A | none | 2266 | N/A | N/A | none | 2866 |
| 16 | How often do banks need to do re-KYC for high, medium, and low risk... | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2180 | 1.00 | 0.50 | full | 2751 |
| 17 | What's the rupee limit where a walk-in customer needs full CDD? | Y | 21(5) | 21 | 1.00 | 1.00 | full | 2242 | 1.00 | 1.00 | full | 2039 |
| 18 | How many years must a bank keep customer ID and transaction records? | Y | 50(1) | 50(1) | 1.00 | 0.50 | full | 2007 | 1.00 | 0.50 | full | 2634 |
| 19 | What's the deadline for uploading a new customer's KYC data to CKYCR? | Y | 65(2) | 65(2) | 1.00 | 0.33 | full | 2345 | 1.00 | 1.00 | full | 2785 |
| 20 | What % ownership makes someone a BO in a company vs an unincorporat... | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2078 | 1.00 | 1.00 | full | 2661 |
| 21 | What KYC steps are needed when a minor account holder turns 18? | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 2306 | 1.00 | 1.00 | full | 2995 |
| 22 | How many notices before and reminders after the re-KYC due date mus... | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2134 | 1.00 | 1.00 | full | 2449 |
| 23 | What are the balance, annual credit, and monthly withdrawal caps on... | Y | 28 | 28 | 1.00 | 1.00 | partial | 2345 | 1.00 | 1.00 | full | 3100 |
| 24 | Can a bank freeze an account just for filing an STR, or when can it... | Y | 54, 68(2) | 54, 68(2) | 1.00 | 0.50 | full | 2040 | 1.00 | 1.00 | full | 2589 |
| 25 | How long do customers have to submit an updated OVD at onboarding v... | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 1.00 | 1.00 | full | 2150 | 1.00 | 1.00 | full | 2798 |
| 26 | When can a bank download CKYCR records instead of collecting fresh ... | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2275 | 0.50 | 1.00 | full | 2885 |
| 27 | How is V-CIP treated compared to non-V-CIP non-face-to-face onboard... | Y | 5(2)(xvi), 44(1) | 5(2)(xvi), 44(1) | 1.00 | 0.67 | full | 2262 | 0.50 | 0.17 | full | 2832 |
| 28 | periodic KYC updation intervals | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2316 | 1.00 | 1.00 | full | 2550 |
| 29 | walk-in customer CDD threshold | Y | 5(2)(v), 21(2), 21(5) | 5(2)(v), 21 | 0.00 | 0.00 | none | 2101 | 1.00 | 1.00 | full | 2679 |
| 30 | record retention period | Y | 50(1), 50(2) | 50(1), 50(2) | 0.50 | 0.33 | full | 1988 | 1.00 | 0.40 | full | 2920 |
| 31 | Aadhaar OTP e-KYC 1 year limit | Y | 25(6), 25(7) | 25(6), 25(7) | 0.50 | 1.00 | full | 2244 | 1.00 | 1.00 | full | 3154 |
| 32 | CKYCR upload deadline | Y | 65(2) | 65(2) | 1.00 | 0.33 | full | 2214 | 1.00 | 1.00 | full | 3112 |
| 33 | beneficial owner threshold | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 1946 | 1.00 | 1.00 | full | 2111 |
| 34 | minor turning major KYC | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 1499 | 1.00 | 1.00 | full | 2487 |
| 35 | periodic KYC advance notices and reminders | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2317 | 1.00 | 1.00 | full | 2718 |
| 36 | small account limits | Y | 28(1), 28(2), 28(3), 28 | 28(1), 28(2), 28(3), 28 | 0.25 | 1.00 | full | 2156 | 1.00 | 1.00 | full | 2834 |
| 37 | STR filing account freeze | Y | 54, 68(2), 68(3) | 54, 68(2), 68(3) | 0.67 | 0.40 | full | 2234 | 0.33 | 1.00 | full | 2545 |
| 38 | deemed OVD address update timeline | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 0.50 | 1.00 | full | 2072 | 0.50 | 1.00 | full | 2556 |
| 39 | CKYCR reliance and verification responsibility | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2229 | 0.50 | 1.00 | full | 2804 |
| 40 | V-CIP vs non-face-to-face onboarding | Y | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 0.67 | 1.00 | full | 2049 | 1.00 | 1.00 | full | 2913 |
| 41 | re-KYC frequency high medium low risk | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2061 | 1.00 | 1.00 | full | 2573 |
| 42 | debit hold suspicious transaction SOP | Y | 68(2), 68(3) | 68(2), 68(3) | 1.00 | 0.40 | full | 2244 | 1.00 | 0.22 | full | 2361 |

## Disagreements (Recall Delta >= 0.5)

### Q2 (recall delta: 0.50)

**Question:** What is the minimum transaction threshold that triggers Customer Due Diligence for a walk-in customer?
**Expected Paras:** 5(2)(v), 21(2), 21(5)
**Normalised Expected Paras:** 5(2)(v), 21

#### Mode `rag` (recall=0.50, precision=0.50, coverage=full)

For a walk-in customer, carrying out transactions where the amount involved is equal to or exceeds ₹50,000, whether conducted as a single transaction or several transactions that appear to be connected, triggers customer identification [Para 21(5), p. 24]. Additionally, as per the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), this threshold of ₹50,000 applies when determining when customer identification or due diligence is undertaken [Para 21(5), p. 24, Para 22, p. 24-25].

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/customer-identification-procedure.md, sources/chapter-v-customer-identification-procedure-cip.md, topics/ongoing-transaction-monitoring.md)

The minimum transaction threshold that triggers Customer Due Diligence (CDD) for a walk-in (non-account-based) customer is ₹50,000, whether conducted as a single transaction or several transactions that appear to be connected.

### Q3 (recall delta: 0.50)

**Question:** How long must a bank preserve customer identification and transaction records?
**Expected Paras:** 50(1), 50(2)
**Normalised Expected Paras:** 50(1), 50(2)

#### Mode `rag` (recall=0.50, precision=0.50, coverage=partial)

The bank shall preserve the records pertaining to the identification of the customers and their addresses, obtained while opening the account and during the course of business relationship, for at least five years after the business relationship has ended [Para 50(2), p. 53]. Regarding transaction records, the provided excerpts do not specify the exact preservation period, though they state that the bank shall maintain records in respect of transactions referred to in Rule 3 in hard or soft format [Para 50(7), p. 54]. (Note: As per the RBI Commercial Banks – Know Your Customer Directions, 2025, Updated as on November 27, 2026).

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, sources/chapter-vii-record-management.md, topics/record-management-and-npo-darpan.md, topics/highly-suspicious-accounts-debit-hold-sop.md)

Banks must retain domestic and international transaction records for at least five years from the date of the transaction [Para 50(1), p. 53]. Additionally, banks must preserve customer identification and address records obtained at account opening and during the business relationship for at least five years after the business relationship has ended [Para 50(2), p. 53].

### Q4 (recall delta: 0.50)

**Question:** Are accounts opened via non-face-to-face Aadhaar OTP e-KYC allowed to operate indefinitely without full KYC?
**Expected Paras:** 25(6), 25(7)
**Normalised Expected Paras:** 25(6), 25(7)

#### Mode `rag` (recall=0.50, precision=1.00, coverage=full)

As per the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), the bank shall not allow accounts opened using OTP based e-KYC to operate for more than one year unless it carries out identification as per paragraph 23 or as per paragraphs 26 and 27 (V-CIP) [Para 25(6), p. 31].

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/aadhaar-otp-non-face-to-face-accounts.md, topics/periodic-kyc-updation.md, topics/non-face-to-face-edd.md)

No, accounts opened using Aadhaar OTP-based e-KYC in non-face-to-face mode are not allowed to operate indefinitely. Such accounts cannot operate for more than one year unless the bank completes identification under Para 23 or V-CIP under Paras 26 and 27 [Para 25(6), p. 31]. If the required CDD is not completed within one year, the bank must immediately close deposit accounts and disallow any further debits in borrowal accounts [Para 25(7), p. 31].

### Q11 (recall delta: 0.50)

**Question:** If a customer opens an account in Chennai using a passport showing a New Delhi address, and later updates their address during periodic KYC, how do the verification timelines differ?
**Expected Paras:** 5(1)(xiv), 42(3)(ii)
**Normalised Expected Paras:** 5(1)(xiv), 42(3)(ii)

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

As per the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), when a customer furnishes an Officially Valid Document (OVD) that does not have an updated address, the customer shall submit an OVD with the current address within a period of three months of submitting the deemed to be OVDs [Para 5(1)(xiv), p. 8-9]. In case of a change only in the address details during periodic updation for individuals, the bank shall verify the declared address through positive confirmation within two months [Para 42(3)(ii), p. 42-43].

#### Mode `wiki` (recall=0.50, precision=1.00, coverage=partial | **Wiki pages:** data/definitions.md, topics/periodic-kyc-due-notices.md, topics/periodic-kyc-updation.md, topics/third-party-cdd-reliance.md)

The provided pages do not cover the verification timelines for opening an account using a passport with an address from a different city. Regarding periodic KYC, if there is a change only in address during periodic KYC updation, the bank must verify the declared address through positive confirmation within two months [Para 42(3)(ii), pp. 42-43].

### Q13 (recall delta: 0.50)

**Question:** How do the rules treat non-face-to-face onboarding via V-CIP versus non-face-to-face onboarding without V-CIP (e.g., CKYCR/DigiLocker)?
**Expected Paras:** 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44
**Normalised Expected Paras:** 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44

#### Mode `rag` (recall=0.50, precision=1.00, coverage=full)

As per the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), if the bank has introduced the process of V-CIP, it shall provide the same as the first option to the customer for remote onboarding [Para 44(1), p. 47]. The bank shall treat processes complying with prescribed standards and procedures for V-CIP on par with face-to-face CIP for the purpose of these Directions [Para 44(1), p. 47]. Conversely, for non-face-to-face onboarding other than V-CIP, the bank shall categorise such customers as high-risk customers and shall subject accounts opened in non-face-to-face mode to enhanced monitoring until the identity of the customer is verified in face-to-face manner or through V-CIP [Para 44(6), p. 47].

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/non-face-to-face-edd.md, topics/aadhaar-otp-non-face-to-face-accounts.md, topics/vcip-scope-and-infrastructure.md)

Non-face-to-face onboarding via a compliant Video based Customer Identification Process (V-CIP) is treated on par with face-to-face Customer Identification Process (CIP) [Para 5(2)(xvi), p. 14, Para 44(1), p. 47]. Furthermore, if a bank has introduced V-CIP, it must offer V-CIP as the first option for remote onboarding [Para 44(1), p. 47]. 

In contrast, non-face-to-face customer onboarding other than Aadhaar OTP accounts where the bank does not meet the customer physically or through V-CIP (such as via CKYCR, DigiLocker, or equivalent e-documents) is subject to Enhanced Due Diligence (EDD) requirements under Paragraph 44. These requirements include: a single mobile-number lock (transactions permitted only from the account-opening mobile number and strict policies for changes) [Para 44(2), p. 47]; pre-operation positive address confirmation before allowing account operations [Para 44(3), p. 47]; mandatory PAN collection and verification from the issuing authority [Para 44(4), p. 47]; a first-transaction credit rule requiring the first transaction to be a credit from an existing KYC-complied bank account of the customer [Para 44(5), p. 47]; and mandatory high-risk categorisation along with enhanced monitoring until the customer's identity is verified face-to-face or through V-CIP [Para 44(6), p. 47].

### Q27 (recall delta: 0.50)

**Question:** How is V-CIP treated compared to non-V-CIP non-face-to-face onboarding?
**Expected Paras:** 5(2)(xvi), 44(1)
**Normalised Expected Paras:** 5(2)(xvi), 44(1)

#### Mode `rag` (recall=1.00, precision=0.67, coverage=full)

According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), V-CIP processes complying with prescribed standards and procedures are treated on par with face-to-face customer identification process (CIP) [Para 44(1), p. 47; Para 5(2)(xvi), p. 14]. In contrast, non-face-to-face onboarding facilitates establishing a relationship without meeting the customer physically or through V-CIP [Para 44(1), p. 47], and banks must categorise these customers as high-risk customers, subjecting their accounts to enhanced monitoring until their identity is verified in a face-to-face manner or through V-CIP [Para 44(6), p. 47].

#### Mode `wiki` (recall=0.50, precision=0.17, coverage=full | **Wiki pages:** data/definitions.md, topics/non-face-to-face-edd.md, topics/customer-identification-procedure.md, topics/vcip-procedure-and-controls.md)

Compliant V-CIP processes are treated on par with face-to-face CIP [Para 44(1), p. 47]. In contrast, for non-face-to-face customer onboarding where the bank does not meet the customer physically or through V-CISE (V-CIP), the bank must subject the customer to Enhanced Due Diligence (EDD), categorise them as high-risk, subject the accounts to enhanced monitoring until identity is verified face-to-face or through V-CIP, verify PAN, ensure the first transaction is a credit from an existing KYC-complied bank account, obtain positive address confirmation prior to operations, and restrict transactions to the mobile number used during account opening [Para 44(1)-(6), p. 47].

### Q29 (recall delta: 1.00)

**Question:** walk-in customer CDD threshold
**Expected Paras:** 5(2)(v), 21(2), 21(5)
**Normalised Expected Paras:** 5(2)(v), 21

#### Mode `rag` (recall=0.00, precision=0.00, coverage=none)

The Directions do not give a direct answer to this. Closest related sections:
- Para 27(2)(iv) (p. 34): A. CDD Procedure in case of Individuals — (iv) The bank shall reject the account opening process if it observes any prompting at the customer end.
- Para 5(2)(iv) (p. 11): C. Definitions — (iv) ‘Walk-in Customer’ means a person who does not have an account-based relationship with the bank, but undertakes transactions with the bank.
- Para 5(2)(xvii) (p. 14-16): C. Definitions — (xvii) ‘Wire transfer’ related definitions: (a) Batch transfer: A batch transfer is a transfer comprised of a number of individual wire transfers that are being sent to the same financial institutions but may / may not be ultimately intended for d...

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, sources/chapter-v-customer-identification-procedure-cip.md, topics/third-party-cdd-reliance.md, sources/chapter-iii-customer-acceptance-policy.md)

Walk-in customers undertaking transactions of ₹50,000 or more (single or connected) require Customer Due Diligence (CDD) [Para 5(2)(v), p. 11; Para 21, p. 24].

### Q30 (recall delta: 0.50)

**Question:** record retention period
**Expected Paras:** 50(1), 50(2)
**Normalised Expected Paras:** 50(1), 50(2)

#### Mode `rag` (recall=0.50, precision=0.33, coverage=full)

As per the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), the bank must maintain all necessary records of domestic and international transactions between the bank and the customer for at least five years from the date of transaction [Para 50(1), p. 53]. Additionally, the bank must maintain information regarding amounts and accounts put on debit hold for a period of five years from the date of placing the debit hold [Para 50(1A), p. 53]. Furthermore, for non-profit organisation customers, the bank must maintain DARPAN Portal registration records for a period of five years after the business relationship has ended or the account has been closed, whichever is later [Para 51, p. 54].

#### Mode `wiki` (recall=1.00, precision=0.40, coverage=full | **Wiki pages:** data/definitions.md, data/retention-deadlines-and-thresholds.md, sources/chapter-vii-record-management.md, topics/record-management-and-npo-darpan.md)

The record retention periods prescribed are as follows: 
- Domestic and international customer transaction records must be retained for at least 5 years from the date of the transaction [Para 50(1), p. 53].
- Debit hold records (including dates, reasons, and correspondence with the account holder and police) must be retained for 5 years from the date of placing the debit hold [Para 50(1A), p. 53].
- Customer identification and address records must be retained for at least 5 years after the business relationship ends [Para 50(2), p. 53].
- NPO DARPAN Portal registration records must be retained for 5 years after the business relationship ends or the account is closed, whichever is later [Para 51, p. 54].
- Intermediary banks must retain cross-border wire information for at least 5 years when technical limits prevent domestic forwarding [Para 74(2)(ii), p. 70].

### Q31 (recall delta: 0.50)

**Question:** Aadhaar OTP e-KYC 1 year limit
**Expected Paras:** 25(6), 25(7)
**Normalised Expected Paras:** 25(6), 25(7)

#### Mode `rag` (recall=0.50, precision=1.00, coverage=full)

As per the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), the bank shall not allow accounts, both deposit and borrowal, opened using OTP based e-KYC to operate for more than one year unless it carries out identification as per paragraph 23 or as per paragraphs 26 and 27 (V-CIP) [Para 25(6), p. 31]. If the bank uses Aadhaar details under paragraphs 26 and 27, it shall follow the process in its entirety, including fresh Aadhaar OTP authentication [Para 25(6), p. 31].

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/aadhaar-otp-non-face-to-face-accounts.md, topics/periodic-kyc-updation.md, topics/small-accounts.md)

Neither deposit nor borrowal accounts opened using OTP-based e-KYC in non-face-to-face mode may operate for more than one year unless the bank completes full identification under Para 23 or V-CIP under Paras 26 and 27 [Para 25(6), p. 31]. If Aadhaar details are used under V-CIP, the entire process—including fresh Aadhaar OTP authentication—must be followed [Para 25(6), p. 31]. If the bank does not complete the required CDD within one year, it must immediately close deposit accounts and disallow any further debits in borrowal accounts [Para 25(7), p. 31].

### Q36 (recall delta: 0.75)

**Question:** small account limits
**Expected Paras:** 28(1), 28(2), 28(3), 28
**Normalised Expected Paras:** 28(1), 28(2), 28(3), 28

#### Mode `rag` (recall=0.25, precision=1.00, coverage=full)

According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), small accounts are subject to stipulated monthly and annual limits on the aggregate of transactions and balance requirements, which the bank must ensure are not breached before allowing a transaction to take place [Para 28(4)(iv), p. 36]. Additionally, if an account renders itself ineligible for being classified as a small account due to credits or balances exceeding the permissible limits, the bank may allow withdrawals within the limit prescribed for small accounts where the limits thereof have not been breached [Para 28(4)(ix), p. 37].

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/small-accounts.md, topics/customer-acceptance-policy.md, sources/chapter-v-customer-identification-procedure-cip.md)

A Small Account is subject to the following statutory transaction and balance limits: 
- The aggregate of all credits in a financial year must not exceed ₹1,000,000 [Para 28(1), p. 36] (Note: source states ₹1,00,000).
- The aggregate of all withdrawals and transfers in a month must not exceed ₹10,000 [Para 28(2), p. 36].
- The balance at any point of time must not exceed ₹50,000, except that this balance limit does not apply to deposits made through Government grants, welfare benefits, and payments against procurements [Para 28(3), p. 36].
- The bank must verify that stipulated monthly/annual transaction and balance limits are not breached before allowing any transaction [Para 28(4)(iv), p. 36].
- If an account becomes ineligible as a small account because credits or balance exceed permissible limits, the bank may still allow withdrawals within the prescribed small-account withdrawal limits where those withdrawal limits have not been breached [Para 28(4)(ix), p. 37].

