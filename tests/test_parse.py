from prd_receipts.parse import parse_html, parse_markdown, split_sentences


def test_sentences_have_line_numbers_and_sections():
    md = "# Title\n\n## Problem\n\nFirst sentence here. Second one\ncontinues on line 6.\n"
    doc = parse_markdown(md)
    assert doc.title == "Title"
    assert [(s.text, s.line) for s in doc.sentences] == [
        ("First sentence here.", 5), ("Second one continues on line 6.", 5)]
    assert doc.sentences[0].section == "Problem"


def test_second_sentence_line_tracks_offset():
    doc = parse_markdown("Alpha beta gamma.\nDelta is on line two.\n")
    assert [s.line for s in doc.sentences] == [1, 2]


def test_code_blocks_and_headings_are_skipped():
    md = "# T\n\n```\nUsers want 50% more.\n```\n\n## Users want everything\n"
    doc = parse_markdown(md)
    assert doc.sentences == []
    assert [b.kind for b in doc.blocks] == ["heading", "code", "heading"]


def test_abbreviations_do_not_split():
    parts = [s for _, s in split_sentences("Teams e.g. agencies need it. Next one.")]
    assert parts == ["Teams e.g. agencies need it.", "Next one."]


def test_footnotes_and_front_matter():
    md = "---\ntitle: x\n---\nUsers hate it.[^1] Fine.\n\n[^1]: research/notes.md\n"
    doc = parse_markdown(md)
    assert doc.footnotes == {"1": "research/notes.md"}
    assert doc.sentences[0].raw.startswith("Users hate it.[^1]")
    assert doc.sentences[0].text == "Users hate it."


def test_markdown_inline_is_cleaned_but_raw_keeps_links():
    doc = parse_markdown("Churn is **high** per [report](https://example.com/r).\n")
    s = doc.sentences[0]
    assert s.text == "Churn is high per report."
    assert "https://example.com/r" in s.raw


def test_html_parsing_skips_script_and_keeps_lines():
    html = ("<html><head><script>var users_want = 1;</script></head><body>\n"
            "<h2>Problem</h2>\n<p>Users want faster exports.</p>\n"
            "<pre>code 50%</pre></body></html>")
    doc = parse_html(html)
    assert [s.text for s in doc.sentences] == ["Users want faster exports."]
    assert doc.sentences[0].line == 3
    assert doc.sentences[0].section == "Problem"


def test_txt_headings():
    from prd_receipts.parse import parse_markdown as pm

    doc = pm("PROBLEM\n\nUsers want exports.\n", txt_mode=True)
    assert doc.sentences[0].section == "PROBLEM"
