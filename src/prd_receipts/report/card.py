"""SVG share card (1200x630): the finding on the left, the till receipt on the right.

Self-contained: the bundled OFL fonts are embedded as data URIs, there are no external
images, and every string from the document is escaped and fitted with an ellipsis.
"""

from __future__ import annotations

from html import escape

from ..models import LABELS, UNSUPPORTED, Report
from .common import number_mismatches
from .receipt import (
    CLASS_COLORS,
    INK,
    INK_2,
    MONO,
    PINK,
    SANS,
    barcode_rects,
    chars_for,
    doc_hash,
    finding,
    finding_tail,
    fit_headline,
    font_face_css,
    hero,
    pct,
    receipt_number,
    truncate,
)

W, H, M = 1200, 630, 64
LEFT_W = 560  # text column width
TILL_X, TILL_W = 712, 424  # receipt position and width
TILL_TOP, TILL_BOTTOM = -20, 513
TOOTH = 14  # zig-zag period
PAD = 28  # receipt inner padding


def _e(text: object) -> str:
    return escape(str(text), quote=True)


def _zigzag(x0: float, x1: float, y: float, depth: float, up: bool) -> str:
    """Points of a torn edge from x0 to x1 (left to right)."""
    pts = []
    n = int((x1 - x0) // TOOTH)
    step = (x1 - x0) / n
    for i in range(n + 1):
        x = x0 + i * step
        pts.append(f"{x:.1f},{y:.1f}")
        if i < n:
            pts.append(f"{x + step / 2:.1f},{y - depth if up else y + depth:.1f}")
    return " ".join(pts)


def _paper_path() -> str:
    x0, x1 = TILL_X, TILL_X + TILL_W
    top = f"{x0},{TILL_TOP} {x1},{TILL_TOP}"  # runs off the top edge, out of the printer
    bottom_pts = _zigzag(x0, x1, TILL_BOTTOM - 7, 7, up=False).split(" ")
    bottom = " ".join(reversed(bottom_pts))
    return f"M{top.replace(' ', ' L')} L{bottom.replace(' ', ' L')} Z"


def _mono(x: float, y: float, text: str, size: int = 20, weight: int = 400,
          anchor: str = "start", fill: str = INK) -> str:
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    w = f' font-weight="{weight}"' if weight != 400 else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family=\'{MONO}\' font-size="{size}"{w}'
            f'{a} fill="{fill}">{_e(text)}</text>')


def _dash(y: float) -> str:
    return (f'<line x1="{TILL_X + PAD}" y1="{y}" x2="{TILL_X + TILL_W - PAD}" y2="{y}" '
            f'stroke="{INK}" stroke-width="1.5" stroke-dasharray="7 5"/>')


def _receipt(report: Report) -> str:
    s = report.score
    lx = TILL_X + PAD
    rx = TILL_X + TILL_W - PAD
    cx = TILL_X + TILL_W / 2
    inner = TILL_W - 2 * PAD
    title = truncate(report.document.title or report.document.path, chars_for(inner, 18, mono=True))
    out = [
        f'<path d="{_paper_path()}" fill="#E9A9B9" transform="translate(0 6)"/>',
        f'<path d="{_paper_path()}" fill="#FFFFFF"/>',
        _mono(cx, 62, "RECEIPTS", 28, 700, "middle"),
        _mono(cx, 92, title, 18, anchor="middle", fill=INK_2),
        _dash(112),
    ]
    y = 144
    for label in LABELS:
        n = s.counts.get(label, 0)
        out.append(f'<rect x="{lx}" y="{y - 13}" width="12" height="12" '
                   f'fill="{CLASS_COLORS[label]}"/>')
        out.append(_mono(lx + 24, y, label, 20))
        out.append(_mono(rx, y, str(n), 20, anchor="end"))
        y += 30
    out.append(_dash(y - 10))
    out.append(_mono(lx, y + 20, "Claims", 20))
    out.append(_mono(rx, y + 20, str(s.total), 20, anchor="end"))
    y += 36
    out.append(f'<line x1="{lx}" y1="{y}" x2="{rx}" y2="{y}" stroke="{INK}" stroke-width="1.5"/>')
    out.append(f'<line x1="{lx}" y1="{y + 5}" x2="{rx}" y2="{y + 5}" stroke="{INK}" '
               'stroke-width="1.5"/>')
    out.append(_mono(lx, y + 38, "TOTAL BACKED", 26, 700))
    out.append(_mono(rx, y + 38, f"{pct(s.score)}%", 26, 700, "end"))
    out.append(_mono(lx, y + 68, "Weighted", 20))
    out.append(_mono(rx, y + 68, f"{pct(s.weighted)}%", 20, anchor="end"))
    y += 88
    out.append(_dash(y))
    out.append(barcode_rects(doc_hash(report), lx, y + 14, inner, 48))
    out.append(_mono(cx, y + 90, f"No. {receipt_number(report)}", 16, anchor="middle",
                     fill=INK_2))
    return "".join(out)


def _figure(x: float, value: str, label: str) -> str:
    return (f'<text x="{x}" y="478" font-size="44" font-weight="800" fill="{INK}" '
            f'letter-spacing="-0.5">{_e(value)}</text>'
            f'<text x="{x}" y="506" font-size="20" fill="{INK_2}">{_e(label)}</text>')


def render_svg(report: Report) -> str:
    s = report.score
    big = hero(report)
    tail = finding_tail(report)
    size, lines = fit_headline(tail, LEFT_W, (56, 52, 48), 2)
    doc_title = truncate(report.document.title or report.document.path,
                         chars_for(LEFT_W, 26, 700))
    head_y = 332
    headline = "".join(
        f'<text x="{M}" y="{head_y + i * (size + 4)}" font-size="{size}" font-weight="800" '
        f'fill="{INK}" letter-spacing="-1">{_e(line)}</text>' for i, line in enumerate(lines))
    figs = [
        (f"{s.backed}/{s.total}", "claims backed"),
        (str(s.counts.get(UNSUPPORTED, 0)), "unsupported"),
        (str(number_mismatches(report)), "wrong numbers"),
    ]
    figures = "".join(_figure(M + i * 184, v, lab) for i, (v, lab) in enumerate(figs))
    rules = "".join(f'<line x1="{M + i * 184 - 24}" y1="440" x2="{M + i * 184 - 24}" y2="512" '
                    f'stroke="#E8AEBD" stroke-width="1.5"/>' for i in (1, 2))
    label = f"{finding(report)}: {report.document.title}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{_e(label)}">
<title>{_e(label)}</title>
<style>{font_face_css(mono=True)}</style>
<rect width="{W}" height="{H}" fill="{PINK}"/>
<g font-family='{SANS}'>
<text x="{M}" y="100" font-size="26" font-weight="700" fill="{INK}">{_e(doc_title)}</text>
<text x="{M}" y="266" font-size="150" font-weight="900" fill="{INK}" letter-spacing="-5">{_e(big)}</text>
{headline}
{rules}
{figures}
<text x="{M}" y="{H - M + 8}" font-size="20" fill="{INK}"><tspan font-weight="700">receipts</tspan><tspan dx="16" fill="{INK_2}">Part of the PM tools family</tspan><tspan dx="16" fill="{INK_2}">github.com/yashkkapilesh/receipts</tspan></text>
</g>
{_receipt(report)}
</svg>
"""
