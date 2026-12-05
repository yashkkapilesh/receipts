from __future__ import annotations

from pathlib import Path

from prd_receipts.corpus import Corpus, load_corpus
from prd_receipts.engine import Options, analyze
from prd_receipts.models import Claim, Report
from prd_receipts.parse import parse_markdown

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def write_research(tmp: Path, files: dict[str, str]) -> Corpus:
    for name, text in files.items():
        p = tmp / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return load_corpus(tmp)


def grade(md: str, corpus: Corpus | None = None, **opts: object) -> Report:
    return analyze(parse_markdown(md, "prd.md"), corpus, Options(**opts))  # type: ignore[arg-type]


def only(report: Report) -> Claim:
    assert len(report.claims) == 1, [c.text for c in report.claims]
    return report.claims[0]
