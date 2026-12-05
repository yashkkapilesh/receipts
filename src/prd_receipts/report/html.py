"""Self-contained annotated HTML report (no JavaScript, strict CSP)."""

from __future__ import annotations

from html import escape

from .. import __version__
from ..badge import badge_markdown, badge_url
from ..models import LABELS, Claim, Report
from .common import BG, COLORS, SHORT, flagged, headline, hint_of, llm_tag, source_of

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"


def e(text: object) -> str:
    return escape(str(text), quote=True)


def _css() -> str:
    rules = []
    for label in LABELS:
        k = SHORT[label]
        rules.append(f".c.{k}{{background:{BG[label]};border-bottom:2px solid {COLORS[label]}}}")
        rules.append(f".chip.{k},.tag.{k}{{background:{COLORS[label]};color:#fff}}")
    return """
*{box-sizing:border-box}body{margin:0;font:16px/1.6 -apple-system,BlinkMacSystemFont,
"Segoe UI",Helvetica,Arial,sans-serif;color:#1f2328;background:#f6f8fa}
header{background:#0d1117;color:#f0f6fc;padding:28px 32px}
header h1{margin:0 0 4px;font-size:22px}header .path{color:#8b949e;font-size:13px}
.score{display:flex;gap:28px;align-items:flex-end;margin-top:18px;flex-wrap:wrap}
.big{font-size:56px;font-weight:800;line-height:1}.big small{font-size:18px;font-weight:600}
.chips{display:flex;gap:8px;flex-wrap:wrap}.chip{border-radius:999px;padding:3px 12px;
font-size:13px;font-weight:600}
.bar{display:flex;height:10px;border-radius:5px;overflow:hidden;margin-top:14px;
max-width:640px;background:#30363d}.bar span{display:block;height:100%}
main{max-width:1100px;margin:0 auto;padding:24px}
section{background:#fff;border:1px solid #d0d7de;border-radius:10px;padding:20px 28px;
margin-bottom:22px}
h2{font-size:18px;margin:0 0 12px}.doc h1,.doc h2,.doc h3,.doc h4{margin:18px 0 6px}
.doc pre{background:#f6f8fa;padding:10px;border-radius:6px;overflow:auto;font-size:13px}
.c{position:relative;border-radius:3px;padding:1px 2px;cursor:help;outline:none}
.c sup{font-size:10px;font-weight:700;margin-left:2px}
.c sup a{color:inherit;text-decoration:none}
.tip{display:none;position:fixed;right:16px;bottom:16px;z-index:10;
width:min(480px,calc(100vw - 32px));max-height:60vh;overflow:auto;background:#0d1117;
color:#e6edf3;font-size:13px;line-height:1.45;padding:12px 14px;border-radius:10px;
box-shadow:0 8px 28px rgba(0,0,0,.35)}
.c:hover .tip,.c:focus .tip,.c:focus-within .tip{display:block}
.tip b{color:#fff}.tip .src{display:block;margin-top:6px;color:#9be9a8}
.tip .snip{display:block;margin-top:2px;color:#c9d1d9;font-style:italic}
.tip .iss{display:block;margin-top:6px;color:#ffa198}.tip .fix{display:block;margin-top:6px;
color:#e3b341}.tip .llm{display:block;margin-top:6px;color:#d2a8ff}
.tag{display:inline-block;border-radius:4px;padding:0 6px;font-size:12px;font-weight:700}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{border-bottom:1px solid #d8dee4;
text-align:left;padding:6px 8px;vertical-align:top}th{background:#f6f8fa}
code,.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12.5px}
.legend span{margin-right:12px}.muted{color:#57606a;font-size:13px}
.snippet{word-break:break-all;background:#f6f8fa;padding:8px;border-radius:6px;display:block}
footer{text-align:center;color:#57606a;font-size:12px;padding:10px 0 30px}
""" + "\n".join(rules)


def _tooltip(c: Claim) -> str:
    parts = [f"<b>{e(c.label)}</b> · {e(c.rule)} · importance {e(c.importance)}",
             f"<span class=\"snip\">{e(c.reason)}</span>"]
    for link in c.links:
        if link.method == "suggested":
            parts.append(f"<span class=\"src\">Look in: {e(link.file)}:{e(link.line)}</span>"
                         f"<span class=\"snip\">“{e(link.snippet)}”</span>")
        elif link.method == "external":
            parts.append(f"<span class=\"src\">External: {e(link.file)}</span>")
        else:
            status = "verified" if link.verified else "not verified"
            parts.append(f"<span class=\"src\">{e(link.file)}:{e(link.line)} ({e(link.method)},"
                         f" {status})</span><span class=\"snip\">“{e(link.snippet)}”</span>")
    for issue in c.issues:
        parts.append(f"<span class=\"iss\">⚠ {e(issue)}</span>")
    if c.llm:
        parts.append(f"<span class=\"llm\">{e(llm_tag(c))}: {e(c.llm.get('reason', ''))}</span>")
    if c.suggestion:
        parts.append(f"<span class=\"fix\">→ {e(c.suggestion)}</span>")
    return "<span class=\"tip\" role=\"tooltip\">" + "".join(parts) + "</span>"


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
            out.append(f"<p class=\"mono\">{e(block.text)}</p>")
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
                    f"<span class=\"c {k}\" id=\"{e(c.id)}\" tabindex=\"0\">{e(s.text)}"
                    f"<sup><a href=\"#row-{e(c.id)}\">{e(c.id)}</a></sup>{_tooltip(c)}</span>")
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


