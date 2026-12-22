# Rules Mode Comparison Report

- **Generated:** 2026-12-22 06:08 UTC
- **Modes:** `wiki`
- **Questions planned:** 7
- **Live LLM calls:** 7 | **Cache hits:** 0

## Summary by Mode

| Mode | Questions | Avg Recall | Avg Precision | Unanswerable Pass | Avg Prompt Tokens | P50 Latency (ms) | LLM Calls (live / cache) | Invalid Cites Dropped |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `wiki` | 7 | 67.9% | 71.4% | N/A | 2162.1 | 20686.5 | 7 (7 / 0) | 0 |

## Per-Question Comparison

| ID | Question | Ans | Expected Paras | Normalised Expected | wiki Recall | wiki Prec | wiki Cov | wiki Tok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 6 | What ownership thresholds define a Beneficial Owner for a company v... | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2546 |
| 9 | What are the balance and credit caps on a Small Account? | Y | 28(1), 28(2), 28(3), 28 | 28(1), 28(2), 28(3), 28 | 0.75 | 1.00 | full | 2729 |
| 11 | If a customer opens an account in Chennai using a passport showing ... | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 1.00 | 1.00 | full | 2590 |
| 12 | Under what conditions can a bank rely on CKYCR records instead of r... | Y | 23, 65(10) | 23, 65(10) | 0.00 | 0.00 | none | 2735 |
| 20 | What % ownership makes someone a BO in a company vs an unincorporat... | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2533 |
| 33 | beneficial owner threshold | Y | 5(1)(iv) | 5(1)(iv) | 1.00 | 1.00 | full | 2002 |
| 38 | deemed OVD address update timeline | Y | 5(1)(xiv), 42(3)(ii) | 5(1)(xiv), 42(3)(ii) | 0.00 | 0.00 | error | 0 |

## Disagreements (Recall Delta >= 0.5)

_No questions had a recall disagreement of 0.5 or more across modes._
