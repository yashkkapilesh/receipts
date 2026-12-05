"""SVG share card (1200x630, no external fonts or images)."""

from __future__ import annotations

from html import escape

from ..badge import color_for
from ..models import LABELS, Report
from .common import COLORS

_BADGE_HEX = {"brightgreen": "#3fb950", "green": "#56d364", "yellow": "#d29922",
              "orange": "#f0883e", "red": "#f85149"}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def _e(text: object) -> str:
    return escape(str(text), quote=True)


def _trunc(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def render_svg(report: Report) -> str:
    s = report.score
    accent = _BADGE_HEX[color_for(s.score)]
    total = s.total or 1
    x = 80.0
    width = 1040.0
    segs = []
    for label in LABELS:
        n = s.counts.get(label, 0)
        if not n:
            continue
        w = width * n / total
        segs.append(f'<rect x="{x:.1f}" y="400" width="{w:.1f}" height="28" '
                    f'fill="{COLORS[label]}"/>')
        x += w
    legend = []
    lx = 80
    for label in LABELS:
        legend.append(
            f'<rect x="{lx}" y="462" width="18" height="18" rx="4" fill="{COLORS[label]}"/>'
            f'<text x="{lx + 28}" y="477" font-size="22" fill="#c9d1d9">{_e(label)} '
            f'{s.counts.get(label, 0)}</text>')
        lx += 260
    unsupported = s.counts.get("Unsupported", 0)
    label_x = 80 + 92 * len(str(round(s.score))) + 175
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630" role="img" aria-label="Evidence Score {round(s.score)}% backed">
<title>Evidence Score: {round(s.score)}% backed</title>
<rect width="1200" height="630" fill="#0d1117"/>
<rect x="0" y="0" width="1200" height="8" fill="{accent}"/>
<g font-family="{FONT}">
<text x="80" y="96" font-size="30" font-weight="700" fill="#8b949e">🧾 Show me the receipts</text>
<text x="80" y="150" font-size="38" font-weight="700" fill="#f0f6fc">{_e(_trunc(report.document.title, 48))}</text>
<text x="80" y="320" font-size="150" font-weight="800" fill="{accent}">{round(s.score)}%</text>
<text x="{label_x}" y="318" font-size="44" font-weight="700" fill="#f0f6fc">backed</text>
<text x="{label_x}" y="262" font-size="24" fill="#8b949e">Evidence Score</text>
<text x="1120" y="250" font-size="26" fill="#c9d1d9" text-anchor="end">{s.backed} of {s.total} claims backed</text>
<text x="1120" y="290" font-size="26" fill="#c9d1d9" text-anchor="end">weighted {round(s.weighted)}%</text>
<text x="1120" y="330" font-size="26" fill="#ff7b72" text-anchor="end">{unsupported} unsupported</text>
<rect x="80" y="400" width="1040" height="28" rx="6" fill="#30363d"/>
{''.join(segs)}
{''.join(legend)}
<text x="80" y="580" font-size="22" fill="#8b949e">receipts · evidence-graded PRDs · github.com/yashkkapilesh/receipts</text>
</g>
</svg>
"""
