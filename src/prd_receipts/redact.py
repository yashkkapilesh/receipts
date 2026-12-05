"""Optional redaction of personal data in snippets and LLM payloads (``--redact``)."""

from __future__ import annotations

import re

EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)")


class Redactor:
    def __init__(self, enabled: bool = False, names: list[str] | None = None) -> None:
        self.enabled = enabled
        self.names = [n.strip() for n in (names or []) if n.strip()]
        self._names_re = (
            re.compile(r"\b(?:" + "|".join(re.escape(n) for n in self.names) + r")\b",
                       re.IGNORECASE) if self.names else None
        )

    def __call__(self, text: str) -> str:
        if not self.enabled or not text:
            return text
        text = EMAIL.sub("[email]", text)
        text = PHONE.sub(lambda m: "[phone]" if sum(c.isdigit() for c in m.group(0)) >= 9
                         else m.group(0), text)
        if self._names_re:
            text = self._names_re.sub("[name]", text)
        return text


def apply(report, redactor: Redactor) -> None:  # type: ignore[no-untyped-def]
    """Redact evidence snippets in-place (claims are the author's own text)."""
    if not redactor.enabled:
        return
    for claim in report.claims:
        for link in claim.links:
            link.snippet = redactor(link.snippet)
        claim.issues = [redactor(i) for i in claim.issues]
        claim.text = redactor(claim.text)
    for s in report.document.sentences:
        s.text = redactor(s.text)
