from prd_receipts.models import ASSUMPTION, EVIDENCE, OPINION, UNSUPPORTED
from prd_receipts.rules import load_ruleset

from helpers import grade, only, write_research

RESEARCH = {
    "metrics.csv": "metric,value\nd30_retention,22%\nemail_open_rate,23%\n",
    "tickets.csv": "id,subject,volume\nSUP-1042,Missed due dates,140\n",
    "interviews/interview-03.md": '# Interview 3\n\n- "I only remember a task when the client '
                                  'emails me."\n',
    "call.vtt": "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<v Ana>The export button is "
                "impossible to find on mobile.\n",
}


def test_non_claims_are_ignored():
    r = grade("## Solution\n\nWe add a button to the header.\n\n## Requirements\n\n"
              "- R1: WHEN overdue THE SYSTEM SHALL notify.\n- Users want this always.\n")
    assert r.claims == []


def test_explicit_ticket_verified_with_number(tmp_path):
    corpus = write_research(tmp_path, RESEARCH)
    c = only(grade("## Problem\n\nSupport gets 140 tickets a month on this (SUP-1042).\n", corpus))
    assert (c.label, c.rule) == (EVIDENCE, "explicit-citation-verified")
    assert c.links[0].file == "tickets.csv" and c.links[0].line == 2
    assert c.weight == 2.0 and c.importance == "high"


def test_wrong_number_flagged(tmp_path):
    corpus = write_research(tmp_path, RESEARCH)
    c = only(grade("D30 retention is 18% (source: metrics.csv).\n", corpus))
    assert (c.label, c.rule) == (UNSUPPORTED, "number-not-in-source")
    assert "number not found in source" in c.issues[0]
    assert "22%" in c.issues[0]


def test_auto_match_number_mismatch(tmp_path):
    corpus = write_research(tmp_path, RESEARCH)
    c = only(grade("The email open rate is 41% today.\n", corpus))
    assert c.rule == "number-not-in-source"


def test_auto_match_verified(tmp_path):
    corpus = write_research(tmp_path, RESEARCH)
    c = only(grade("Mobile users said the export button is impossible to find.\n", corpus))
    assert (c.label, c.rule) == (EVIDENCE, "auto-matched")
    assert c.links[0].file == "call.vtt"


def test_quote_verification(tmp_path):
    corpus = write_research(tmp_path, RESEARCH)
    ok = only(grade('One owner said "I only remember a task when the client emails me".\n', corpus))
    assert (ok.label, ok.rule) == (EVIDENCE, "verbatim-quote")
    bad = only(grade('One owner said "reminders are the only reason I pay".\n', corpus))
    assert (bad.label, bad.rule) == (UNSUPPORTED, "quote-not-verbatim")


def test_unknown_ticket_is_flagged(tmp_path):
    corpus = write_research(tmp_path, RESEARCH)
    c = only(grade("Admins asked for escalation rules (SUP-9999).\n", corpus))
    assert c.rule == "citation-not-found"


def test_external_url_counts_unless_strict():
    md = "Push gets 3x higher engagement than email ([b](https://example.com/b)).\n"
    assert only(grade(md)).rule == "explicit-citation-external"
    assert only(grade(md, strict=True)).label == UNSUPPORTED


def test_hedge_prediction_opinion_and_unsupported():
    r = grade("We believe users want calmer reminders.\n\n"
              "Smart reminders will increase retention by 20%.\n\n"
              "I think this is the most elegant design.\n\n"
              "The current settings page is clunky.\n\n"
              "Competitors already ship this feature.\n")
    got = [(c.label, c.rule) for c in r.claims]
    assert got == [
        (ASSUMPTION, "hedged-language"),
        (ASSUMPTION, "unsourced-prediction"),
        (OPINION, "first-person-stance"),
        (OPINION, "evaluative-language"),
        (UNSUPPORTED, "no-source"),
    ]


def test_assumption_section():
    c = only(grade("## Assumptions\n\nMost teams adopt reminders in week one.\n"))
    assert c.rule == "assumption-section"


def test_score_and_weighting(tmp_path):
    corpus = write_research(tmp_path, RESEARCH)
    r = grade("## Problem\n\nSupport gets 140 tickets a month (SUP-1042).\n\n"
              "## Solution\n\nCompetitors already ship this feature.\n", corpus)
    assert r.score.total == 2 and r.score.backed == 1
    assert r.score.score == 50.0
    assert r.score.weighted == round(100 * 2.0 / 3.0, 1)


def test_deterministic(tmp_path):
    corpus = write_research(tmp_path, RESEARCH)
    md = "Users hate the export flow.\n\nThe email open rate is 41%.\n"
    a = [c.to_dict() for c in grade(md, corpus).claims]
    b = [c.to_dict() for c in grade(md, corpus).claims]
    assert a == b


def test_rewrite_suggestions():
    c = only(grade("Competitors already ship this feature.\n", rewrite=True))
    assert "We believe competitors already ship this feature." in c.suggestion


def test_custom_rules_file(tmp_path):
    rules_path = tmp_path / "rules.json"
    rules_path.write_text('{"claim": [{"id": "roadmap", "regex": "\\\\bnorth star\\\\b"}]}')
    rules = load_ruleset(str(rules_path))
    c = only(grade("Activation is our north star for the quarter.\n", rules=rules))
    assert c.triggers == ["roadmap"]


def test_corpus_formats(tmp_path):
    corpus = write_research(tmp_path, {
        "nps.json": '{"survey": "NPS Q3", "requests": [{"feature": "reminders", "mentions": 212}]}',
        "subs.srt": "1\n00:00:01,000 --> 00:00:02,000\nWe forget overdue tasks.\n",
    })
    files = {p.file for p in corpus.passages}
    assert files == {"nps.json", "subs.srt"}
    nps = next(p for p in corpus.passages if p.file == "nps.json")
    assert "NPS Q3" in nps.text and "212" in nps.text and nps.structured
