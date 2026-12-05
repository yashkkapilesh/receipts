"""The till receipt shared by the HTML report, the SVG card and the terminal.

Everything here is pure and deterministic: the same report always produces the same finding,
the same receipt number and the same barcode.
"""

from __future__ import annotations

import base64
import hashlib
from functools import lru_cache
from importlib import resources

from ..models import LABELS, UNSUPPORTED, Report
from .common import COLORS, number_mismatches

# Signature colour (pale pink counter the receipt sits on) and the four class colours.
PINK = "#FFD6E0"
INK = "#111111"
INK_2 = "#555555"
CLASS_COLORS = COLORS

SANS = ('"Schibsted Grotesk", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, '
        'sans-serif')
MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'

# Average advance widths in em, used to fit text without a layout engine.
SANS_EM = {400: 0.50, 500: 0.52, 700: 0.55, 800: 0.56, 900: 0.58}
MONO_EM = 0.6  # JetBrains Mono is exactly 600/1000 per glyph


# --------------------------------------------------------------------------- words


def pct(value: float) -> int:
    return round(value)


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def finding(report: Report) -> str:
    """The report's main finding, used as the title of every surface."""
    s = report.score
    if s.total == 0:
        return "No claims to check"
    if s.backed == s.total:
        return "Every claim has receipts" if s.total > 1 else "The only claim has receipts"
    if s.backed == 0:
        if s.total == 1:
            return "The only claim has no receipts"
        return f"None of the {s.total} claims have receipts"
    return f"{pct(s.score)}% of claims have receipts"


def hero(report: Report) -> str:
    """The number set large next to :func:`finding_tail`."""
    return "0" if report.score.total == 0 else f"{pct(report.score.score)}%"


def finding_tail(report: Report) -> str:
    """The finding without its leading number (for layouts that set the number large)."""
    text = finding(report)
    if report.score.total == 0:
        return "claims to check"
    prefix = f"{pct(report.score.score)}% "
    return text[len(prefix):] if text.startswith(prefix) else text


def context(report: Report) -> str:
    """One plain sentence of context under the finding."""
    s = report.score
    title = report.document.title or report.document.path or "this document"
    if s.total == 0:
        return (f"receipts found no factual claims in “{title}”: no numbers, user needs, "
                "predictions or comparisons to back up.")
    noun = "claim" if s.total == 1 else "claims"
    verb = "is" if s.backed == 1 else "are"
    first = (f"{s.backed} of {s.total} {noun} in “{title}” {verb} backed by a source that "
             "checks out.")
    unsupported = s.counts.get(UNSUPPORTED, 0)
    wrong = number_mismatches(report)
    if not unsupported:
        return first
    second = f" {_plural(unsupported, 'claim has', 'claims have')} no receipt"
    if wrong:
        second += (f", {wrong} of them because the number differs from the source"
                   if unsupported > 1 else ", because the number differs from the source")
    return first + second + "."


# --------------------------------------------------------------------------- text fitting


def truncate(text: str, max_chars: int) -> str:
    """Collapse whitespace and cut to ``max_chars`` with an ellipsis."""
    text = " ".join(str(text).split())
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    if max_chars == 1:
        return "…"
    return text[: max_chars - 1].rstrip() + "…"


def text_width(text: str, size: float, weight: int = 400, mono: bool = False) -> float:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return len(text) * size * em


