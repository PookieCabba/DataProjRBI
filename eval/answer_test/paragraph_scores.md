# Rules Mode Comparison Report

- **Generated:** 2026-12-30 06:31 UTC
- **Modes:** `rag`, `wiki`, `notebook`
- **Questions planned:** 20
- **Live LLM calls:** 60 | **Cache hits:** 0

## Summary by Mode

| Mode | Questions | Avg Recall | Avg Precision | Unanswerable Pass | Avg Prompt Tokens | P50 Latency (ms) | LLM Calls (live / cache) | Invalid Cites Dropped | Empty Replies |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `rag` | 20 | 100.0% | 100.0% | 2/2 (100.0%) | 2026.1 | 5741.1 | 20 (20 / 0) | 0 | 0 |
| `wiki` | 20 | 61.1% | 61.1% | 2/2 (100.0%) | 2624.8 | 5704.0 | 20 (20 / 0) | 0 | 0 |
| `notebook` | 20 | 94.4% | 89.8% | 2/2 (100.0%) | n/a | 32867.7 | 20 (20 / 0) | 0 | 0 |

## Per-Question Comparison

| ID | Question | Ans | Expected Paras | Normalised Expected | rag Recall | rag Prec | rag Cov | rag Tok | wiki Recall | wiki Prec | wiki Cov | wiki Tok | notebook Recall | notebook Prec | notebook Cov | notebook Tok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | What balance and yearly credit limits apply to deposit accounts ope... | Y | 25(3), 25(4) | 25(3), 25(4) | 1.00 | 1.00 | full | 2223 | 1.00 | 1.00 | full | 2638 | 1.00 | 1.00 | full | 0 |
| 2 | An existing customer later becomes a politically exposed person (PE... | Y | 45 | 45 | 1.00 | 1.00 | full | 1909 | 1.00 | 1.00 | full | 2370 | 1.00 | 1.00 | full | 0 |
| 3 | A foreign student has opened an NRO account but the local address i... | Y | 48 | 48 | 1.00 | 1.00 | full | 2133 | 1.00 | 1.00 | full | 2554 | 1.00 | 1.00 | full | 0 |
| 4 | How old can a cheque or demand draft be before a bank must refuse t... | Y | 67 | 67 | 1.00 | 1.00 | full | 2150 | 0.00 | 0.00 | none | 2599 | 1.00 | 1.00 | full | 0 |
| 5 | Can a customer pay cash for a demand draft of Rs 60,000? | Y | 75 | 75 | 1.00 | 1.00 | full | 2144 | 0.00 | 0.00 | none | 2468 | 1.00 | 1.00 | full | 0 |
| 6 | During a video KYC call, how recent must the customer's Aadhaar XML... | Y | 27(2)(viii) | 27(2)(viii) | 1.00 | 1.00 | full | 2244 | 0.00 | 0.00 | none | 2879 | 1.00 | 0.50 | full | 0 |
| 7 | If a customer's KYC documents change after the account is opened, h... | Y | 42(6) | 42(6) | 1.00 | 1.00 | full | 2210 | 0.00 | 0.00 | none | 2670 | 1.00 | 1.00 | full | 0 |
| 8 | When a Self Help Group opens a savings account, whose KYC does the ... | Y | 47 | 47 | 1.00 | 1.00 | full | 2109 | 1.00 | 1.00 | full | 2582 | 1.00 | 1.00 | full | 0 |
| 9 | How often must a bank check the UNSCR 1718 sanctions list for changes? | Y | 58 | 58 | 1.00 | 1.00 | full | 1709 | 1.00 | 1.00 | full | 2586 | 1.00 | 1.00 | full | 0 |
| 10 | A bank put a debit hold on an account and reported it to the police... | Y | 68(8) | 68(8) | 1.00 | 1.00 | full | 2155 | 1.00 | 1.00 | full | 2747 | 1.00 | 1.00 | full | 0 |
| 11 | Can a bank collect an account payee cheque for someone other than t... | Y | 69 | 69 | 1.00 | 1.00 | full | 2085 | 0.00 | 0.00 | none | 2623 | 1.00 | 1.00 | full | 0 |
| 12 | In a cross-border wire transfer, technical limits stop the sender's... | Y | 74(2)(ii) | 74(2)(ii) | 1.00 | 1.00 | full | 1352 | 1.00 | 1.00 | full | 2843 | 1.00 | 1.00 | full | 0 |
| 13 | How many proofs of business does a sole proprietary firm need to op... | Y | 31, 32 | 31, 32 | 1.00 | 1.00 | full | 1950 | 1.00 | 1.00 | full | 2760 | 1.00 | 0.67 | full | 0 |
| 14 | A customer whose KYC is already complete wants a second account in ... | Y | 17(6) | 17(6) | 1.00 | 1.00 | full | 1906 | 0.00 | 0.00 | none | 2529 | 1.00 | 1.00 | full | 0 |
| 15 | A bank suspects money laundering, but doing the KYC checks would al... | Y | 19 | 19 | 1.00 | 1.00 | full | 1867 | 0.00 | 0.00 | none | 2582 | 1.00 | 1.00 | full | 0 |
| 16 | Can the same person be a bank's Principal Officer and its Designate... | Y | 14 | 14 | 1.00 | 1.00 | full | 2126 | 1.00 | 1.00 | full | 2509 | 0.00 | 0.00 | full | 0 |
| 17 | If a bank relies on customer checks done by a third party, who is f... | Y | 22 | 22 | 1.00 | 1.00 | full | 1941 | 1.00 | 1.00 | full | 2389 | 1.00 | 1.00 | full | 0 |
| 18 | Where must a bank register the details of a customer that is a non-... | Y | 51 | 51 | 1.00 | 1.00 | full | 2158 | 1.00 | 1.00 | full | 2690 | 1.00 | 1.00 | full | 0 |
| 19 | What minimum balance must a customer keep in a regular savings acco... | N | — | — | N/A | N/A | none | 2072 | N/A | N/A | none | 2686 | N/A | N/A | none | 0 |
| 20 | What interest rate must a bank pay on a Small Account under the RBI... | N | — | — | N/A | N/A | none | 2079 | N/A | N/A | none | 2793 | N/A | N/A | none | 0 |

## Disagreements (Recall Delta >= 0.5)

### Q4 (recall delta: 1.00)

**Question:** How old can a cheque or demand draft be before a bank must refuse to pay it?
**Expected Paras:** 67
**Normalised Expected Paras:** 67

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

The bank must refuse payment if the cheque, draft, pay order or banker’s cheque is presented beyond three months from its date [Para 67, p. 63-64].

#### Mode `wiki` (recall=0.00, precision=0.00, coverage=none | **Wiki pages:** data/definitions.md, topics/small-accounts.md, topics/existing-customer-pan-or-form-60.md, topics/customer-acceptance-policy.md)

The provided reference pages do not contain information on the maximum age of a cheque or demand draft before a bank must refuse to pay it.

#### Mode `notebook` (recall=1.00, precision=1.00, coverage=full)

A bank must not make payment on cheques, drafts, pay orders, or banker’s cheques if the customer presents them beyond the period of three months from the date of such instruments [Para 67, p. 63-64].

### Q5 (recall delta: 1.00)

**Question:** Can a customer pay cash for a demand draft of Rs 60,000?
**Expected Paras:** 75
**Normalised Expected Paras:** 75

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

No. Any remittance of funds by way of demand draft for a value of ₹50,000 and above shall be effected by debit to the customer’s account or against cheques and not against cash payment. [Para 75, p. 72]

#### Mode `wiki` (recall=0.00, precision=0.00, coverage=none | **Wiki pages:** data/definitions.md, topics/existing-customer-pan-or-form-60.md, topics/customer-identification-procedure.md, topics/small-accounts.md)

The provided reference pages do not contain information on whether a customer can pay cash for a demand draft of Rs 60,000.

#### Mode `notebook` (recall=1.00, precision=1.00, coverage=full)

No. Under paragraph 75(1) of the Directions, any remittance of funds by way of demand draft for a value of ₹50,000 and above must be effected by debit to the customer's account or against cheques, and not against cash payment [Para 75, p. 72]. Because Rs 60,000 exceeds the threshold of ₹50,000, cash payment is not permitted [Para 75, p. 72].

### Q6 (recall delta: 1.00)

**Question:** During a video KYC call, how recent must the customer's Aadhaar XML file or QR code be?
**Expected Paras:** 27(2)(viii)
**Normalised Expected Paras:** 27(2)(viii)

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

The bank shall ensure that the XML file or QR code generation date is not older than three working days from the date of carrying out V-CIP [Para 27(2)(viii), p. 34].

#### Mode `wiki` (recall=0.00, precision=0.00, coverage=none | **Wiki pages:** data/definitions.md, topics/aadhaar-otp-non-face-to-face-accounts.md, topics/periodic-kyc-updation.md, topics/ckycr-uploading-and-retrieval.md)

The provided reference pages do not contain information on how recent a customer's Aadhaar XML file or QR code must be for a video KYC call.

#### Mode `notebook` (recall=1.00, precision=0.50, coverage=full)

During a Video-based Customer Identification Process (V-CIP), when conducting offline verification of Aadhaar using an XML file or Aadhaar Secure QR Code, the bank must ensure that the XML file or QR code generation date is not older than three working days from the date of carrying out the V-CIP [Para 27(2)(viii), p. 34]. 

Additionally, if the entire process cannot be completed at one go, the bank must undertake the video process of the V-CIP within three working days of downloading or obtaining the identification information [Para 27(2)(ix), p. 34].

### Q7 (recall delta: 1.00)

**Question:** If a customer's KYC documents change after the account is opened, how quickly must the customer give the updated documents to the bank?
**Expected Paras:** 42(6)
**Normalised Expected Paras:** 42(6)

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

The customer must submit the updated documents to the bank within 30 days of the update for the purpose of updating the bank’s records [Para 42(6), p. 45].

#### Mode `wiki` (recall=0.00, precision=0.00, coverage=none | **Wiki pages:** data/definitions.md, topics/minor-becoming-major-kyc.md, topics/ckycr-uploading-and-retrieval.md, topics/periodic-kyc-due-notices.md)

The provided reference pages do not specify a timeframe within which a customer must provide updated KYC documents to the bank after a change.

#### Mode `notebook` (recall=1.00, precision=1.00, coverage=full)

If there is any update in the documents submitted by the customer at the time of establishment of a business or account-based relationship and thereafter, the customer must submit the updated documents to the bank within 30 days of the update for the purpose of updating the records at the bank's end [Para 42(6), p. 45].

### Q11 (recall delta: 1.00)

**Question:** Can a bank collect an account payee cheque for someone other than the payee? Is there any exception?
**Expected Paras:** 69
**Normalised Expected Paras:** 69

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

No, a bank cannot collect an account payee cheque for anyone other than the payee, except that it may collect cheques up to ₹50,000 for co‑operative credit society customers when the payees are the societies' constituents, as per the Updated as on November 27, 2026 version.

#### Mode `wiki` (recall=0.00, precision=0.00, coverage=none | **Wiki pages:** data/definitions.md, topics/correspondent-banking-and-wire-transfers.md, topics/small-accounts.md, topics/peps-and-professional-intermediaries-edd.md)

The provided pages do not contain information on whether a bank may collect an account payee cheque for someone other than the payee or any exceptions.

#### Mode `notebook` (recall=1.00, precision=1.00, coverage=full)

No, a bank shall not collect account payee cheques for any person other than the payee constituent [Para 69, p. 66]. 

However, as an exception, a bank may, at its option, collect account payee cheques drawn for an amount not exceeding ₹50,000 to the account of its customers that are co-operative credit societies, provided that the payees of such cheques are constituents of those co-operative credit societies [Para 69, p. 66].

### Q14 (recall delta: 1.00)

**Question:** A customer whose KYC is already complete wants a second account in the same bank. Does the bank have to identify the customer again?
**Expected Paras:** 17(6)
**Normalised Expected Paras:** 17(6)

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

No. The Directions state that if an existing KYC‑compliant customer wishes to open another account or avail any other product or service from the same bank, there shall be no need for a fresh CDD exercise as far as identification of the customer is concerned [Para 17(6), p. 21].

#### Mode `wiki` (recall=0.00, precision=0.00, coverage=none | **Wiki pages:** data/definitions.md, topics/minor-becoming-major-kyc.md, topics/customer-acceptance-policy.md, topics/customer-identification-procedure.md)

The provided pages do not contain information on whether a bank must re‑identify a customer who already has completed KYC when opening a second account with the same bank.

#### Mode `notebook` (recall=1.00, precision=1.00, coverage=full)

No, the bank does not have to perform a fresh Customer Due Diligence (CDD) exercise to identify the customer [Para 17(6), p. 21].

Under the Reserve Bank of India (RBI) KYC Directions, CDD procedures are applied at the Unique Customer Identification Code (UCIC) level [Para 17(6), p. 21]. Consequently, if an existing KYC-compliant customer of a bank wishes to open another account or avail of any other product or service from the same bank, there is no need for a fresh CDD exercise as far as identification of the customer is concerned [Para 17(6), p. 21].

### Q15 (recall delta: 1.00)

**Question:** A bank suspects money laundering, but doing the KYC checks would alert the customer. What should the bank do?
**Expected Paras:** 19
**Normalised Expected Paras:** 19

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

The bank shall not pursue the CDD process and instead file an STR with FIU-IND. [Para 19, p. 22]

#### Mode `wiki` (recall=0.00, precision=0.00, coverage=none | **Wiki pages:** data/definitions.md, topics/digital-kyc-process.md, topics/minor-becoming-major-kyc.md, topics/correspondent-banking-and-wire-transfers.md)

The provided pages do not cover guidance on how a bank should proceed when it suspects money laundering but wants to avoid alerting the customer while conducting KYC checks.

#### Mode `notebook` (recall=1.00, precision=1.00, coverage=full)

Where a bank forms a suspicion of money laundering or terrorist financing and reasonably believes that performing the Customer Due Diligence (CDD) process will tip off the customer, it shall not pursue the CDD process [Para 19, p. 22]. Instead, the bank must file a Suspicious Transaction Report (STR) with FIU-IND [Para 19, p. 22].

### Q16 (recall delta: 1.00)

**Question:** Can the same person be a bank's Principal Officer and its Designated Director?
**Expected Paras:** 14
**Normalised Expected Paras:** 14

#### Mode `rag` (recall=1.00, precision=1.00, coverage=full)

No. The Directions state that the bank shall not nominate the Principal Officer as the 'Designated Director' [Para 14(3), p. 20].

#### Mode `wiki` (recall=1.00, precision=1.00, coverage=full | **Wiki pages:** data/definitions.md, topics/enterprise-ml-tf-risk-assessment-and-officers.md, topics/peps-and-professional-intermediaries-edd.md, topics/scope-and-applicability.md)

No. The bank must not nominate the Principal Officer as the Designated Director.

#### Mode `notebook` (recall=0.00, precision=0.00, coverage=full)

No, the same person cannot be a bank's Principal Officer and its Designated Director [Para 15, p. 20]. 

According to the RBI KYC Directions, the bank shall not nominate the Principal Officer as the 'Designated Director' [Para 15, p. 20].

