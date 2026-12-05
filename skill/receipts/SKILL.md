---
name: receipts
description: Evidence-grades a PRD, spec, strategy doc or business case. Tags every claim as Evidence, Assumption, Opinion or Unsupported, links it to a quote, metric or ticket in a research folder, flags wrong numbers and fake quotes, and computes an "Evidence Score: N% backed" badge. Use when asked to "show me the receipts", fact-check or evidence-audit a PRD, find unsupported claims, check whether numbers in a doc match the research, score how data-driven a spec is, or add an evidence badge.
---

# receipts: evidence-graded PRDs

The score comes from a deterministic CLI. Do not invent labels or a score yourself:
run the tool, then add your commentary on top.

## 1. Run the CLI (deterministic, local, no API key)

```bash
# install once (stdlib only)
pip install prd-receipts            # or: pipx install prd-receipts

# grade a PRD against a research folder (.md .txt .csv .vtt .srt .json)
receipts path/to/PRD.md --evidence path/to/research --rewrite-suggestions -f json -o /tmp/receipts.json
receipts path/to/PRD.md --evidence path/to/research --out-dir receipts-report   # HTML, MD, SVG card, SARIF, badge
```

- No research folder? Run without `--evidence`; explicit citations are still detected but
  cannot be verified, so say that in your summary.
- Want to see it work first? `receipts --demo`.
- Exit code 1 only happens with `--fail-under` / `--max-unsupported` (CI gate).

## 2. Read the JSON

`score.evidence_score` (backed / total claims), `score.weighted_score` (Problem/Goals
claims weigh 2x), and per-claim `label`, `rule` (why), `links` (file:line + snippet),
`issues` (e.g. "number not found in source"), `suggestion`.

## 3. Write the commentary (your value-add)

Lead with the badge line: `Evidence Score: N% backed (X/Y claims)`. Then:

1. **Critical gaps**: Unsupported claims with `importance: high` (Problem, Goals, TL;DR).
   Quote each claim exactly and say what evidence would settle it.
2. **Wrong numbers and quotes** (`number-not-in-source`, `quote-not-verbatim`,
   `citation-not-found`): show the claimed value vs what the source says (file:line).
3. **Assumptions to test**: pick the 3 riskiest; propose the cheapest test and a
   success threshold.
4. **Where to look**: for Unsupported claims with a `suggested` link, point the author
   to that file.
5. Offer the rewrite suggestions verbatim where useful.

Rules: be neutral, critique the document not the author ("an Assumption label is a to-do,
not an insult"). Never upgrade a claim to Evidence without a locatable source. Never
change the CLI's score; if you disagree with a label, say so and explain why.

## Fallback if the CLI is not installed and cannot be installed

Do the same pipeline by hand and say clearly that the result is a manual estimate:
1. Split the doc into sentences (skip headings, code, requirements, non-goals).
2. A sentence is a claim if it has a number/percentage, says what users want/need/hate,
   is comparative/superlative, causal ("will increase", "because"), about the market, or
   universal ("everyone", "nobody").
3. Label: Evidence (has a citation you can find in the research, numbers match),
   Assumption (hedged: we believe / likely / should, or an unsourced prediction),
   Opinion (subjective wording or "I think"), otherwise Unsupported.
4. Score = Evidence / total claims. Print the table: `# | line | label | claim | source`.