def chars_for(width: float, size: float, weight: int = 400, mono: bool = False) -> int:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return max(1, int(width // (size * em)))


def wrap(text: str, max_chars: int, max_lines: int) -> list[str]:
    """Greedy word wrap into at most ``max_lines`` lines; overflow ends in an ellipsis."""
    lines: list[str] = []
    cur = ""
    for word in str(text).split():
        cand = f"{cur} {word}" if cur else word
        if len(cand) <= max_chars:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        cur = word if len(word) <= max_chars else truncate(word, max_chars)
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        # Greedy wrapping guarantees the joined tail is longer than one line.
        lines = [*lines[: max_lines - 1], truncate(" ".join(lines[max_lines - 1:]), max_chars)]
    return lines or [""]


def fit_headline(text: str, width: float, sizes: tuple[int, ...], max_lines: int,
                 weight: int = 800) -> tuple[int, list[str]]:
    """Pick the largest size at which ``text`` fits in ``max_lines`` lines of ``width`` px.

    Falls back to the smallest size with the last line ellipsized.
    """
    for size in sizes:
        n = chars_for(width, size, weight)
        lines = wrap(text, n, max_lines + 1)
        if len(lines) <= max_lines and not lines[-1].endswith("…"):
            return size, lines
    size = sizes[-1]
    return size, wrap(text, chars_for(width, size, weight), max_lines)


# --------------------------------------------------------------------------- receipt number


def doc_hash(report: Report) -> str:
    """sha256 of the document's content (not its path): the receipt number and barcode."""
    h = hashlib.sha256()
    for block in report.document.blocks:
        h.update(block.kind.encode())
        h.update(b"\0")
        h.update(block.text.encode("utf-8", "replace"))
        h.update(b"\n")
    for s in report.document.sentences:
        h.update(s.raw.encode("utf-8", "replace"))
        h.update(b"\n")
    return h.hexdigest()


def receipt_number(report: Report) -> str:
    """'3F9A 21C0 7BE4 99D2': the first 16 hex digits of the document hash, grouped."""
    hx = doc_hash(report)[:16].upper()
    return " ".join(hx[i:i + 4] for i in range(0, 16, 4))


def barcode(hex_digest: str, nbytes: int = 18) -> tuple[list[tuple[int, int]], int]:
    """Bars drawn from a hex digest: ``([(x, width), ...], total_units)``.

    Each byte becomes two bars and two gaps of 1 to 3 units, between guard bars, so the same
    document always prints the same barcode.
    """
    data = bytes.fromhex(hex_digest[: nbytes * 2].ljust(nbytes * 2, "0"))
    bars: list[tuple[int, int]] = []
    x = 0

    def bar(w: int, gap: int) -> None:
        nonlocal x
        bars.append((x, w))
        x += w + gap

    bar(2, 1)
    bar(1, 1)  # start guard
    for b in data:
        bar(1 + (b >> 6 & 3) % 3, 1 + (b >> 4 & 3) % 3)
        bar(1 + (b >> 2 & 3) % 3, 1 + (b & 3) % 3)
    bar(1, 1)
    bar(2, 0)  # end guard
    return bars, x


def barcode_rects(hex_digest: str, x0: float, y0: float, width: float, height: float,
                  fill: str = INK) -> str:
    """SVG ``<rect>`` elements for the barcode scaled into the given box."""
    bars, total = barcode(hex_digest)
    unit = width / total
    return "".join(
        f'<rect x="{x0 + bx * unit:.2f}" y="{y0:.2f}" width="{bw * unit:.2f}" '
        f'height="{height:.2f}" fill="{fill}"/>' for bx, bw in bars)


def class_rows(report: Report) -> list[tuple[str, int]]:
    return [(label, report.score.counts.get(label, 0)) for label in LABELS]


# --------------------------------------------------------------------------- fonts


@lru_cache(maxsize=4)
def _font_b64(name: str) -> str:
    data = resources.files("prd_receipts").joinpath("assets", "fonts", name).read_bytes()
    return base64.b64encode(data).decode("ascii")


def font_face_css(mono: bool = True) -> str:
    """``@font-face`` rules with the bundled OFL fonts embedded as data URIs."""
    css = ("@font-face{font-family:\"Schibsted Grotesk\";font-style:normal;"
           "font-weight:400 900;font-display:swap;src:url(data:font/woff2;base64,"
           f"{_font_b64('schibsted-grotesk.woff2')}) format(\"woff2\")}}")
    if mono:
        css += ("@font-face{font-family:\"JetBrains Mono\";font-style:normal;"
                "font-weight:400 700;font-display:swap;src:url(data:font/woff2;base64,"
                f"{_font_b64('jetbrains-mono.woff2')}) format(\"woff2\")}}")
    return css
