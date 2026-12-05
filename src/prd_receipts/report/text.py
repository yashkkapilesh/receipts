"""Terminal output: the finding in bold, a short receipt of counts, then every claim.

Fits 80 columns, aligns every column, and uses colour only when asked (``color=True``):
the headline number in the signature pink and the class word in its class colour.
"""

from __future__ import annotations

import textwrap

from ..models import LABELS, Report
from .common import hint_of, llm_tag, number_mismatches, source_of
from .receipt import context, finding, pct

WIDTH = 80
_CLASS_ANSI = {"Evidence": "32", "Assumption": "33", "Opinion": "35", "Unsupported": "31"}
_PINK = "38;5;211"
_INDENT = 21  # "  L123  Unsupported  " -> claim text starts here
_LABEL_W = 7  # detail labels: "rule", "source", "fix" ...


def _wrap(text: str, width: int) -> list[str]:
    return textwrap.wrap(" ".join(text.split()), width, break_long_words=True,
                         break_on_hyphens=False) or [""]


def render_text(report: Report, color: bool = False) -> str:
    def sgr(code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if color else text

    s = report.score
    title = finding(report)
    num = f"{pct(s.score)}%"
    if color and title.startswith(num):
        head = sgr("1;" + _PINK, num) + sgr("1", title[len(num):])
    else:
        head = sgr("1", title)

    lines = [f"receipts  {report.document.path}", "", head]
    lines.extend(_wrap(context(report), WIDTH))
    lines.append("")

    # A small receipt of the counts, right-aligned like a till.
    counts = [(label, str(s.counts.get(label, 0))) for label in LABELS]
    counts += [("Evidence Score", f"{pct(s.score)}%"), ("Weighted score", f"{pct(s.weighted)}%"),
               ("Wrong numbers", str(number_mismatches(report)))]
    for label, value in counts:
        lines.append(f"  {label:<18}{value:>4}")
    checked = (f"{report.evidence_dir} ({report.evidence_files} files)" if report.evidence_dir
               else "none (pass --evidence ./research to verify claims)")
    lines.append(f"  {'Checked against':<18}{checked}")

    if report.claims:
        lines.extend(["", f"  {'Line':<6}{'Class':<13}Claim"])
    text_w = WIDTH - _INDENT
    detail_w = text_w - _LABEL_W
    for c in report.claims:
        lines.append("")
        body = _wrap(c.text, text_w)
        label = sgr(_CLASS_ANSI[c.label], f"{c.label:<11}")
        lines.append(f"  {'L' + str(c.line):<6}{label}  {body[0]}")
        lines.extend(" " * _INDENT + rest for rest in body[1:])

        details: list[tuple[str, str]] = [("rule", c.rule)]
        src = source_of(c)
        if src:
            details.append(("source", src))
        details.extend(("issue", issue) for issue in c.issues)
        hint = hint_of(c)
        if hint and not src:
            details.append(("look", hint))
        if c.llm:
            details.append(("model", f"{llm_tag(c)}: {c.llm.get('reason', '')}"))
        if c.suggestion:
            details.append(("fix", c.suggestion))
        for key, value in details:
            wrapped = _wrap(value, detail_w)
            key_txt = sgr("33", f"{key:<{_LABEL_W}}") if key == "issue" and color else \
                f"{key:<{_LABEL_W}}"
            lines.append(" " * _INDENT + key_txt + wrapped[0])
            lines.extend(" " * (_INDENT + _LABEL_W) + rest for rest in wrapped[1:])
    if report.llm_note:
        lines.append("")
        lines.extend(_wrap(report.llm_note, WIDTH))
    return "\n".join(lines) + "\n"
