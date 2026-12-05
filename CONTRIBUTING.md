# Contributing to receipts

Thanks for helping make PRDs more honest. Contributions of every size are welcome:
a new hedge phrase, a citation format your company uses, an evidence file type, or a bug
report with a one-line repro.

## Dev setup

```bash
git clone https://github.com/yashkkapilesh/receipts && cd receipts
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
receipts --demo
```

Runtime code must stay **standard library only** (Python 3.10+). `pytest` and `ruff` are
dev-only.

## Run the checks

```bash
ruff check .
python -m pytest -q
# if your change affects output, regenerate the committed examples:
cd examples
receipts prd-smart-reminders.md -e research --rewrite-suggestions --out-dir output -q
receipts prd-smart-reminders.md -e research --rewrite-suggestions --no-color > output/prd-smart-reminders.receipts.txt
```

If the HTML changes, refresh `docs/report.png` and `docs/tooltip.png` (1280×800 at device scale
factor 2, the second with the claim on line 17 hovered) with Playwright or any browser.

The bundled demo (`src/prd_receipts/demo/`) is a copy of `examples/prd-smart-reminders.md`
and `examples/research/`; a test fails if they drift. Copy both when you edit the example.

## Project layout

| Module | What it does |
|---|---|
| `parse.py` | `.md/.txt/.html` → blocks and line-numbered sentences |
| `rules.py` | **All regex rules and section weights** (start here) |
| `citations.py` | Explicit citation detection (URLs, footnotes, tickets, interview IDs, files) |
| `corpus.py` | Evidence folder loading (per file type) and stdlib BM25 |
| `numbers.py` | Number extraction and numeric-consistency checks |
| `engine.py` | Claim extraction → linking → classification → score |
| `suggest.py` | Deterministic rewrite suggestions |
| `llm.py` | Optional BYOK LLM pass |
| `report/` | Text, Markdown, JSON, HTML, SARIF, SVG card |

## How to add a rule

Rules are plain data in `src/prd_receipts/rules.py`:

```python
Rule.make("my-rule-id", "Human description", r"\bregex\b")
```

- **Claim extraction** (`CLAIM_RULES`): makes a sentence count as a claim.
- **Hedges** (`HEDGE_RULES`): makes an unsourced claim an Assumption.
- **Opinion** (`evaluative` / `stance` rules): makes it an Opinion.
- **Non-claims** (`NON_CLAIM_RULES`): sentences that are never claims (requirements, targets).
- **Section weights** (`SECTION_WEIGHTS`): importance by heading keyword; first match wins.

Every rule PR needs a test with at least two sentences that should match and one that
should not (see `tests/test_engine.py`). Keep regexes linear (no nested quantifiers).

### Rule packs without code

Teams can ship their own rules as JSON and load them with `--rules`:

```json
{
  "claim": [{"id": "north-star", "description": "North-star claims", "regex": "\\bnorth star\\b"}],
  "hedge": [{"id": "gut", "regex": "\\bgut says\\b"}],
  "opinion": [{"id": "vibes", "regex": "\\bvibes?\\b"}],
  "non_claim": [{"id": "okr", "regex": "^KR\\d"}],
  "sections": [{"keywords": ["discovery"], "weight": 2.0, "importance": "high"}]
}
```

## How to add a citation format or evidence source

- **Citation format** (e.g. Linear `ENG-123`, Dovetail highlight IDs): add a regex in
  `citations.py` and resolve it in `engine.resolve_citations`.
- **Evidence file type**: add the extension to `EVIDENCE_EXTS` in `corpus.py` and a
  `_passages_<type>` function that returns `Passage(file, line, text)` objects with
  accurate line numbers. Cap sizes and never execute content.

## Pull requests

- Small, focused PRs; describe the before/after label for a sample sentence.
- Update `CHANGELOG.md` under "Unreleased".
- By contributing you agree your work is released under the MIT License and that you
  follow the [Code of Conduct](CODE_OF_CONDUCT.md).