def _bar(report: Report) -> str:
    total = report.score.total or 1
    segs = []
    for label in LABELS:
        n = report.score.counts.get(label, 0)
        if n:
            segs.append(f"<span style=\"width:{100 * n / total:.2f}%;background:"
                        f"{COLORS[label]}\" title=\"{e(label)}: {n}\"></span>")
    return f"<div class=\"bar\" aria-hidden=\"true\">{''.join(segs)}</div>"


def _claims_table(report: Report) -> str:
    rows = []
    for c in report.claims:
        src = source_of(c) or (f"look in {hint_of(c)}" if hint_of(c) else "—")
        issues = "<br>".join(f"⚠ {e(i)}" for i in c.issues)
        llm = f"<br><span class=\"muted\">{e(llm_tag(c))}</span>" if c.llm else ""
        rows.append(
            f"<tr id=\"row-{e(c.id)}\"><td><a href=\"#{e(c.id)}\">{e(c.id)}</a></td>"
            f"<td>{e(c.line)}</td><td><span class=\"tag {SHORT[c.label]}\">{e(c.label)}</span>"
            f"{llm}</td><td>{e(c.text)}{'<br>' + issues if issues else ''}</td>"
            f"<td class=\"mono\">{e(src)}</td><td class=\"mono\">{e(c.rule)}</td>"
            f"<td>{e(c.importance)}</td></tr>")
    return ("<table><thead><tr><th>#</th><th>Line</th><th>Label</th><th>Claim</th>"
            "<th>Source</th><th>Rule</th><th>Importance</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table>")


def render_html(report: Report) -> str:
    s = report.score
    chips = "".join(f"<span class=\"chip {SHORT[k]}\">{e(k)}: {s.counts.get(k, 0)}</span>"
                    for k in LABELS)
    flags = flagged(report)
    flag_items = "".join(
        f"<li><a href=\"#{e(c.id)}\">{e(c.id)}</a> (line {e(c.line)}, {e(c.importance)}): "
        f"{e(c.text)} <span class=\"muted\">— {e('; '.join(c.issues) or c.reason)}</span></li>"
        for c in flags) or "<li>No unsupported claims. Nice receipts.</li>"
    evidence = (f"{e(report.evidence_dir)} ({report.evidence_files} files)"
                if report.evidence_dir else "none (run with --evidence ./research)")
    llm = f"<p class=\"muted\">{e(report.llm_note)}</p>" if report.llm_note else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>Receipts: {e(report.document.title)}</title>
<style>{_css()}</style>
</head>
<body>
<header>
<h1>🧾 Receipts: {e(report.document.title)}</h1>
<div class="path">{e(report.document.path)} · evidence: {evidence}</div>
<div class="score">
<div class="big">{round(s.score)}%<small> backed</small></div>
<div><div>{e(s.backed)} of {e(s.total)} claims backed · weighted score {round(s.weighted)}%</div>
<div class="chips">{chips}</div></div>
</div>
{_bar(report)}
</header>
<main>
<section>
<h2>Flags: {len(flags)} unsupported claims</h2>
<ol>{flag_items}</ol>
{llm}
</section>
<section class="doc">
<h2>Annotated document</h2>
<p class="legend muted"><span class="tag ev">Evidence</span> linked and verified
<span class="tag as">Assumption</span> hedged or predicted
<span class="tag op">Opinion</span> subjective
<span class="tag un">Unsupported</span> factual-sounding, no source.
Hover or focus (Tab) a highlighted sentence: its source appears in the bottom-right panel.</p>
{_document(report)}
</section>
<section>
<h2>All claims</h2>
{_claims_table(report)}
</section>
<section>
<h2>Badge</h2>
<p class="muted">{e(headline(report))}. Paste this into your PRD or README:</p>
<code class="snippet">{e(badge_markdown(s.score))}</code>
<p class="muted">Badge URL: <span class="mono">{e(badge_url(s.score))}</span></p>
</section>
</main>
<footer>Generated by receipts v{e(__version__)} · deterministic rules: same input, same score ·
runs locally, nothing uploaded</footer>
</body>
</html>
"""
