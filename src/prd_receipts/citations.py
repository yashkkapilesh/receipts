"""Detect explicit citations written by the author."""

from __future__ import annotations

import re

from .models import Citation

URL = re.compile(r"https?://[^\s<>()\"'\]]+[^\s<>()\"'\].,;:!?]")
MD_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
FOOTREF = re.compile(r"\[\^([^\]]+)\]")
# ABC-123 style ticket / issue / interview ids. Common non-ticket tokens are excluded.
TICKET = re.compile(r"\b([A-Z][A-Z0-9]{1,9}-\d{1,6})\b")
TICKET_STOP = {"COVID", "ISO", "UTF", "SHA", "MP", "GPT", "TLS", "WCAG", "RFC", "B2B", "P"}
INTERVIEW = re.compile(
    r"\b(?:interview|participant|customer call|call|session|respondent)\s*#\s*([A-Za-z]*\d+)\b"
    r"|\b(?:interview|participant|respondent)\s+([A-Z]{0,3}\d{1,4})\b",
    re.IGNORECASE,
)
FILE_REF = re.compile(
    r"(?<![\w/])((?:[\w.-]+/)*[\w.-]+\.(?:md|txt|csv|vtt|srt|json))(?::(\d+))?\b",
    re.IGNORECASE,
)
SOURCE_PAREN = re.compile(
    r"\((?:source|src|via|per|data|ref|see)\s*[:\-]\s*([^)]{2,200})\)"
    r"|\b(?:source|according to)\s*[:\-]?\s+([^.;]{2,120})",
    re.IGNORECASE,
)


def _tickets(text: str) -> list[str]:
    return [t for t in TICKET.findall(text) if t.split("-")[0] not in TICKET_STOP]


def find_citations(raw: str, footnotes: dict[str, str] | None = None) -> list[Citation]:
    """Return explicit citations in a raw sentence (and in footnotes it references)."""
    footnotes = footnotes or {}
    found: list[Citation] = []
    seen: set[tuple[str, str]] = set()

    def add(kind: str, value: str, resolved: str = "") -> None:
        key = (kind, value.lower())
        if key not in seen:
            seen.add(key)
            found.append(Citation(kind, value, resolved))

    def scan(text: str, nested: bool) -> None:
        for _label, target in MD_LINK.findall(text):
            if target.startswith(("http://", "https://")):
                add("url", target)
            elif FILE_REF.search(target):
                add("file", FILE_REF.search(target).group(0))  # type: ignore[union-attr]
        for url in URL.findall(text):
            add("url", url)
        no_urls = URL.sub(" ", text)
        for t in _tickets(no_urls):
            add("ticket", t)
        for a, b in INTERVIEW.findall(no_urls):
            add("interview", (a or b).upper())
        for m in FILE_REF.finditer(no_urls):
            add("file", m.group(0))
        for a, b in SOURCE_PAREN.findall(no_urls):
            val = (a or b).strip()
            if val:
                add("source", val)
        if not nested:
            for key in FOOTREF.findall(text):
                body = footnotes.get(key, "")
                add("footnote", key, body)
                if body:
                    scan(body, nested=True)

    scan(raw, nested=False)
    return found
