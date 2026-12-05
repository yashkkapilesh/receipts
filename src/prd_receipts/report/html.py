"""Self-contained annotated HTML report (no JavaScript, strict CSP).

Layout: a pale pink counter holding the finding, the till receipt (one line per claim) and,
from 1100px, the fixes grouped by meaning beside it. Below 1100px the fixes follow on white and
the receipt carries margin notes instead. Then the annotated document with a source panel that follows hover and keyboard focus, every claim as a table,
the badge snippet and the family footer.
"""

from __future__ import annotations

import re
from html import escape

from .. import __version__
from ..badge import badge_markdown, badge_url
from ..models import ASSUMPTION, EVIDENCE, LABELS, OPINION, UNSUPPORTED, Claim, Report
from ..suggest import suggest
from .common import SHORT, flagged, hint_of, llm_tag, number_mismatches, source_of
from .presentation import enhance_report
from .receipt import (
    CLASS_COLORS,
    MONO,
    PINK,
    SANS,
    barcode,
    context,
    doc_hash,
    finding,
    font_face_css,
    pct,
    receipt_number,
)

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:"
REPO = "github.com/yashkkapilesh/receipts"
MAX_RECEIPT_ITEMS = 60  # longer documents print "... and N more claims"
_SAFE_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,40}$")

DESCRIPTIONS = {
    EVIDENCE: "linked to a source that checks out",
    ASSUMPTION: "hedged, predicted or listed as an assumption",
    OPINION: "subjective wording",
    UNSUPPORTED: "sounds factual, nothing backs it",
}

# Unsupported claims grouped by what is wrong, in the order a reviewer should fix them.
GROUPS = (
    (
        "number-not-in-source",
        "Numbers that differ from their source",
        "Change the number to match the source, or cite the source that contains it.",
    ),
    (
        "citation-not-found",
        "Citations that point nowhere",
        "Add the cited ticket or file to the evidence folder, or fix the reference.",
    ),
    (
        "quote-not-verbatim",
        "Quotes not found word for word",
        "Paste the exact words from the transcript or notes and cite the interview.",
    ),
    (
        "no-source",
        "Claims with no source at all",
        "Add a source (a quote, metric or ticket), or reword the claim as an assumption: "
        "\u201cWe believe \u2026\u201d.",
    ),
)

# Light and dark tokens. Text variants of the class colours meet WCAG AA on their tints.
LIGHT = {
    "paper": "#FFFFFF",
    "ink": "#111111",
    "ink-2": "#555555",
    "rule": "#E4E4E4",
    "field": PINK,
    "field-ink": "#111111",
    "field-ink-2": "#4A3A3F",
    "field-rule": "#E8AEBD",
    "till": "#FFFFFF",
    "till-ink": "#111111",
    "till-ink-2": "#555555",
    "panel": "#FAFAFA",
    "focus": "#111111",
    "ev": CLASS_COLORS[EVIDENCE],
    "as": CLASS_COLORS[ASSUMPTION],
    "op": CLASS_COLORS[OPINION],
    "un": CLASS_COLORS[UNSUPPORTED],
    "ev-text": "#166E3B",
    "as-text": "#7A4F00",
    "op-text": "#5E3AAD",
    "un-text": "#B01F18",
    "ev-tint": "rgba(31,157,85,.13)",
    "as-tint": "rgba(217,140,0,.15)",
    "op-tint": "rgba(110,68,201,.12)",
    "un-tint": "rgba(215,38,30,.11)",
}
DARK = {
    "paper": "#121212",
    "ink": "#F2F2F2",
    "ink-2": "#B8B8B8",
    "rule": "#2E2E2E",
    "field": "#4A1E2B",
    "field-ink": "#F2F2F2",
    "field-ink-2": "#E6C9D1",
    "field-rule": "#6E3445",
    "till": "#F6F4EF",
    "till-ink": "#111111",
    "till-ink-2": "#555555",
    "panel": "#1A1A1A",
    "focus": "#F2F2F2",
    "ev-text": "#5CC287",
    "as-text": "#E8A93A",
    "op-text": "#B49DE6",
    "un-text": "#F08A85",
    "ev-tint": "rgba(76,177,119,.20)",
    "as-tint": "rgba(232,169,58,.20)",
    "op-tint": "rgba(168,143,223,.22)",
    "un-tint": "rgba(240,138,133,.20)",
}


