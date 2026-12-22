# Rules Mode Comparison Report

- **Generated:** 2026-12-22 10:20 UTC
- **Modes:** `wiki`, `wiki_rag`
- **Questions planned:** 42
- **Live LLM calls:** 0 | **Cache hits:** 86

## Summary by Mode

| Mode | Questions | Avg Recall | Avg Precision | Unanswerable Pass | Avg Prompt Tokens | P50 Latency (ms) | LLM Calls (live / cache) | Invalid Cites Dropped | Empty Replies |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `wiki` | 42 | 89.0% | 90.7% | 2/2 (100.0%) | 2443.9 | 92.1 | 42 (0 / 42) | 0 | 0 |
| `wiki_rag` | 42 | 89.0% | 90.7% | 2/2 (100.0%) | 2552.0 | 90.8 | 44 (0 / 44) | 0 | 0 |

## Per-Question Comparison

| ID | Question | Ans | Expected Paras | Normalised Expected | wiki Recall | wiki Prec | wiki Cov | wiki Tok | wiki_rag Recall | wiki_rag Prec | wiki_rag Cov | wiki_rag Tok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | What are the periodic KYC updation intervals for high, medium, and ... | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2285 | 1.00 | 1.00 | full | 2285 |
| 2 | What is the minimum transaction threshold that triggers Customer Du... | Y | 5(2)(v), 21(2), 21(5) | 5(2)(v), 21 | 1.00 | 1.00 | full | 2476 | 1.00 | 1.00 | full | 2476 |
| 3 | How long must a bank preserve customer identification and transacti... | Y | 50(1), 50(2) | 50(1), 50(2) | 1.00 | 1.00 | full | 2456 | 1.00 | 1.00 | full | 2456 |
| 4 | Are accounts opened via non-face-to-face Aadhaar OTP e-KYC allowed ... | Y | 25(6), 25(7) | 25(6), 25(7) | 1.00 | 1.00 | full | 2572 | 1.00 | 1.00 | full | 2572 |
| 5 | Within how many days must a bank upload a new customer's KYC record... | Y | 65(2) | 65(2) | 1.00 | 1.00 | full | 2530 | 1.00 | 1.00 | full | 2530 |
| 6 | What ownership thresholds define a Beneficial Owner for a company v... | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2493 | 1.00 | 1.00 | full | 2493 |
| 7 | What happens when an account was opened for a minor and the custome... | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 2442 | 1.00 | 1.00 | full | 2442 |
| 8 | How many advance intimations and post-due-date reminders must a ban... | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2405 | 1.00 | 1.00 | full | 2405 |
| 9 | What are the balance and credit caps on a Small Account? | Y | 28(1), 28(2), 28(3), 28 | 28(1), 28(2), 28(3), 28 | 0.75 | 1.00 | full | 2515 | 0.75 | 1.00 | full | 2515 |
| 10 | Can banks debit-freeze a customer's account merely because it filed... | Y | 54, 68(2), 68(3) | 54, 68(2), 68(3) | 0.33 | 1.00 | full | 2560 | 0.33 | 1.00 | full | 2560 |
| 11 | If a customer opens an account in Chennai using a passport showing ... | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 1.00 | 1.00 | full | 2436 | 1.00 | 1.00 | full | 2436 |
| 12 | Under what conditions can a bank rely on CKYCR records instead of r... | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2556 | 0.50 | 1.00 | full | 2556 |
| 13 | How do the rules treat non-face-to-face onboarding via V-CIP versus... | Y | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 0.83 | 1.00 | full | 2461 | 0.83 | 1.00 | full | 2461 |
| 14 | What exact monetary fine (in rupees) does RBI impose on a bank per ... | N | — | — | N/A | N/A | none | 2523 | N/A | N/A | none | 4782 |
| 15 | Does the document specify a minimum CIBIL credit score required to ... | N | — | — | N/A | N/A | none | 2594 | N/A | N/A | none | 4876 |
| 16 | How often do banks need to do re-KYC for high, medium, and low risk... | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2323 | 1.00 | 1.00 | full | 2323 |
| 17 | What's the rupee limit where a walk-in customer needs full CDD? | Y | 21(5) | 21 | 1.00 | 0.50 | full | 2042 | 1.00 | 0.50 | full | 2042 |
| 18 | How many years must a bank keep customer ID and transaction records? | Y | 50(1) | 50(1) | 1.00 | 0.50 | full | 2454 | 1.00 | 0.50 | full | 2454 |
| 19 | What's the deadline for uploading a new customer's KYC data to CKYCR? | Y | 65(2) | 65(2) | 1.00 | 1.00 | full | 2517 | 1.00 | 1.00 | full | 2517 |
| 20 | What % ownership makes someone a BO in a company vs an unincorporat... | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2482 | 1.00 | 1.00 | full | 2482 |
| 21 | What KYC steps are needed when a minor account holder turns 18? | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 2614 | 1.00 | 1.00 | full | 2614 |
| 22 | How many notices before and reminders after the re-KYC due date mus... | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2416 | 1.00 | 1.00 | full | 2416 |
| 23 | What are the balance, annual credit, and monthly withdrawal caps on... | Y | 28 | 28 | 1.00 | 1.00 | full | 2577 | 1.00 | 1.00 | full | 2577 |
| 24 | Can a bank freeze an account just for filing an STR, or when can it... | Y | 54, 68(2) | 54, 68(2) | 1.00 | 1.00 | full | 2559 | 1.00 | 1.00 | full | 2559 |
| 25 | How long do customers have to submit an updated OVD at onboarding v... | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 1.00 | 1.00 | full | 2477 | 1.00 | 1.00 | full | 2477 |
| 26 | When can a bank download CKYCR records instead of collecting fresh ... | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2547 | 0.50 | 1.00 | full | 2547 |
| 27 | How is V-CIP treated compared to non-V-CIP non-face-to-face onboard... | Y | 5(2)(xvi), 44(1) | 5(2)(xvi), 44(1) | 1.00 | 0.29 | full | 2551 | 1.00 | 0.29 | full | 2551 |
| 28 | periodic KYC updation intervals | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2264 | 1.00 | 1.00 | full | 2264 |
| 29 | walk-in customer CDD threshold | Y | 5(2)(v), 21(2), 21(5) | 5(2)(v), 21 | 0.50 | 0.50 | full | 2502 | 0.50 | 0.50 | full | 2502 |
| 30 | record retention period | Y | 50(1), 50(2) | 50(1), 50(2) | 1.00 | 0.40 | full | 2238 | 1.00 | 0.40 | full | 2238 |
| 31 | Aadhaar OTP e-KYC 1 year limit | Y | 25(6), 25(7) | 25(6), 25(7) | 1.00 | 1.00 | full | 2579 | 1.00 | 1.00 | full | 2579 |
| 32 | CKYCR upload deadline | Y | 65(2) | 65(2) | 1.00 | 1.00 | full | 2531 | 1.00 | 1.00 | full | 2531 |
| 33 | beneficial owner threshold | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2118 | 1.00 | 1.00 | full | 2118 |
| 34 | minor turning major KYC | Y | 42(3)(v) | 42(3)(v) | 1.00 | 1.00 | full | 2292 | 1.00 | 1.00 | full | 2292 |
| 35 | periodic KYC advance notices and reminders | Y | 42(7) | 42(7) | 1.00 | 1.00 | full | 2386 | 1.00 | 1.00 | full | 2386 |
| 36 | small account limits | Y | 28(1), 28(2), 28(3), 28 | 28(1), 28(2), 28(3), 28 | 1.00 | 1.00 | full | 2485 | 1.00 | 1.00 | full | 2485 |
| 37 | STR filing account freeze | Y | 54, 68(2), 68(3) | 54, 68(2), 68(3) | 0.33 | 1.00 | full | 2500 | 0.33 | 1.00 | full | 2500 |
| 38 | deemed OVD address update timeline | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 0.50 | 1.00 | full | 2266 | 0.50 | 1.00 | full | 2266 |
| 39 | CKYCR reliance and verification responsibility | Y | 23, 65(10) | 23, 65(10) | 0.50 | 1.00 | full | 2522 | 0.50 | 1.00 | full | 2522 |
| 40 | V-CIP vs non-face-to-face onboarding | Y | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 5(2)(xvi), 44(1), 44(2), 44(3), 44(6), 44 | 0.83 | 0.86 | full | 2481 | 0.83 | 0.86 | full | 2481 |
| 41 | re-KYC frequency high medium low risk | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2266 | 1.00 | 1.00 | full | 2266 |
| 42 | debit hold suspicious transaction SOP | Y | 68(2), 68(3) | 68(2), 68(3) | 1.00 | 0.22 | full | 2349 | 1.00 | 0.22 | full | 2349 |

## Disagreements (Recall Delta >= 0.5)

_No questions had a recall disagreement of 0.5 or more across modes._
