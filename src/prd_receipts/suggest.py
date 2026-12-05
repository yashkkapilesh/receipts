"""Deterministic rewrite suggestions (``--rewrite-suggestions``)."""

from __future__ import annotations

import re

from .models import ASSUMPTION, EVIDENCE, OPINION, UNSUPPORTED, Claim

_ABSOLUTE = re.compile(r"\b(everyone|everybody|nobody|no one|all users|all customers|always|"
                       r"never|every user|every customer)\b", re.IGNORECASE)


def _decap(text: str) -> str:
    text = text.strip()
    words = text.split()
    # Keep Title Case phrases ("Smart Reminders will ...") and acronyms as written.
    if len(words) > 1 and words[0][:1].isupper() and words[0][1:].islower() \
            and not words[1][:1].isupper():
        text = text[0].lower() + text[1:]
    return text


def as_belief(text: str) -> str:
    """'Users want X.' -> 'We believe users want X.'"""
    return f"We believe {_decap(text)}"


def as_testable(text: str) -> str:
    body = _decap(text).rstrip(".!")
    return f"We expect {body}; we will validate this with <metric> by <date>."


def _where(claim: Claim) -> str:
    for link in claim.links:
        if link.method in ("suggested", "auto", "explicit") and link.line:
            return f"{link.file}:{link.line}"
    return ""


def suggest(claim: Claim) -> str:
    where = _where(claim)
    look = f" Possible source: {where}." if where else ""
    tips: list[str] = []
    if claim.label == EVIDENCE:
        if claim.rule == "auto-matched" or claim.rule == "auto-matched-verified":
            tips.append(f"Backed by {where}; add an explicit citation so readers can check it.")
        elif claim.rule == "explicit-citation-external":
            tips.append("Cited externally; copy the key excerpt into your research folder so "
                        "it can be verified offline.")
    elif claim.rule == "number-not-in-source":
        tips.append("Update the number to match the source, or cite the source that contains it."
                    + (f" Checked: {where}." if where else ""))
    elif claim.rule == "quote-not-verbatim":
        tips.append("Paste the exact quote from the transcript/notes and cite the interview id.")
    elif claim.rule == "citation-not-found":
        tips.append("Add the cited ticket/file to the evidence folder or fix the reference.")
    elif claim.label == UNSUPPORTED:
        tips.append(f"Add a source (quote, metric or ticket) or rephrase as an assumption: "
                    f"'{as_belief(claim.text)}'{look}")
    elif claim.label == ASSUMPTION:
        if claim.rule == "unsourced-prediction":
            tips.append(f"Make it testable: '{as_testable(claim.text)}'{look}")
        else:
            tips.append(f"Fine as an assumption; list it in Risks & Assumptions with a test.{look}")
    elif claim.label == OPINION:
        tips.append("Label it as opinion ('In my view, …') or back it with user evidence."
                    + look)
    if _ABSOLUTE.search(claim.text) and claim.rule in ("no-source", "evaluative-language"):
        tips.append("Replace absolute words (everyone/never) with a measured share, e.g. "
                    "'N of M interviewees'.")
    return " ".join(tips)