def e(text: object) -> str:
    return escape(str(text), quote=True)


def _vars(tokens: dict[str, str]) -> str:
    return ";".join(f"--{k}:{v}" for k, v in tokens.items())


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _css(report: Report) -> str:
    dark = _vars(DARK)
    per_claim = []
    for c in report.claims:
        if _SAFE_ID.match(c.id):
            per_claim.append(
                f".docgrid:has(#{c.id}:hover,#{c.id}:focus) #tip-{c.id}{{display:block}}"
            )
    return (
        font_face_css()
        + f"""
:root{{{_vars(LIGHT)};color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark};color-scheme:dark}}}}
:root[data-theme=dark]{{{dark};color-scheme:dark}}
*,*::before,*::after{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%;text-size-adjust:100%}}
body{{margin:0;background:var(--paper);color:var(--ink);font:400 16px/1.55 {SANS};
-webkit-font-smoothing:antialiased}}
a{{color:inherit;text-underline-offset:3px;text-decoration-thickness:1px}}
a:focus-visible,.c:focus-visible{{outline:2px solid var(--focus);outline-offset:2px;border-radius:2px}}
.mono,code,pre{{font-family:{MONO};font-size:13px}}
.wrap{{width:min(1120px,100% - 2*max(5vw,16px));margin-inline:auto}}
.skip{{position:absolute;left:-9999px}}.skip:focus{{left:16px;top:16px;background:var(--paper);
padding:8px 12px;z-index:9}}
h1,h2,h3{{margin:0;font-weight:700}}
h2{{font-size:24px;line-height:1.25;letter-spacing:-.01em}}
h3{{font-size:16px;line-height:1.4}}
p{{margin:0}}
.small{{font-size:13px;line-height:1.5;color:var(--ink-2)}}

/* The counter: finding, figures and the receipt on a flat pink field. */
.counter{{background:var(--field);color:var(--field-ink);padding:56px 0 0}}
/* Below 1100px the fix list follows the receipt on white; from 1100px it sits beside it. */
.till{{margin-bottom:72px}}
.fixsec{{background:var(--paper);color:var(--ink);box-shadow:0 0 0 100vmax var(--paper);
clip-path:inset(0 -100vmax)}}
.meta{{font-size:13px;color:var(--field-ink-2);overflow-wrap:anywhere}}
.meta .mono{{font-size:13px}}
h1{{font-size:52px;line-height:1.05;letter-spacing:-.02em;font-weight:800;margin:12px 0 16px;
max-width:20ch;text-wrap:balance}}
.context{{max-width:62ch;font-size:16px}}
.figures dd,.till .p,.num{{font-variant-numeric:tabular-nums}}
.lede{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,440px);gap:32px 64px;
align-items:end}}
.figures{{display:grid;grid-template-columns:1fr 1fr;gap:0 32px;margin:0;padding:0}}
.figures div{{display:flex;flex-direction:column-reverse;justify-content:flex-end;padding:16px 0 20px;
border-top:1px solid var(--field-rule);min-width:0}}
.figures dd{{margin:0;font-size:52px;line-height:1;font-weight:800;letter-spacing:-.02em}}
.figures dd small{{font-size:24px;font-weight:700;letter-spacing:0}}
.figures dt{{font-size:13px;color:var(--field-ink-2);margin-top:8px}}

/* The till receipt. Each row is [paper | margin note] so notes line up with their line. */
.till{{--rw:480px;margin-top:56px;font-family:{MONO};font-size:13px;line-height:1.6}}
.till .r{{display:grid;grid-template-columns:var(--rw) minmax(0,1fr);column-gap:32px}}
.till .p{{background:var(--till);color:var(--till-ink);padding:0 28px;min-width:0}}
.till .n{{font-family:{SANS};font-size:13px;line-height:1.45;color:var(--field-ink);
align-self:center;position:relative;padding-left:12px;min-width:0;overflow-wrap:anywhere}}
.till .n::before{{content:"";position:absolute;left:-32px;width:36px;top:.7em;
border-top:1px solid currentColor}}
.till .n .mono{{font-size:13px}}
.till .tear .p{{height:12px;padding:0}}
.till .top .p{{-webkit-mask:conic-gradient(from 135deg at top,#0000,#000 1deg 89deg,#0000 90deg)
top/14px 100% repeat-x;mask:conic-gradient(from 135deg at top,#0000,#000 1deg 89deg,#0000 90deg)
top/14px 100% repeat-x}}
.till .bottom .p{{-webkit-mask:conic-gradient(from -45deg at bottom,#0000,#000 1deg 89deg,
#0000 90deg) bottom/14px 100% repeat-x;mask:conic-gradient(from -45deg at bottom,#0000,#000 1deg
89deg,#0000 90deg) bottom/14px 100% repeat-x}}
.till .gap .p{{height:16px}}
.till .dash .p{{padding-block:10px}}
.till .dash .p::before{{content:"";display:block;height:1px;background:repeating-linear-gradient(
90deg,var(--till-ink) 0 6px,transparent 6px 10px)}}
.till .double .p::before{{height:4px;background:linear-gradient(var(--till-ink),var(--till-ink))
top/100% 1px no-repeat,linear-gradient(var(--till-ink),var(--till-ink)) bottom/100% 1px no-repeat}}
.till .shop .p{{text-align:center;padding-top:16px}}
.till .shop b{{display:block;font-size:24px;line-height:1.2;letter-spacing:.12em}}
.till .shop span{{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.till .kv .p,.till .it .p{{display:flex;gap:12px;align-items:baseline}}
.till .kv .p span:first-child{{flex:0 0 auto}}
.till .kv .p span:last-child{{margin-left:auto;text-align:right;min-width:0;overflow:hidden;
text-overflow:ellipsis;white-space:nowrap}}
.till .it .p a{{display:flex;gap:16px;align-items:baseline;min-width:0;flex:1;text-decoration:none}}
.till .it .p a:hover .t{{text-decoration:underline}}
.till .ln{{flex:0 0 4ch;color:var(--till-ink-2)}}
.till .t{{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.till .st{{flex:0 0 13.5ch;display:flex;align-items:baseline;gap:6px;justify-content:flex-start}}
.till .st i{{display:inline-block;width:8px;height:8px;flex:0 0 8px}}
.till .head .p{{color:var(--till-ink-2)}}
.till .total .p{{font-size:24px;line-height:1.3;font-weight:700;padding-block:4px}}
.till .bar .p{{padding:8px 28px 8px}}
.till .bar svg{{display:block;width:100%;height:56px}}
.till .no .p,.till .thanks .p{{text-align:center}}
.till .thanks .p{{padding-bottom:12px}}
.sw-ev{{background:var(--ev)}}.sw-as{{background:var(--as)}}.sw-op{{background:var(--op)}}
.sw-un{{background:var(--un)}}

/* Details on white. */
main section{{padding:64px 0 0}}
.stage{{min-width:0}}
.lead{{max-width:70ch;margin-top:8px;color:var(--ink-2)}}
.group{{margin-top:32px}}
.group h3 span{{font-weight:400;color:var(--ink-2)}}
.fixes{{list-style:none;margin:8px 0 0;padding:0}}
.fixes li{{display:grid;grid-template-columns:64px minmax(0,1fr);column-gap:16px;padding:16px 0;
border-top:1px solid var(--rule)}}
.fixes li:last-child{{border-bottom:1px solid var(--rule)}}
.fixes .ref{{padding-top:3px}}
.fixes .claim{{max-width:70ch}}
.fixes .why{{max-width:70ch;margin-top:2px;color:var(--ink-2);font-size:13px}}
.fixes .why .mono{{font-size:13px}}
.group .fix{{max-width:70ch;margin-top:4px;color:var(--ink-2)}}
.group .fix b{{color:var(--ink);font-weight:600}}
.empty{{margin-top:16px;max-width:70ch}}

.legend{{list-style:none;margin:24px 0 0;padding:0;display:grid;gap:8px 32px;
grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr))}}
.legend li{{font-size:13px;color:var(--ink-2);padding-top:12px;border-top:1px solid var(--rule)}}
.legend li b{{display:block;font-weight:400;margin-bottom:4px}}
.legend .c{{color:var(--ink);font-size:16px}}
.docgrid{{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:56px;margin-top:32px;
align-items:start}}
.doc{{max-width:70ch;min-width:0}}
.doc h1,.doc h2,.doc h3,.doc h4{{font-size:24px;line-height:1.25;font-weight:700;margin:40px 0 12px;
letter-spacing:-.01em;max-width:none}}
.doc h3,.doc h4{{font-size:16px;margin:24px 0 8px}}
.doc>:first-child{{margin-top:0}}
.doc p,.doc ul,.doc blockquote,.doc .tbl{{margin:0 0 16px}}
.doc ul{{padding-left:20px}}.doc li{{margin:4px 0}}
.doc blockquote{{border-left:2px solid var(--rule);padding-left:16px;color:var(--ink-2)}}
.doc pre,.doc .tbl{{overflow-x:auto;background:var(--panel);border:1px solid var(--rule);
padding:12px 16px;line-height:1.5}}
.doc hr{{border:0;border-top:1px solid var(--rule);margin:32px 0}}
.c{{border-radius:2px;padding:1px 0;-webkit-box-decoration-break:clone;box-decoration-break:clone;
text-decoration-line:underline;text-decoration-thickness:2px;text-underline-offset:4px;
text-decoration-skip-ink:none;cursor:help}}
.c.ev{{background:var(--ev-tint);text-decoration-color:var(--ev);text-decoration-style:solid}}
.c.as{{background:var(--as-tint);text-decoration-color:var(--as);text-decoration-style:dashed}}
.c.op{{background:var(--op-tint);text-decoration-color:var(--op);text-decoration-style:dotted}}
.c.un{{background:var(--un-tint);text-decoration-color:var(--un);text-decoration-style:wavy;
text-decoration-thickness:1.5px}}
.c:hover,.c:focus{{outline:2px solid var(--focus);outline-offset:1px}}
.tag{{font-size:13px;font-weight:600;white-space:nowrap;margin-left:6px;text-decoration:none;
display:inline-block}}
.tag.ev{{color:var(--ev-text)}}.tag.as{{color:var(--as-text)}}.tag.op{{color:var(--op-text)}}
.tag.un{{color:var(--un-text)}}
.panel{{position:sticky;top:24px;background:var(--panel);border:1px solid var(--rule);
padding:20px 24px;font-size:13px;line-height:1.5;max-height:calc(100vh - 48px);overflow:auto;
min-width:0}}
.panel .tip{{display:none}}
.docgrid:has(.c:hover,.c:focus) .panel-empty{{display:none}}
.panel-empty p+p{{margin-top:8px}}
.tip-head{{display:flex;justify-content:space-between;gap:12px;align-items:baseline;
padding-bottom:12px;border-bottom:1px solid var(--rule)}}
.tip-head .tag{{margin:0;font-size:16px;font-weight:700}}
.tip dl{{margin:12px 0 0;display:grid;grid-template-columns:64px minmax(0,1fr);gap:8px 12px}}
.tip dt{{color:var(--ink-2)}}.tip dd{{margin:0;overflow-wrap:anywhere}}
.tip q{{display:block;color:var(--ink-2);font-style:italic;margin-top:4px}}
.tip .mono{{font-size:13px}}
{"".join(per_claim)}

.scroll{{overflow-x:auto;margin-top:24px}}
table{{border-collapse:collapse;width:100%;font-size:13px;line-height:1.45}}
th,td{{text-align:left;padding:10px 12px 10px 0;border-bottom:1px solid var(--rule);
vertical-align:top}}
th{{font-weight:600;color:var(--ink-2);border-bottom-color:var(--ink)}}
td.num,th.num{{text-align:right;font-variant-numeric:tabular-nums}}
td.claim{{min-width:28ch;font-size:16px;line-height:1.45}}
td.mono{{overflow-wrap:anywhere;min-width:16ch}}
td .issue{{display:block;color:var(--ink-2);font-size:13px;margin-top:2px}}
td .tag{{margin:0}}
tr.un td .issue{{color:var(--un-text)}}
.snippet{{display:block;margin-top:16px;padding:12px 16px;background:var(--panel);
border:1px solid var(--rule);overflow-x:auto;white-space:pre}}
.llm{{margin-top:24px;max-width:70ch}}

footer{{margin-top:96px;padding:24px 0 48px;border-top:1px solid var(--rule)}}
.lockup{{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;align-items:baseline}}
.lockup b{{font-weight:700}}
.lockup a{{color:var(--ink-2)}}
footer .small{{margin-top:8px;max-width:70ch}}

@media (min-width:1100px){{
 .counter{{padding-bottom:72px}}
 .stage{{display:grid;grid-template-columns:480px minmax(0,1fr);gap:64px;align-items:start;
  margin-top:56px}}
 .till{{margin:0}}
 .till .r{{grid-template-columns:480px}}
 .till .n{{display:none}}
 .fixsec{{background:none;color:var(--field-ink);box-shadow:none;clip-path:none;padding:12px 0 0}}
 .fixsec .lead,.fixsec .why,.fixsec .fix,.fixsec .group h3 span{{color:var(--field-ink-2)}}
 .fixsec .fix b{{color:var(--field-ink)}}
 .fixsec .fixes li{{border-color:var(--field-rule);padding:12px 0}}
 .fixsec .group{{margin-top:24px}}
}}
@media (max-width:900px){{
 .docgrid,.lede{{grid-template-columns:minmax(0,1fr)}}
 .figures{{max-width:560px}}
 .panel{{display:none;position:fixed;top:auto;left:16px;right:16px;bottom:16px;z-index:5;
  max-height:45vh;box-shadow:0 6px 20px rgba(0,0,0,.14)}}
 .docgrid:has(.c:hover,.c:focus) .panel{{display:block}}
 .till .r{{grid-template-columns:minmax(0,480px);column-gap:0}}
 .till .n{{display:none}}
}}
@media (max-width:560px){{
 .counter{{padding:40px 0 48px}}
 h1{{font-size:44px}}
 .figures{{gap:0 16px}}
 .figures dd{{font-size:44px}}
 .till{{margin-top:40px}}
 .till .p{{padding:0 16px}}
 .till .it .p a{{gap:10px}}
 .fixes li{{grid-template-columns:minmax(0,1fr)}}
 .fixes .ref{{padding:0 0 4px}}
}}
@media print{{.panel{{display:none}}.counter{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
"""
    )


