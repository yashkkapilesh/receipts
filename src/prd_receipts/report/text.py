"""Plain terminal output."""

from __future__ import annotations

from ..models import LABELS, Report
from .common import headline, hint_of, llm_tag, source_of

_ANSI = {"Evidence": "32", "Assumption": "33", "Opinion": "35", "Unsupported": "31"}


def render_text(report: Report, color: bool = False) -> str:
    def paint(label: str) -> str:
        tag = f"{label:<11}"
        return f"\033[{_ANSI[label]}m{tag}\033[0m" if color else tag

    lines = [f"receipts: {report.document.path}", headline(report)]
    counts = "  ".join(f"{k}: {report.score.counts.get(k, 0)}" for k in LABELS)
    lines.append(counts)
    if report.evidence_dir:
        lines.append(f"evidence: {report.evidence_dir} ({report.evidence_files} files)")
    else:
        lines.append("evidence: none (pass --evidence ./research to verify claims)")
    lines.append("")
    for c in report.claims:
        text = c.text if len(c.text) <= 90 else c.text[:89] + "…"
        lines.append(f"  L{c.line:<4} {paint(c.label)} {text}")
        src = source_of(c)
        detail = f"         rule: {c.rule}" + (f" · source: {src}" if src else "")
        lines.append(detail)
        for issue in c.issues:
            lines.append(f"         ! {issue}")
        hint = hint_of(c)
        if hint and not src:
            lines.append(f"         ? look in: {hint}")
        if c.llm:
            lines.append(f"         {llm_tag(c)}: {c.llm.get('reason', '')}")
        if c.suggestion:
            lines.append(f"         → {c.suggestion}")
    if report.llm_note:
        lines.extend(["", report.llm_note])
    return "\n".join(lines) + "\n"
