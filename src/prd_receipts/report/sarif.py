"""SARIF 2.1.0 output so findings show up in GitHub code scanning."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .. import __version__
from ..models import EVIDENCE, UNSUPPORTED, Report

_ERRORS = {"number-not-in-source", "quote-not-verbatim", "citation-not-found"}
RULE_HELP = {
    "no-source": "Factual-sounding claim with no citation or matching evidence.",
    "number-not-in-source": "The claim's number does not appear in the linked source.",
    "quote-not-verbatim": "Quoted text does not appear verbatim in the evidence.",
    "citation-not-found": "The cited ticket/file/interview is not in the evidence folder.",
    "citation-unverifiable": "External citation that cannot be verified offline (--strict).",
    "hedged-language": "Hedged claim: an assumption to validate.",
    "assumption-section": "Declared assumption.",
    "unsourced-prediction": "Causal prediction without a source.",
    "first-person-stance": "Personal opinion.",
    "evaluative-language": "Subjective / evaluative wording.",
    "llm-override": "Label assigned by the optional LLM pass (--llm-override).",
}


def _level(rule: str, label: str) -> str:
    if rule in _ERRORS:
        return "error"
    return "warning" if label == UNSUPPORTED else "note"


def render_sarif(reports: list[Report]) -> str:
    results: list[dict[str, Any]] = []
    used: dict[str, str] = {}
    for r in reports:
        uri = Path(r.document.path).as_posix()
        for c in r.claims:
            if c.label == EVIDENCE:
                continue
            used[c.rule] = RULE_HELP.get(c.rule, c.reason)
            msg = f"[{c.label}] {c.text}"
            if c.issues:
                msg += " — " + "; ".join(c.issues)
            if c.suggestion:
                msg += f" Suggestion: {c.suggestion}"
            results.append({
                "ruleId": c.rule,
                "level": _level(c.rule, c.label),
                "message": {"text": msg},
                "locations": [{"physicalLocation": {
                    "artifactLocation": {"uri": uri},
                    "region": {"startLine": max(1, c.line)},
                }}],
                "properties": {"label": c.label, "importance": c.importance,
                               "claimId": c.id},
            })
    doc = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {
                "name": "receipts",
                "version": __version__,
                "informationUri": "https://github.com/yashkkapilesh/receipts",
                "rules": [{"id": rid, "shortDescription": {"text": text}}
                          for rid, text in sorted(used.items())],
            }},
            "results": results,
        }],
    }
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