# --------------------------------------------------------------------------- receipt


def _row(cls: str, paper: str = "", note: str = "") -> str:
    note_html = f'<div class="n" aria-hidden="true">{note}</div>' if note else "<div></div>"
    return f'<div class="r {cls}"><div class="p">{paper}</div>{note_html}</div>'


def _kv(key: str, value: str, cls: str = "kv", note: str = "") -> str:
    return _row(cls, f"<span>{key}</span><span>{value}</span>", note)


def _note_for(c: Claim) -> str:
    """Short margin note next to an unsupported receipt line."""
    if c.rule == "number-not-in-source" and c.issues:
        m = re.search(r"source (\S+):\s*(.+?)\s*\(source says ([^)]*)\)", c.issues[0])
        if m:
            return (
                f'Says {e(m.group(2))}; <span class="mono">{e(m.group(1))}</span> says '
                f"{e(m.group(3))}"
            )
    if c.rule == "citation-not-found" and c.issues:
        ref = c.issues[0].split(":", 1)[-1].strip()
        return f'Cites <span class="mono">{e(ref)}</span>, which is not in the evidence folder'
    if c.rule == "quote-not-verbatim":
        hint = hint_of(c)
        where = f'; closest: <span class="mono">{e(hint)}</span>' if hint else ""
        return f"Quote not found word for word{where}"
    hint = hint_of(c)
    if hint:
        return f'No source; maybe <span class="mono">{e(hint)}</span>'
    return "No source found"


