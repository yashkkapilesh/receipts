# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 0.1.x   | Yes       |
| < 0.1   | No        |

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub private vulnerability reporting:
**Security → Report a vulnerability** on https://github.com/yashkkapilesh/receipts.

- Acknowledgement within **3 business days**.
- Triage and severity assessment within **7 days**.
- Fix or mitigation for high/critical issues targeted within **30 days**, followed by a
  coordinated disclosure and a CHANGELOG entry crediting the reporter (if desired).

## Scope

In scope: the `receipts` CLI and library (`src/prd_receipts`), the generated HTML/SVG/SARIF
reports, the composite GitHub Action (`action.yml`) and the Agent Skill instructions.

Out of scope: vulnerabilities in third-party LLM providers, GitHub-hosted runners, or in
documents/research files that you choose to process.

## Threat model (local-first)

- **Inputs are untrusted.** PRDs and evidence files may come from anyone. receipts never
  executes them: no `eval`/`exec`, no `pickle`, no shell invocation, no YAML loading.
  Files are size-capped (2 MiB per document/evidence file, 50 MiB per evidence folder,
  5,000 files), symlinks and hidden folders in the evidence folder are skipped, and JSON
  flattening is depth- and length-limited.
- **Reports are XSS-safe.** All document- and evidence-derived text is HTML-escaped in the
  HTML report and SVG card. The HTML report contains no JavaScript and ships a strict
  Content-Security-Policy (`default-src 'none'; style-src 'unsafe-inline'; img-src data:`).
- **No network by default.** The only network code is the optional `--llm` pass. It sends
  only borderline claim sentences, their section heading and evidence file *names*; it
  requires HTTPS (plain HTTP is allowed only for `localhost`, e.g. Ollama) and has a
  60-second timeout. API keys are read from environment variables and are never written
  to disk, logs or reports.
- **GitHub Action.** Inputs are passed to the shell through environment variables (never
  interpolated into scripts), globbing is disabled, and the action installs receipts from
  its own checkout (no package download). Third-party actions are pinned by commit SHA.
- **Custom rules** (`--rules`) are regular expressions supplied by you; a pathological
  regex can be slow (ReDoS). Only load rule files you trust.
