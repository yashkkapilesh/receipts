# Changelog

## Unreleased

- Add a script-free report section index, keyboard skip link, mobile navigation, print styles, and explicit table header scope.

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- Redesigned every visual surface around a till receipt on a pale pink counter: the HTML
  report (finding as the title, a receipt with one line per claim and margin notes, fixes
  grouped by what is wrong, a source panel that follows hover and keyboard focus, dark mode),
  the 1200×630 share card and the terminal output (80 columns, NO_COLOR respected).
- Bundled Schibsted Grotesk and JetBrains Mono (SIL OFL 1.1), embedded in HTML and SVG.
- Removed emoji from outputs and the job summary.

## [0.1.0] - 2026-12-05

### Added
- `receipts` CLI (Python 3.10+, standard library only): parses `.md`, `.txt` and `.html`
  PRDs into line-numbered sentences, skipping headings, code, requirements and non-goals.
- Deterministic claim extraction: quantities, user needs, comparatives/superlatives, causal
  and market claims, universal language, evaluative language, stance and hedges.
- Evidence linking: explicit citations (URLs, footnotes, ticket IDs, interview IDs, file
  references, `(source: …)`) plus automatic BM25 matching against an `--evidence` folder
  (`.md .txt .csv .vtt .srt .json`).
- Numeric-consistency check ("number not found in source") and verbatim quote verification.
- Classification into Evidence / Assumption / Opinion / Unsupported, each with the rule that fired.
- Evidence Score (backed / total) and weighted score (Problem, Goals and TL;DR claims weigh more).
- Outputs: terminal, Markdown, JSON, annotated HTML (no JavaScript, strict CSP), SARIF,
  SVG share card, shields.io badge; `--out-dir` writes them all.
- `--rewrite-suggestions`, `--strict`, `--min-match`, `--rules` (JSON rule packs),
  `--redact` / `--redact-names`.
- CI gating: `--fail-under`, `--fail-metric`, `--max-unsupported`, `--files-from`, `--include`,
  `--summary` (GitHub job summary).
- Optional BYOK LLM pass (`--llm`, `--llm-override`) for borderline claims via Anthropic,
  OpenAI-compatible or Ollama endpoints; LLM decisions are labelled and can never grant Evidence.
- Composite GitHub Action (`action.yml`) that grades PRDs changed in a pull request.
- Agent Skill (`skill/receipts/SKILL.md`), keyless demo (`receipts --demo`), example PRD,
  research folder and committed outputs.

[Unreleased]: https://github.com/yashkkapilesh/receipts/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/yashkkapilesh/receipts/releases/tag/v0.1.0