def _receipt(report: Report) -> str:
    s = report.score
    doc = report.document
    rows = [_row("tear top")]
    rows.append(
        _row(
            "shop",
            f"<b>RECEIPTS</b><span>Evidence check</span><span>{e(doc.title or doc.path)}</span>",
        )
    )
    rows.append(_row("dash"))
    rows.append(_kv("File", e(doc.path)))
    evidence = (
        f"{e(report.evidence_dir)} ({report.evidence_files})" if report.evidence_dir else "none"
    )
    rows.append(
        _kv(
            "Evidence",
            evidence,
            note=""
            if report.evidence_dir
            else 'No evidence folder: pass <span class="mono">--evidence ./research</span>'
            " to verify claims",
        )
    )
    rows.append(_kv("Rules", f"receipts {e(__version__)}"))
    rows.append(_row("dash"))
    rows.append(
        _row(
            "it head",
            '<span class="ln">Ln</span><span class="t">Claim</span><span class="st">Status</span>',
        )
    )
    for c in report.claims[:MAX_RECEIPT_ITEMS]:
        k = SHORT[c.label]
        paper = (
            f'<a href="#{e(c.id)}" title="{e(c.id)}: {e(c.text)}">'
            f'<span class="ln">{e(c.line)}</span><span class="t">{e(c.text)}</span>'
            f'<span class="st"><i class="sw-{k}"></i><span>{e(c.label)}</span></span></a>'
        )
        note = _note_for(c) if c.label == UNSUPPORTED else ""
        if note:
            note = f'<span class="mono">L{e(c.line)}</span> {note}'
        rows.append(_row("it", paper, note))
    more = len(report.claims) - MAX_RECEIPT_ITEMS
    if more > 0:
        rows.append(_row("it", f'<span class="t">… and {more} more claims</span>'))
    if not report.claims:
        rows.append(_row("it", '<span class="t">No claims found</span>'))
    rows.append(_row("dash"))
    for label in LABELS:
        k = SHORT[label]
        rows.append(
            _kv(
                f'<i class="sw-{k}" style="display:inline-block;width:8px;height:8px;'
                f'margin-right:8px"></i>{e(label)}',
                str(s.counts.get(label, 0)),
            )
        )
    rows.append(_kv("Claims", str(s.total)))
    rows.append(_row("dash double"))
    rows.append(
        _kv(
            "TOTAL BACKED",
            f"{pct(s.score)}%",
            "kv total",
            "Evidence Score: Evidence claims divided by all claims",
        )
    )
    rows.append(
        _kv(
            "Weighted",
            f"{pct(s.weighted)}%",
            note=("Problem, Background, Goals and Metrics count double; Risks count half"),
        )
    )
    rows.append(_row("dash"))
    bars, units = barcode(doc_hash(report))
    rects = "".join(f'<rect x="{x}" width="{w}" height="10"/>' for x, w in bars)
    rows.append(
        _row(
            "bar",
            f'<svg viewBox="0 0 {units} 10" preserveAspectRatio="none" '
            f'fill="currentColor" aria-hidden="true" focusable="false" '
            f'shape-rendering="crispEdges">{rects}</svg>',
            "Barcode and number come from a hash of the document, so the same PRD "
            "always prints the same receipt",
        )
    )
    rows.append(_row("no", f"No. {e(receipt_number(report))}"))
    rows.append(_row("thanks", "Same input, same score.<br>Keep your receipts."))
    rows.append(_row("tear bottom"))
    label = f"Receipt: {s.backed} of {s.total} claims backed, total backed {pct(s.score)}%"
    return f'<div class="till" role="img" aria-label="{e(label)}">{"".join(rows)}</div>'


