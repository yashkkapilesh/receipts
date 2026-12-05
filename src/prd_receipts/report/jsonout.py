"""JSON output (stable schema, see README)."""

from __future__ import annotations

import json
from typing import Any

from .. import __version__
from ..badge import badge_markdown, badge_url
from ..models import Report

SCHEMA_VERSION = 1


def to_dict(report: Report) -> dict[str, Any]:
    s = report.score
    return {
        "tool": "receipts",
        "version": __version__,
        "schema": SCHEMA_VERSION,
        "document": report.document.path,
        "title": report.document.title,
        "score": {
            "evidence_score": s.score,
            "weighted_score": s.weighted,
            "backed": s.backed,
            "total": s.total,
            "counts": s.counts,
        },
        "badge": {"url": badge_url(s.score), "markdown": badge_markdown(s.score)},
        "evidence": {"dir": report.evidence_dir, "files": report.evidence_files},
        "settings": report.settings,
        "llm_note": report.llm_note,
        "claims": [c.to_dict() for c in report.claims],
    }


def render_json(report: Report) -> str:
    return json.dumps(to_dict(report), indent=2, ensure_ascii=False) + "\n"
