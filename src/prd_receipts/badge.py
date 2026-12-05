"""shields.io badge helpers."""

from __future__ import annotations

from urllib.parse import quote


def color_for(score: float) -> str:
    if score >= 80:
        return "brightgreen"
    if score >= 60:
        return "green"
    if score >= 40:
        return "yellow"
    if score >= 20:
        return "orange"
    return "red"


def _esc(part: str) -> str:
    return quote(part.replace("-", "--").replace("_", "__"), safe="")


def badge_url(score: float) -> str:
    pct = f"{round(score)}% backed"
    return f"https://img.shields.io/badge/{_esc('Evidence Score')}-{_esc(pct)}-{color_for(score)}"


def badge_markdown(score: float, link: str = "") -> str:
    img = f"![Evidence Score: {round(score)}% backed]({badge_url(score)})"
    return f"[{img}]({link})" if link else img