# --------------------------------------------------------------------------- counter


def _figures(report: Report) -> str:
    s = report.score
    items = [
        (f"{s.backed}<small>/{s.total}</small>", "claims backed"),
        (f"{pct(s.weighted)}<small>%</small>", "weighted score"),
        (str(s.counts.get(UNSUPPORTED, 0)), "unsupported"),
        (str(number_mismatches(report)), "wrong numbers"),
    ]
    return (
        '<dl class="figures">'
        + "".join(f"<div><dt>{label}</dt><dd>{value}</dd></div>" for value, label in items)
        + "</dl>"
    )


def _meta(report: Report) -> str:
    doc = f'<span class="mono">{e(report.document.path)}</span>'
    if report.evidence_dir:
        return (
            f'Evidence check of {doc} against <span class="mono">'
            f"{e(report.evidence_dir)}</span> ({_plural(report.evidence_files, 'file', 'files')})"
        )
    return (
        f"Evidence check of {doc}. No evidence folder given, so only explicit citations and "
        "wording were checked"
    )


# --------------------------------------------------------------------------- details


def _fixes(report: Report) -> str:
    """Unsupported claims grouped by what is wrong: one plain fix per group, one line per claim."""
    flags = flagged(report)
    if not flags:
        return (
            '<p class="empty">No unsupported claims. Every factual-sounding sentence has a '
            "source, or reads as an assumption or opinion.</p>"
        )
    known = {rule for rule, _, _ in GROUPS}
    out = []
    for rule, title, fix in [*GROUPS, ("", "Other unsupported claims", "")]:
        items = [c for c in flags if (c.rule == rule if rule else c.rule not in known)]
        if not items:
            continue
        lis = []
        for c in items:
            note = _note_for(c)
            detail = "" if note == "No source found" else f'<p class="why">{note}</p>'
            if not rule:
                own = c.suggestion or suggest(c)
                detail += f'<p class="why">Fix: {e(own)}</p>' if own else ""
            lis.append(
                f'<li><a class="ref mono" href="#{e(c.id)}">L{e(c.line)}</a><div>'
                f'<p class="claim">{e(c.text)}</p>{detail}</div></li>'
            )
        fix_html = f'<p class="fix"><b>Fix:</b> {e(fix)}</p>' if fix else ""
        out.append(
            f'<div class="group"><h3>{e(title)} <span>{len(items)}</span></h3>{fix_html}'
            f'<ol class="fixes">{"".join(lis)}</ol></div>'
        )
    return "".join(out)


