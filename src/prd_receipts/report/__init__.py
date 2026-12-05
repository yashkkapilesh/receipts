"""Output renderers: text, Markdown, JSON, HTML, SARIF, SVG share card, badge."""

from __future__ import annotations

from ..models import Report
from .card import render_svg
from .html import render_html
from .jsonout import render_json, to_dict
from .markdown import render_markdown, render_summary
from .sarif import render_sarif
from .text import render_text

FORMATS = ("text", "md", "json", "html", "sarif", "svg", "badge")


def render(report: Report, fmt: str, color: bool = False) -> str:
    from ..badge import badge_markdown

    if fmt == "text":
        return render_text(report, color=color)
    if fmt == "md":
        return render_markdown(report)
    if fmt == "json":
        return render_json(report)
    if fmt == "html":
        return render_html(report)
    if fmt == "sarif":
        return render_sarif([report])
    if fmt == "svg":
        return render_svg(report)
    if fmt == "badge":
        return badge_markdown(report.score.score) + "\n"
    raise ValueError(f"unknown format: {fmt}")


__all__ = ["FORMATS", "render", "render_html", "render_json", "render_markdown", "render_sarif",
           "render_summary", "render_svg", "render_text", "to_dict"]
