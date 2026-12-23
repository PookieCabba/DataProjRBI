# Wiki Schema & Agent Instructions (`wiki/AGENTS.md`)

This wiki follows the **Karpathy LLM Wiki pattern**: a curated, interlinked, human- and agent-readable knowledge base compiled from immutable raw regulatory sources (the RBI KYC Directions 2025 chunk store in `data/circular/chunks.jsonl` and its exported chapter files in `data/circular/chunks/*.md`).

Every agent or human editing this wiki **must** follow the schema and rules below.

---

## 1. Directory Layout

```text
wiki/
├── AGENTS.md        # This schema and operating contract
├── index.md         # Master catalogue of all wiki pages, grouped by type
├── log.md           # Append-only chronological change log
├── topics/          # Regulatory concept & rule pages (type: topic)
├── data/            # Structured reference tables, thresholds, mappings (type: data)
└── answers/         # Synthesised answers to recurring compliance questions (type: answer)
```

> Future `source-summary` pages (chapter or annex summaries) may be placed in `wiki/sources/` when created and must be listed in `wiki/index.md`.

---

## 2. Page Types

Every wiki page (all `.md` files under `wiki/` except `AGENTS.md`, `index.md`, and `log.md`) must declare one of four types in its YAML frontmatter:

| `type` | Folder | Purpose |
| --- | --- | --- |
| `topic` | `wiki/topics/` | Deep-dive synthesis of a regulatory rule, obligation, or concept (e.g., periodic KYC updation). |
| `data` | `wiki/data/` | Structured reference datasets, threshold tables, risk-tier schedules, or schema-to-rule mappings. |
| `answer` | `wiki/answers/` | Reusable, citation-backed answer to a specific compliance or operational question. |
| `source-summary` | `wiki/sources/` | High-level summary of a single chapter, annex, or amendment in the raw circular. |

---

## 3. Required YAML Frontmatter

Every wiki page must begin with a valid YAML frontmatter block delimited by `---`:

```yaml
---
title: Periodic Updation of KYC
type: topic
summary: Risk-based periodic KYC updation frequencies and Board-approved policy requirements for commercial banks.
sources:
  - Para 42(1)
related: []
updated: 2026-12-21
---
```

### Field Specification

- `title` *(required, string)*: Human-readable page title.
- `type` *(required, enum)*: Exactly one of `topic`, `data`, `answer`, `source-summary`.
- `summary` *(required, single-line string)*: Concise one-line summary (no embedded newlines). Used in `wiki/index.md`.
- `sources` *(required, non-empty list of strings)*: Canonical Para paths from the chunk store that ground this page, formatted like `'Para 42(1)'` (or `'Annex-I 5.1(i)'`, `'Introduction'` for non-numbered chunks). Every entry must exist in `data/circular/chunks.jsonl`.
- `related` *(required, list of strings)*: List of relative links to other wiki pages (e.g., `topics/periodic-kyc-updation.md` or `../data/kyc-thresholds.md`). Use `[]` when no related pages exist yet. Every link must resolve to an existing wiki page.
- `updated` *(required, date)*: Last modification date in ISO format `YYYY-MM-DD`.

---

## 4. Body Sections

Use clear, consistent Markdown sections after the `# <title>` heading:

### `topic` pages
1. `## Overview` — High-level regulatory mandate and scope.
2. `## Key Provisions` — Concrete rules, obligations, timelines, and thresholds.
3. `## Governance & Documentation` *(or `## Conditions & Exceptions`)* — Board approvals, carve-outs, or conditional rules when stated in sources.
4. `## Sources` — Bullet list of cited Para paths and page numbers.

### `data` pages
1. `## Overview` — What structured data or mapping this page captures.
2. `## Reference Table` — Markdown table(s) with per-row or per-claim Para citations.
3. `## Sources` — Bullet list of cited Para paths and page numbers.

### `answer` pages
1. `## Question` — The exact question addressed.
2. `## Direct Answer` — Concise, cited conclusion.
3. `## Supporting Provisions` — Detailed reasoning with inline Para citations.
4. `## Sources` — Bullet list of cited Para paths and page numbers.

### `source-summary` pages
1. `## Scope` — Chapter/annex covered and page span.
2. `## Key Takeaways` — Bulleted summary with inline Para citations.
3. `## Sources` — Bullet list of cited Para paths and page numbers.

---

## 5. Citation Format

Every factual claim in the body must carry an inline Para citation in the exact format:

- Single page: `[Para 42(1), p. 42]`
- Page range: `[Para 42(3)(ii), pp. 42-43]`
- Non-numbered chunk: `[Introduction, p. 3]` or `[Annex-I 5.1(i), p. 79]`

Every cited Para path (both in frontmatter `sources` and inline `[Para ..., p. ...]` citations) **must** exist in `data/circular/chunks.jsonl`.

---

## 6. Non-Negotiable Rules

1. **Never state a fact without a Para citation.** Every regulatory requirement, threshold, deadline, or definition written in a wiki page must be directly supported by an inline citation like `[Para 42(1), p. 42]` from the chunk store. Do not infer, extrapolate, or add uncited background knowledge. The one exception is `wiki/data/bank-terms.md`: its SQL mappings are project conventions, so only its `KYC Rule` column carries citations. After editing that page, run `venv/bin/python scripts/build_glossary.py`; never edit `llm/glossary.md` by hand.
2. **Never edit raw sources.** Files under `data/circular/` (including `kyc_directions_2025.pdf`, `chunks.jsonl`, `pages.jsonl`, and exported `data/circular/chunks/*.md`) are strictly read-only inputs. Never modify them when editing the wiki.
3. **Update `wiki/index.md` on every change.** Whenever a page is added, renamed, deleted, or its summary/source count changes, update `wiki/index.md` so it catalogues every wiki page and nothing else.
4. **Append to `wiki/log.md` on every change.** `wiki/log.md` is strictly append-only. Never rewrite or delete prior entries. Every change appends a new heading in the format:
   ```markdown
   ## [YYYY-MM-DD] ingest | <title>
   ```
   (Use `ingest` for newly ingested pages, or `update` / `lint` / `remove` for subsequent maintenance.)
5. **Keep the wiki lint-clean.** After any edit, run `venv/bin/python scripts/wiki_lint.py` and fix all reported issues before committing.
