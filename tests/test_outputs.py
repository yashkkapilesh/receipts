import json

from prd_receipts.badge import badge_url, color_for
from prd_receipts.report import render, render_sarif, render_summary

from helpers import grade

XSS = '## Problem\n\nUsers hate <script>alert(1)</script> "<img src=x onerror=alert(1)>" a lot.\n'


def test_badge_snippet():
    assert badge_url(34) == "https://img.shields.io/badge/Evidence%20Score-34%25%20backed-orange"
    assert color_for(85) == "brightgreen" and color_for(5) == "red"


def test_html_is_escaped_and_has_csp():
    html = render(grade(XSS), "html")
    assert "<script>alert" not in html and "<img src=x" not in html
    assert "default-src 'none'" in html
    assert "script-src" not in html  # report needs no JavaScript


def test_svg_is_escaped():
    r = grade("# <b>&evil</b>\n\nUsers hate exports.\n")
    svg = render(r, "svg")
    assert "<b>" not in svg and "&amp;evil" in svg


def test_json_and_sarif_shapes():
    r = grade("Competitors already ship this feature.\n\nWe believe users want it.\n")
    data = json.loads(render(r, "json"))
    assert data["score"]["total"] == 2 and data["claims"][0]["label"] == "Unsupported"
    sarif = json.loads(render_sarif([r]))
    results = sarif["runs"][0]["results"]
    assert {x["level"] for x in results} == {"warning", "note"}
    assert results[0]["locations"][0]["physicalLocation"]["region"]["startLine"] == 1


def test_markdown_and_summary():
    r = grade("Competitors already ship this feature.\n")
    md = render(r, "md")
    assert "Evidence Score: 0% backed" in md and "Competitors" in md
    summary = render_summary([r], fail_under=50)
    assert "below 50%" in summary
