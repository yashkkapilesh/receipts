"""Rendering logic for the receipt, the share card, the HTML report and the terminal."""

import re

from prd_receipts.report import render
from prd_receipts.report.receipt import (
    barcode,
    context,
    doc_hash,
    finding,
    finding_tail,
    fit_headline,
    hero,
    receipt_number,
    truncate,
    wrap,
)

from helpers import grade

MIXED = ("# PRD: Test\n\n## Problem\n\nCompetitors already ship this feature.\n\n"
         "We believe users want it.\n")
EMOJI = re.compile("[\U0001F000-\U0001FFFF☀-➿]")


def test_truncate_and_wrap_fit_their_limits():
    assert truncate("short", 10) == "short"
    assert truncate("a  very   long title here", 10) == "a very lo…"
    assert len(truncate("x" * 50, 12)) == 12
    lines = wrap("of claims have receipts in this document today", 14, 2)
    assert len(lines) == 2 and all(len(line) <= 14 for line in lines)
    assert lines[-1].endswith("…")
    assert wrap("fits on one", 20, 2) == ["fits on one"]
    assert all(len(line) <= 8 for line in wrap("supercalifragilistic word", 8, 3))


def test_fit_headline_shrinks_before_ellipsizing():
    size, lines = fit_headline("of claims have receipts", 560, (56, 52, 48), 2)
    assert size == 56 and len(lines) == 2 and not lines[-1].endswith("…")
    size, lines = fit_headline("word " * 60, 560, (56, 52, 48), 2)
    assert size == 48 and len(lines) == 2 and lines[-1].endswith("…")


def test_finding_wording():
    r = grade(MIXED)
    assert finding(r) == "0% of claims have receipts" or finding(r).startswith("None of the")
    assert finding(grade("# T\n\nJust notes here.\n")) == "No claims to check"
    one = grade("Competitors already ship this feature.\n")
    assert finding(one) == "The only claim has no receipts"
    assert "0 of 1 claim in" in context(one) and "is backed" not in context(one)
    assert hero(grade("# T\n\nJust notes.\n")) == "0"
    assert finding_tail(grade("# T\n\nJust notes.\n")) == "claims to check"


def test_receipt_number_and_barcode_are_deterministic_and_content_based():
    a, b = grade(MIXED), grade(MIXED)
    assert doc_hash(a) == doc_hash(b) and receipt_number(a) == receipt_number(b)
    assert re.fullmatch(r"([0-9A-F]{4} ){3}[0-9A-F]{4}", receipt_number(a))
    assert doc_hash(grade(MIXED + "\nOne more line.\n")) != doc_hash(a)
    bars, total = barcode(doc_hash(a))
    assert bars[0] == (0, 2) and total > 0
    assert all(x + w <= total for x, w in bars)
    assert barcode(doc_hash(a)) == barcode(doc_hash(b))


def test_svg_card_is_full_size_self_contained_and_escaped():
    r = grade('# A very long title with <b>tags</b> & "quotes" that goes on and on and on '
              "well past the width of the card\n\nUsers hate exports.\n")
    svg = render(r, "svg")
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" '
                          'viewBox="0 0 1200 630"')
    assert '<rect width="1200" height="630" fill="#FFD6E0"/>' in svg
    assert "<b>" not in svg and "&amp;" in svg and "…" in svg
    assert "data:font/woff2;base64," in svg and "http://" not in svg.replace(
        "http://www.w3.org/2000/svg", "")
    assert "github.com/yashkkapilesh/receipts" in svg
    assert not EMOJI.search(svg)


def test_html_report_structure_and_accessibility():
    html = render(grade(MIXED), "html")
    assert "font-src data:" in html and "<script" not in html
    assert 'class="till"' in html and "TOTAL BACKED" in html
    assert 'aria-describedby="tip-C1"' in html and 'id="tip-C1"' in html
    assert ".docgrid:has(#C1:hover,#C1:focus) #tip-C1{display:block}" in html
    assert "prefers-color-scheme:dark" in html and "[data-theme=dark]" in html
    assert "Part of the PM tools family" in html
    # every highlighted claim carries a text tag, not colour alone
    assert html.count('aria-describedby="tip-') == html.count('</span><span class="tag ') == 2
    assert not EMOJI.search(html)


def test_terminal_output_fits_80_columns_and_respects_color_flag():
    r = grade(MIXED, rewrite=True)
    plain = render(r, "text")
    assert "\033[" not in plain
    assert all(len(line) <= 80 for line in plain.splitlines())
    assert "of claims have receipts" in plain or "None of the" in plain
    colored = render(r, "text", color=True)
    assert "\033[1m" in colored
    assert not EMOJI.search(plain)
