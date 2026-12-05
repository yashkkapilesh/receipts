"""Helpers shared by renderers."""

from __future__ import annotations

from ..models import ASSUMPTION, EVIDENCE, OPINION, UNSUPPORTED, Claim, Report

COLORS = {
    EVIDENCE: "#1F9D55",
    ASSUMPTION: "#D98C00",
    OPINION: "#6E44C9",
    UNSUPPORTED: "#D7261E",
}
SHORT = {EVIDENCE: "ev", ASSUMPTION: "as", OPINION: "op", UNSUPPORTED: "un"}
_IMPORTANCE_RANK = {"high": 0, "medium": 1, "low": 2}


def source_of(claim: Claim) -> str:
    for link in claim.links:
        if link.method == "suggested":
            continue
        if link.method == "external":
            return link.file
        return f"{link.file}:{link.line}"
    return ""


def hint_of(claim: Claim) -> str:
    for link in claim.links:
        if link.method == "suggested":
            return f"{link.file}:{link.line}"
    return ""


def flagged(report: Report) -> list[Claim]:
    """Unsupported claims, most important first."""
    out = [c for c in report.claims if c.label == UNSUPPORTED]
    out.sort(key=lambda c: (_IMPORTANCE_RANK.get(c.importance, 1), c.line))
    return out


def number_mismatches(report: Report) -> int:
    return sum(1 for c in report.claims if c.rule == "number-not-in-source")


def headline(report: Report) -> str:
    s = report.score
    return (f"Evidence Score: {round(s.score)}% backed ({s.backed}/{s.total} claims) · "
            f"weighted {round(s.weighted)}% · {s.counts.get(UNSUPPORTED, 0)} unsupported")


def llm_tag(claim: Claim) -> str:
    if not claim.llm:
        return ""
    applied = " (applied)" if claim.llm.get("applied") else " (suggestion only)"
    return f"LLM: {claim.llm.get('label', '?')}{applied}"
