# Rules Mode Comparison Report

- **Generated:** 2026-12-21 10:46 UTC
- **Modes:** `wiki`
- **Questions planned:** 3
- **Live LLM calls:** 0 | **Cache hits:** 3
- **Mode:** `--rescore` (cache-only; skipped 0 uncached item(s))

## Summary by Mode

| Mode | Questions | Avg Recall | Avg Precision | Unanswerable Pass | Avg Prompt Tokens | P50 Latency (ms) | LLM Calls (live / cache) | Invalid Cites Dropped |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `wiki` | 3 | 83.3% | 100.0% | N/A | 2123.3 | 95.8 | 3 (0 / 3) | 0 |

## Per-Question Comparison

| ID | Question | Ans | Expected Paras | Normalised Expected | wiki Recall | wiki Prec | wiki Cov | wiki Tok |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | What are the periodic KYC updation intervals for high, medium, and ... | Y | 42(1) | 42(1) | 1.00 | 1.00 | full | 2035 |
| 2 | What is the minimum transaction threshold that triggers Customer Du... | Y | 5(2)(v), 21(2), 21(5) | 5(2)(v), 21 | 0.50 | 1.00 | full | 2159 |
| 3 | How long must a bank preserve customer identification and transacti... | Y | 50(1), 50(2) | 50(1), 50(2) | 1.00 | 1.00 | full | 2176 |

## Disagreements (Recall Delta >= 0.5)

_No questions had a recall disagreement of 0.5 or more across modes._
