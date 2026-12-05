# receipts

receipts grades every claim in a PRD as Evidence, Assumption, Opinion or Unsupported and links
it to the quote, metric or ticket behind it. It is for PMs and product leaders who want to know
which sentences in a spec are backed before anyone builds on them.

[![CI](https://github.com/yashkkapilesh/receipts/actions/workflows/ci.yml/badge.svg)](https://github.com/yashkkapilesh/receipts/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![Evidence Score: 38% backed](https://img.shields.io/badge/Evidence%20Score-38%25%20backed-orange)](examples/output/prd-smart-reminders.receipts.md)

![Share card: 38% of claims have receipts, with a till receipt of the claim counts](examples/output/prd-smart-reminders.receipts.svg)

![The HTML report: the finding, the key figures and the receipt with one line per claim](docs/report.png)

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
receipts  demo/prd-smart-reminders.md

38% of claims have receipts
8 of 21 claims in “PRD: Smart Reminders” are backed by a source that checks out.
8 claims have no receipt, 2 of them because the number differs from the source.

  Evidence             8
  Assumption           3
  Opinion              2
  Unsupported          8
  Evidence Score     38%
  Weighted score     42%
  Wrong numbers        2
  Checked against   research (7 files)

  Line  Class        Claim

  L7    Unsupported  Overdue work is the top reason small teams stop using
                     Taskline.
                     rule   no-source
                     fix    Add a source (quote, metric or ticket) or rephrase
                            as an assumption: 'We believe overdue work is the
                            top reason small teams stop using Taskline.'

  L9    Assumption   Smart Reminders will increase D30 retention by 20%.
                     rule   unsourced-prediction
                     look   metrics.csv:4
                     fix    Make it testable: 'We expect Smart Reminders will
                            increase D30 retention by 20%; we will validate this

  ...

  L17   Unsupported  D30 retention for teams that never set a reminder is 18%
                     (source: metrics.csv).
                     rule   number-not-in-source
                     source metrics.csv:3
                     issue  number not found in source metrics.csv:3: 18%
                            (source says 22%)
                     fix    Update the number to match the source, or cite the
                            source that contains it. Checked: metrics.csv:3.
```

In the HTML report, hover a highlighted claim or Tab to it: the source panel shows its source
snippet, `file:line`, the rule that fired and a fix. Each class has its own underline style and a
text tag, so the report does not rely on colour alone. It has no JavaScript and follows your
light or dark setting.

![Hovering a claim shows its source and why it was flagged](docs/tooltip.png)

Every run can also produce the share card at the top of this page
([SVG](examples/output/prd-smart-reminders.receipts.svg), 1200×630, fonts embedded) and a badge
for the top of your PRD:

```markdown
![Evidence Score: 38% backed](https://img.shields.io/badge/Evidence%20Score-38%25%20backed-orange)
```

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
[SECURITY.md](SECURITY.md). To record a terminal demo, run `vhs docs/demo.tape`
([vhs](https://github.com/charmbracelet/vhs)).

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
- [rice-calibrate](https://github.com/yashkkapilesh/rice-calibrate): a forecasting score for PMs
- [hippo-detector](https://github.com/yashkkapilesh/hippo-detector): roadmap provenance for PMs and product ops: tags every roadmap item by where it came from (customer evidence, product data, exec request, competitor parity, tech debt, unknown) with a confidence and the reason, then prints your Roadmap DNA: '38% HiPPO'
- [roadmap-timemachine](https://github.com/yashkkapilesh/roadmap-timemachine): churn analytics for roadmaps
- [statusd](https://github.com/yashkkapilesh/statusd): cross-tool status diffs for PMs and TPMs
- [trace-graph](https://github.com/yashkkapilesh/trace-graph): why does this feature exist?
- [premortem](https://github.com/yashkkapilesh/premortem): a red-team panel for product bets
- [spec-drift](https://github.com/yashkkapilesh/spec-drift): did we build what we specified?
- [decision-ledger](https://github.com/yashkkapilesh/decision-ledger): product decisions vanish into Slack
- [meeting-receipt](https://github.com/yashkkapilesh/meeting-receipt): the cost and outcome of every meeting
- [launch-gate](https://github.com/yashkkapilesh/launch-gate): launch readiness in CI
- [alignment-radar](https://github.com/yashkkapilesh/alignment-radar): do we actually agree?
- [exec-lens](https://github.com/yashkkapilesh/exec-lens): read any PRD or spec through three lenses: a 3-line exec brief, a sales FAQ and a legal/risk view, each line linked to its source paragraph
- [ab-sanity](https://github.com/yashkkapilesh/ab-sanity): would your A/B test survive a stats reviewer?
- [metric-tree](https://github.com/yashkkapilesh/metric-tree): north-star decomposition for PMs
- [post-launch-review](https://github.com/yashkkapilesh/post-launch-review): the post-launch review nobody runs, in one command
- [track-audit](https://github.com/yashkkapilesh/track-audit): tracking plan vs code
- [uat-runner](https://github.com/yashkkapilesh/uat-runner): from acceptance criteria to a recorded UAT run
- [screen2process](https://github.com/yashkkapilesh/screen2process): as-is processes from screen recordings and click logs
- [rules-archaeologist](https://github.com/yashkkapilesh/rules-archaeologist): business rules dug out of legacy code
- [change-impact](https://github.com/yashkkapilesh/change-impact): diff two versions of a BRD or PRD and see which Jira/Linear stories, tests and API endpoints the change reaches
- [pm-wrapped](https://github.com/yashkkapilesh/pm-wrapped): your year in product as eight bold story cards
- [pm-bench](https://github.com/yashkkapilesh/pm-bench): an open benchmark of LLMs on real PM work: 100 tasks across PRD critique, prioritisation, synthesis faithfulness, metric reasoning and requirement quality
- [product-sense-daily](https://github.com/yashkkapilesh/product-sense-daily): a daily product-sense puzzle for PMs
- [pm-interview-gym](https://github.com/yashkkapilesh/pm-interview-gym): mock PM interviews scored like a boxing judge
- [product-md](https://github.com/yashkkapilesh/product-md): product.md: an open standard for a /product/ folder (product, personas, metrics, strategy, decisions) that every agent and PM tool can read

If receipts saved you from shipping a PRD built on a wrong number, a star helps other PMs find it.

## License

[MIT](LICENSE) © 2026 yashkkapilesh

The HTML report and share card embed two fonts under the SIL Open Font License 1.1:
Schibsted Grotesk and JetBrains Mono. Their licences ship next to the font files in
[src/prd_receipts/assets/fonts/](src/prd_receipts/assets/fonts/).