def _tip(c: Claim) -> str:
    k = SHORT[c.label]
    rows = [("Why", e(c.reason))]
    for link in c.links:
        if link.method == "suggested":
            rows.append(
                (
                    "Look in",
                    f'<span class="mono">{e(link.file)}:{e(link.line)}</span>'
                    f"<q>{e(link.snippet)}</q>",
                )
            )
        elif link.method == "external":
            rows.append(
                (
                    "Source",
                    f'<span class="mono">{e(link.file)}</span><br>external, not verifiable offline',
                )
            )
        else:
            status = "verified" if link.verified else "not verified"
            rows.append(
                (
                    "Source",
                    f'<span class="mono">{e(link.file)}:{e(link.line)}</span>'
                    f"<br>{e(link.method)} match, {status}"
                    f"<q>{e(link.snippet)}</q>",
                )
            )
    for issue in c.issues:
        rows.append(("Problem", e(issue[:1].upper() + issue[1:])))
    if c.llm:
        rows.append(("Model", f"{e(llm_tag(c))}: {e(c.llm.get('reason', ''))}"))
    fix = c.suggestion or suggest(c)
    if fix:
        rows.append(("Fix", e(fix)))
    rows.append(("Rule", f'<span class="mono">{e(c.rule)}</span>, importance {e(c.importance)}'))
    body = "".join(f"<dt>{k_}</dt><dd>{v}</dd>" for k_, v in rows)
    return (
        f'<div class="tip" id="tip-{e(c.id)}">'
        f'<p class="tip-head"><span class="tag {k}">{e(c.label)}</span>'
        f'<span class="mono">{e(c.id)} · line {e(c.line)}</span></p><dl>{body}</dl></div>'
    )


