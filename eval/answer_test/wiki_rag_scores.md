# Rules Mode Comparison Report

- **Generated:** 2026-12-30 06:42 UTC
- **Modes:** `wiki_rag`
- **Questions planned:** 20
- **Live LLM calls:** 0 | **Cache hits:** 29

## Summary by Mode

| Mode | Questions | Avg Recall | Avg Precision | Unanswerable Pass | Avg Prompt Tokens | P50 Latency (ms) | LLM Calls (live / cache) | Invalid Cites Dropped | Empty Replies |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `wiki_rag` | 20 | 100.0% | 100.0% | 2/2 (100.0%) | 3540.1 | 104.0 | 29 (0 / 29) | 0 | 0 |

## Per-Question Comparison

| ID | Question | Ans | Expected Paras | Normalised Expected | wiki_rag Recall | wiki_rag Prec | wiki_rag Cov | wiki_rag Tok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | What balance and yearly credit limits apply to deposit accounts ope... | Y | 25(3), 25(4) | 25(3), 25(4) | 1.00 | 1.00 | full | 2482 |
| 2 | An existing customer later becomes a politically exposed person (PE... | Y | 45 | 45 | 1.00 | 1.00 | full | 2542 |
| 3 | A foreign student has opened an NRO account but the local address i... | Y | 48 | 48 | 1.00 | 1.00 | full | 2569 |
| 4 | How old can a cheque or demand draft be before a bank must refuse t... | Y | 67 | 67 | 1.00 | 1.00 | full | 4827 |
| 5 | Can a customer pay cash for a demand draft of Rs 60,000? | Y | 75 | 75 | 1.00 | 1.00 | full | 4851 |
| 6 | During a video KYC call, how recent must the customer's Aadhaar XML... | Y | 27(2)(viii) | 27(2)(viii) | 1.00 | 1.00 | full | 4882 |
| 7 | If a customer's KYC documents change after the account is opened, h... | Y | 42(6) | 42(6) | 1.00 | 1.00 | full | 4874 |
| 8 | When a Self Help Group opens a savings account, whose KYC does the ... | Y | 47 | 47 | 1.00 | 1.00 | full | 2480 |
| 9 | How often must a bank check the UNSCR 1718 sanctions list for changes? | Y | 58 | 58 | 1.00 | 1.00 | full | 2458 |
| 10 | A bank put a debit hold on an account and reported it to the police... | Y | 68(8) | 68(8) | 1.00 | 1.00 | full | 2604 |
| 11 | Can a bank collect an account payee cheque for someone other than t... | Y | 69 | 69 | 1.00 | 1.00 | full | 4750 |
| 12 | In a cross-border wire transfer, technical limits stop the sender's... | Y | 74(2)(ii) | 74(2)(ii) | 1.00 | 1.00 | full | 2524 |
| 13 | How many proofs of business does a sole proprietary firm need to op... | Y | 31, 32 | 31, 32 | 1.00 | 1.00 | full | 2637 |
| 14 | A customer whose KYC is already complete wants a second account in ... | Y | 17(6) | 17(6) | 1.00 | 1.00 | full | 4531 |
| 15 | A bank suspects money laundering, but doing the KYC checks would al... | Y | 19 | 19 | 1.00 | 1.00 | full | 4589 |
| 16 | Can the same person be a bank's Principal Officer and its Designate... | Y | 14 | 14 | 1.00 | 1.00 | full | 2535 |
| 17 | If a bank relies on customer checks done by a third party, who is f... | Y | 22 | 22 | 1.00 | 1.00 | full | 2597 |
| 18 | Where must a bank register the details of a customer that is a non-... | Y | 51 | 51 | 1.00 | 1.00 | full | 2504 |
| 19 | What minimum balance must a customer keep in a regular savings acco... | N | — | — | N/A | N/A | none | 4768 |
| 20 | What interest rate must a bank pay on a Small Account under the RBI... | N | — | — | N/A | N/A | none | 4797 |

## Disagreements (Recall Delta >= 0.5)

_No questions had a recall disagreement of 0.5 or more across modes._
