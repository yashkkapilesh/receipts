# 🧾 receipts

**Show me the receipts: an evidence-graded PRD.** For PMs and product leaders who want
every "users want X" and "this will lift retention 20%" tagged **Evidence / Assumption /
Opinion / Unsupported** and linked to the quote, metric or ticket behind it.

[![CI](https://github.com/yashkkapilesh/receipts/actions/workflows/ci.yml/badge.svg)](https://github.com/yashkkapilesh/receipts/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![Evidence Score: 38% backed](https://img.shields.io/badge/Evidence%20Score-38%25%20backed-orange)](examples/output/prd-smart-reminders.receipts.md)

<!-- Demo GIF: record with `vhs docs/demo.tape` (see docs/demo.tape), then uncomment: -->
<!-- ![receipts demo](docs/demo.gif) -->

![Annotated HTML report: every claim highlighted by class](docs/report.png)

## What's New

- **v0.1.0 (2026-12-05)**: first release. CLI, GitHub Action evidence gate, Agent Skill,
  annotated HTML report, SVG share card, Evidence Score badge, numeric-consistency and
  verbatim-quote checks, optional BYOK LLM pass. See [CHANGELOG](CHANGELOG.md).

## Why

PRDs are full of claims with no sources. "Customers hate the current flow." "Email open rates
are 41%." "This will increase retention 20%." Reviewers can't tell which sentences are backed
by research, which are bets, and which are somebody's opinion.

receipts reads your PRD, finds every claim, and checks it against your research folder
(interview notes, metrics CSVs, support ticket exports, call transcripts). Each claim gets a
label, the rule that decided it, and a `file:line` link to its source. Then you get one
number that leaders start asking for:

> **Evidence Score: 38% backed** (8/21 claims) · weighted 42% · 8 unsupported

## Quickstart

```bash
pipx install prd-receipts          # or: pip install prd-receipts   (Python 3.10+, zero dependencies)
receipts --demo                     # keyless demo on the bundled example PRD + research folder
receipts PRD.md --evidence ./research --out-dir receipts-report
open receipts-report/PRD.receipts.html
```

From source:

```bash
git clone https://github.com/yashkkapilesh/receipts && cd receipts
pip install -e .
receipts examples/prd-smart-reminders.md -e examples/research --rewrite-suggestions
# or without installing:
PYTHONPATH=src python -m prd_receipts --demo
```

## Sample output

Real output of `receipts --demo` (excerpt; full run in
[examples/output/](examples/output/prd-smart-reminders.receipts.txt)):

```text
receipts: demo/prd-smart-reminders.md
Evidence Score: 38% backed (8/21 claims) · weighted 42% · 8 unsupported
Evidence: 8  Assumption: 3  Opinion: 2  Unsupported: 8
evidence: demo/research (7 files)

  L9    Assumption  Smart Reminders will increase D30 retention by 20%.
         rule: unsourced-prediction
         ? look in: metrics.csv:4
         → Make it testable: 'We expect Smart Reminders will increase D30 retention by 20%; we will validate this with <metric> by <date>.' Possible source: metrics.csv:4.
  L14   Evidence    Support receives about 140 tickets a month about missed due dates (SUP-1042).
         rule: explicit-citation-verified · source: support-tickets.csv:2
  L17   Unsupported D30 retention for teams that never set a reminder is 18% (source: metrics.csv).
         rule: number-not-in-source · source: metrics.csv:3
         ! number not found in source metrics.csv:3: 18% (source says 22%)
         → Update the number to match the source, or cite the source that contains it. Checked: metrics.csv:3.
  L19   Unsupported Email reminders have a 41% open rate, so email is clearly not the channel.
         rule: number-not-in-source · source: metrics.csv:5
         ! number not found in source metrics.csv:5: 41% (source says 23%)
         → Update the number to match the source, or cite the source that contains it. Checked: metrics.csv:5.
  L28   Evidence    Customers on the October 14 call said the morning digest is the only email they read ever…
         rule: auto-matched · source: call-2026-10-14.vtt:5
         → Backed by call-2026-10-14.vtt:5; add an explicit citation so readers can check it.
  L30   Unsupported Enterprise admins asked for reminder escalation rules (SUP-9999).
         rule: citation-not-found
         ! cited source not found in evidence folder: SUP-9999
         → Add the cited ticket/file to the evidence folder or fix the reference.
  L36   Unsupported Marco, a freelance designer, said "reminders are the only reason I would pay for Pro".
         rule: quote-not-verbatim
         ! quote not found verbatim in evidence: “reminders are the only reason I would pay for Pro”
         ? look in: interviews/interview-07-marco.md:1
         → Paste the exact quote from the transcript/notes and cite the interview id.
```

Hover or Tab onto any highlighted sentence in the HTML report to see its source snippet,
`file:line`, the rule that fired and a rewrite suggestion:

![Hovering a claim shows its source and why it was flagged](docs/tooltip.png)

Every run can also produce a share card ([SVG](examples/output/prd-smart-reminders.receipts.svg))
and a badge for the top of your PRD:

```markdown
![Evidence Score: 38% backed](https://img.shields.io/badge/Evidence%20Score-38%25%20backed-orange)
```

<img src="examples/output/prd-smart-reminders.receipts.svg" alt="Share card: Evidence Score 38% backed" width="600">

## How it works

1. **Parse** `.md`, `.txt` or `.html` into sentences with line numbers. Headings, code,
   tables, requirements (`SHALL`, user stories, `R1:`), targets ("Increase X to Y by Q2"),
   non-goals and appendix/footnote sections are skipped.
2. **Extract claims** deterministically (any rule fires → it's a claim):

   | Rule | Fires on |
   |---|---|
   | `quantity` | `20%`, `3x`, `$1.2M`, `140 tickets`, "half", "from 42 to 31", "dropped by 12" |
   | `user-need` | "users / customers / admins … want, need, hate, forget, said, asked for …" |
   | `comparative` | "faster than", "more … than", best, leading, most requested |
   | `causal` | "will increase/reduce/drive…", because, due to, leads to, "the top reason" |
   | `market` | market, competitors, industry, TAM, analysts, trend |
   | `universal` | everyone, nobody, most users, always, never |
   | `evaluative` | clunky, intuitive, obviously, no-brainer, game-changer … |
   | `stance` / `hedged` | "I think", "in my opinion" / "we believe", "we expect", hypothesis |
   | `quote` | any quoted text of 3+ words |

3. **Link evidence**
   - *Explicit citations*: URLs and links, footnotes (`[^1]`), ticket IDs (`SUP-1042`),
     interview IDs (`interview #3`, `INT-07`), file refs (`metrics.csv:4`), `(source: …)`.
   - *Automatic matching*: stdlib BM25 over passages of your `--evidence` folder
     (`.md` paragraphs, `.csv` rows, `.vtt/.srt` cues, `.json` records). A match needs an
     IDF-weighted term coverage ≥ `--min-match` (default 0.35) and 2+ shared terms.
   - *Numeric consistency*: every number in the claim must appear in the linked passage
     (rounding-aware: 21.6% backs "22%"; `0.22` in a CSV backs "22%"), else
     **"number not found in source"** with what the source actually says.
   - *Quote verification*: quoted text must appear verbatim (case/whitespace-insensitive).
4. **Classify** (first matching rule wins; the rule id is reported):

   | Order | Label | Rule id | When |
   |---|---|---|---|
   | 1 | Evidence | `explicit-citation-verified` | cited source found locally, numbers and quotes match |
   | 1 | Unsupported | `number-not-in-source` / `quote-not-verbatim` / `citation-not-found` | cited source contradicts or is missing |
   | 1 | Evidence | `explicit-citation-external` | URL / named source (not verifiable offline; `--strict` makes it Unsupported) |
   | 2 | Opinion | `first-person-stance` | "I think", "in my view" |
   | 3 | Assumption | `hedged-language` | we believe / likely / expect / should / hypothesis |
   | 4 | Assumption | `assumption-section` | under an "Assumptions" or "Hypotheses" heading |
   | 5 | Assumption | `unsourced-prediction` | "will increase…", "is expected to" with no citation |
   | 6 | Evidence / Unsupported | `verbatim-quote` / `quote-not-verbatim` | quoted text found / not found |
   | 7 | Evidence / Unsupported | `auto-matched(-verified)` / `number-not-in-source` | BM25 match; numbers checked |
   | 8 | Opinion | `evaluative-language` | subjective wording, no numbers |
   | 9 | Unsupported | `no-source` | factual-sounding, nothing backs it |

5. **Score**: `Evidence Score = Evidence claims / all claims`. The **weighted score**
   weighs claims by section importance: Problem / Background / Why / Goals / Metrics ×2,
   TL;DR / Summary ×1.5, other sections ×1, Risks / Open questions / Alternatives ×0.5.
   Badge colors: ≥80 brightgreen, ≥60 green, ≥40 yellow, ≥20 orange, else red.

Same input, same score, every time. No model is involved unless you ask for one.

## CLI

```text
receipts FILE... [-e DIR] [-f text|md|json|html|sarif|svg|badge] [-o FILE] [--out-dir DIR]
                 [--fail-under N] [--fail-metric score|weighted] [--max-unsupported N]
                 [--strict] [--min-match F] [--rewrite-suggestions] [--rules FILE]
                 [--files-from FILE] [--include GLOB] [--summary FILE]
                 [--redact] [--redact-names LIST] [--llm] [--llm-override]
                 [--provider auto|anthropic|openai|ollama] [--model NAME] [--demo]
```

- `--out-dir` writes `<name>.receipts.html/.md/.json/.svg`, `<name>.badge.md`,
  `receipts.sarif` and `summary.json` for every document.
- Exit codes: `0` ok, `1` gate failed (`--fail-under` / `--max-unsupported`), `2` usage or input error.
- `--rewrite-suggestions` adds fixes like *"Add a source or rephrase as an assumption:
  'We believe …'"* and *"Make it testable: 'We expect …; we will validate this with
  &lt;metric&gt; by &lt;date&gt;.'"*.

## GitHub Action: evidence gate on PRDs changed in a PR

```yaml
# .github/workflows/receipts.yml
name: PRD evidence gate
on:
  pull_request:
    paths: ["docs/**/*.md", "research/**"]
permissions:
  contents: read
jobs:
  receipts:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
      - uses: yashkkapilesh/receipts@v0.1.0   # pin to a commit SHA in production
        with:
          paths: "docs/prd/*.md"
          evidence: research
          fail-under: "40"
```

Inputs: `paths`, `evidence`, `fail-under`, `fail-metric`, `max-unsupported`, `changed-only`
(default `true`), `base-ref`, `strict`, `out-dir`, `python-version`, `extra-args`.
Output: `score` (lowest Evidence Score). The action writes a table of scores and the top
unsupported claims to the **job summary**, and all reports (incl. SARIF for code scanning)
to `receipts-report/`. Full example: [examples/github-workflow.yml](examples/github-workflow.yml).

## Use it from your AI agent

The [Agent Skill](skill/receipts/SKILL.md) tells the agent to run the deterministic CLI and
then write commentary (critical gaps, wrong numbers, riskiest assumptions, where to look).

| Harness | Install |
|---|---|
| Claude Code | `cp -r skill/receipts ~/.claude/skills/` |
| Codex CLI | add `skill/receipts/SKILL.md` to your `AGENTS.md` (or reference it from there) |
| Cursor | add `skill/receipts/SKILL.md` as a project rule (`.cursor/rules/receipts.md`) |
| Gemini CLI | reference `skill/receipts/SKILL.md` from your `GEMINI.md` |

Then ask: *"Show me the receipts for docs/prd/checkout.md using ./research."*

## Why not ChatPRD / Dovetail / just asking a chatbot?

ChatPRD and similar writers help you *produce* PRDs; they don't audit where each claim
came from. Dovetail, Productboard and EnjoyHQ are great research repositories, but they
don't read your PRD and tell you which sentences their insights actually support. A chatbot
will happily "fact-check" with a different answer every run and can invent sources.
receipts is a free, local, deterministic linter: same document, same score, every claim
linked to a `file:line` you can open, and wrong numbers caught mechanically. It works
alongside those tools (export your research to `.md/.csv/.json` and point `--evidence` at it).

## Privacy

- Runs entirely on your machine. No login, no telemetry, no network calls by default.
- The HTML report is self-contained, has no JavaScript and loads nothing remote.
- `--llm` is opt-in. It sends **only** the borderline claim sentences (rules `no-source`
  and `evaluative-language`, max 25), their section heading, and evidence **file names**.
  It never sends evidence file contents or the rest of your PRD, and prints exactly what
  it is about to send. Keys come from env vars and are never stored.
- `--redact` masks emails and phone numbers (and `--redact-names "Dana,Marco"`) in
  evidence snippets, reports and the LLM payload.

## Configuration

| Setting | How |
|---|---|
| Evidence folder | `--evidence ./research` (`.md .txt .csv .vtt .srt .json`, ≤2 MiB each) |
| Match strictness | `--min-match 0.35` (raise to reduce automatic links) |
| External citations | `--strict` requires local verification |
| Custom rules | `--rules team-rules.json` (claim / hedge / opinion / non-claim patterns, section weights; see [CONTRIBUTING](CONTRIBUTING.md#rule-packs-without-code)) |
| LLM provider | `ANTHROPIC_API_KEY` (default model `claude-sonnet-5-5`), or `OPENAI_API_KEY` + `OPENAI_BASE_URL` + `--model`, or `OLLAMA_HOST` + `--model`; override the model with `RECEIPTS_MODEL` |
| LLM authority | `--llm` = labelled suggestions only; `--llm-override` lets the LLM relabel borderline claims (never to Evidence) |

## Roadmap

- Google Docs / Notion Chrome extension (highlight claims in place, MV3, no remote code)
- PR comment mode with inline suggestions
- Table-cell claims (baselines in metrics tables)
- Contradiction detection across sources ("interview 3 says the opposite")
- Evidence freshness (flag research older than N months)
- More citation formats out of the box (Linear, Jira URLs, Dovetail highlight links)

## Contributing

Rules are plain regex data, so adding a hedge phrase or a citation format is a 5-minute PR.
See [CONTRIBUTING.md](CONTRIBUTING.md), the [Code of Conduct](CODE_OF_CONDUCT.md) and
[SECURITY.md](SECURITY.md).

## Part of the PM tools family

Free, local-first, deterministic tools for product people:

- [momtest-lint](https://github.com/yashkkapilesh/momtest-lint): grades the interviewer, not the interview: a deterministic Interviewer Score for customer-interview transcripts
- [contradiction-miner](https://github.com/yashkkapilesh/contradiction-miner): research synthesis that surfaces disagreement (tensions backed by verified quotes) instead of averaging it away
- [pulse](https://github.com/yashkkapilesh/pulse): what the internet said about your product in the last 30 days, as a weekly digest
- [churn-autopsy](https://github.com/yashkkapilesh/churn-autopsy): a cause-of-death certificate and coroner's report for every customer you lost
- [interview-copilot](https://github.com/yashkkapilesh/interview-copilot): a quiet Chrome side-panel co-pilot for live interviews, with a coverage heatmap
- [prdroast](https://github.com/yashkkapilesh/prdroast): roast my PRD: a deterministic 12-dimension critic with a shareable score card
- [reqlint](https://github.com/yashkkapilesh/reqlint): ESLint for requirements: 25 EARS/INCOSE rules, SARIF, GitHub Action and VS Code extension
- [spec-bridge](https://github.com/yashkkapilesh/spec-bridge): compiles a PRD into GitHub Spec Kit / OpenSpec specs with EARS criteria and a gap report
- [receipts](https://github.com/yashkkapilesh/receipts): **this repo**
- [edge-oracle](https://github.com/yashkkapilesh/edge-oracle): the unhappy-path generator: turns a user story into a ranked edge-case matrix and Gherkin

If receipts saved you from shipping a PRD built on a wrong number, a ⭐ helps other PMs find it.

## License

[MIT](LICENSE) © 2026 yashkkapilesh