def _document(report: Report) -> str:
    doc = report.document
    by_sentence = {c.sentence_index: c for c in report.claims}
    out: list[str] = []
    in_list = False
    for block in doc.blocks:
        if block.kind != "item" and in_list:
            out.append("</ul>")
            in_list = False
        if block.kind == "heading":
            lvl = min(max(block.level, 1), 4)
            out.append(f"<h{lvl}>{e(block.text)}</h{lvl}>")
            continue
        if block.kind == "code":
            out.append(f"<pre>{e(block.text)}</pre>")
            continue
        if block.kind == "rule":
            out.append("<hr>")
            continue
        if block.kind == "table":
            out.append(f'<div class="tbl mono">{e(block.text)}</div>')
            continue
        pieces = []
        for si in block.sentences:
            s = doc.sentences[si]
            c = by_sentence.get(si)
            if c is None:
                pieces.append(e(s.text))
            else:
                k = SHORT[c.label]
                pieces.append(
                    f'<span class="c {k}" id="{e(c.id)}" tabindex="0" '
                    f'aria-describedby="tip-{e(c.id)}">{e(s.text)}</span>'
                    f'<span class="tag {k}">{e(c.label)}</span>'
                )
        body = " ".join(pieces)
        if block.kind == "item":
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{body}</li>")
        elif block.kind == "quote":
            out.append(f"<blockquote>{body}</blockquote>")
        else:
            out.append(f"<p>{body}</p>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def _legend(report: Report) -> str:
    return (
        '<ul class="legend">'
        + "".join(
            f'<li><b><span class="c {SHORT[label]}" style="cursor:default">{e(label)}</span> '
            f'<span class="mono">{report.score.counts.get(label, 0)}</span></b>{DESCRIPTIONS[label]}</li>'
            for label in LABELS
        )
        + "</ul>"
    )


def _claims_table(report: Report) -> str:
    rows = []
    for c in report.claims:
        src = source_of(c) or (f"look in {hint_of(c)}" if hint_of(c) else "")
        issues = "".join(f'<span class="issue">{e(i[:1].upper() + i[1:])}</span>' for i in c.issues)
        llm = f'<span class="issue">{e(llm_tag(c))}</span>' if c.llm else ""
        rows.append(
            f'<tr id="row-{e(c.id)}" class="{SHORT[c.label]}"><td><a href="#{e(c.id)}">{e(c.id)}</a></td>'
            f'<td class="num mono">{e(c.line)}</td>'
            f'<td><span class="tag {SHORT[c.label]}">{e(c.label)}</span>{llm}</td>'
            f'<td class="claim">{e(c.text)}{issues}</td>'
            f'<td class="mono">{e(src)}</td><td class="mono">{e(c.rule)}</td>'
            f"<td>{e(c.importance)}</td></tr>"
        )
    return (
        '<div class="scroll"><table><thead><tr><th>Claim</th><th class="num">Line</th>'
        "<th>Class</th><th>Text</th><th>Source</th><th>Rule</th><th>Importance</th></tr>"
        "</thead><tbody>" + "".join(rows) + "</tbody></table></div>"
    )


@enhance_report
def render_html(report: Report) -> str:
    s = report.score
    title = finding(report)
    llm = f'<p class="llm small">{e(report.llm_note)}</p>' if report.llm_note else ""
    unsupported = s.counts.get(UNSUPPORTED, 0)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta name="color-scheme" content="light dark">
<title>{e(title)}: {e(report.document.title or report.document.path)}</title>
<style>{_css(report)}</style>
</head>
<body>
<a class="skip" href="#document">Skip to the annotated document</a>
<main>
<div class="counter">
<div class="wrap">
<header class="lede">
<div>
<p class="meta">{_meta(report)}</p>
<h1>{e(title)}</h1>
<p class="context">{e(context(report))}</p>
</div>
{_figures(report)}
</header>
<div class="stage">
{_receipt(report)}
<section class="fixsec" aria-labelledby="fix">
<h2 id="fix">What to fix first</h2>
<p class="lead">{_plural(unsupported, "claim sounds", "claims sound")} factual but {"has" if unsupported == 1 else "have"} nothing
behind {"it" if unsupported == 1 else "them"}. Line numbers refer to
<span class="mono">{e(report.document.path)}</span>.</p>
{_fixes(report)}
{llm}
</section>
</div>
</div>
</div>
<div class="wrap">
<section aria-labelledby="document">
<h2 id="document">The document, claim by claim</h2>
<p class="lead">Every claim is highlighted and tagged with its class. Hover a claim, or move to it
with Tab, to see its source, the rule that decided it and a fix.</p>
{_legend(report)}
<div class="docgrid">
<article class="doc">
{_document(report)}
</article>
<aside class="panel" aria-label="Source panel">
<div class="panel-empty"><p><b>Source panel</b></p><p>Hover a highlighted claim or Tab to it.
Its source, quoted snippet, the rule that fired and a suggested fix show here.</p></div>
{"".join(_tip(c) for c in report.claims)}
</aside>
</div>
</section>
<section aria-labelledby="all">
<h2 id="all">Every claim</h2>
{_claims_table(report)}
</section>
<section aria-labelledby="badge">
<h2 id="badge">Badge</h2>
<p class="lead">Paste this at the top of the PRD so reviewers see the Evidence Score first.</p>
<code class="snippet">{e(badge_markdown(s.score))}</code>
<p class="small" style="margin-top:8px;overflow-wrap:anywhere">Image URL:
<span class="mono">{e(badge_url(s.score))}</span></p>
</section>
</div>
</main>
<footer class="wrap">
<p class="lockup"><b>receipts</b><span>Part of the PM tools family</span>
<a href="https://{REPO}">{REPO}</a></p>
<p class="small">Generated locally by receipts {e(__version__)} with deterministic rules: same
input, same score. This file has no JavaScript and loads nothing from the network.</p>
</footer>
</body>
</html>
"""
