"""Core data structures shared by the parser, engine and renderers."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

EVIDENCE = "Evidence"
ASSUMPTION = "Assumption"
OPINION = "Opinion"
UNSUPPORTED = "Unsupported"
LABELS = (EVIDENCE, ASSUMPTION, OPINION, UNSUPPORTED)


@dataclass
class Sentence:
    """One sentence of the input document."""

    text: str  # cleaned text (markdown stripped) used for analysis and display
    raw: str  # raw text including link targets and footnote markers
    line: int  # 1-based start line in the source document
    block: int  # index of the block this sentence belongs to
    section: str = ""  # nearest heading text ("" before the first heading)


@dataclass
class Block:
    """A structural unit of the document (heading, paragraph, list item, code...)."""

    kind: str  # heading | para | item | quote | code | table | rule
    line: int
    text: str = ""
    level: int = 0
    sentences: list[int] = field(default_factory=list)  # indexes into Document.sentences


@dataclass
class Document:
    path: str
    title: str
    blocks: list[Block] = field(default_factory=list)
    sentences: list[Sentence] = field(default_factory=list)
    footnotes: dict[str, str] = field(default_factory=dict)  # "1" -> footnote text


@dataclass
class Citation:
    """An explicit citation written by the author."""

    kind: str  # url | footnote | ticket | interview | file | source
    value: str
    resolved: str = ""  # e.g. footnote text


@dataclass
class EvidenceLink:
    """A link from a claim to a passage of evidence."""

    file: str
    line: int
    snippet: str
    method: str  # explicit | auto | quote | external
    score: float = 0.0
    verified: bool = False


@dataclass
class Claim:
    id: str
    text: str
    line: int
    section: str
    triggers: list[str]  # claim-extraction rule ids that fired
    weight: float = 1.0
    importance: str = "medium"
    label: str = UNSUPPORTED
    rule: str = ""  # classification rule id that decided the label
    reason: str = ""
    citations: list[Citation] = field(default_factory=list)
    links: list[EvidenceLink] = field(default_factory=list)
    numbers: list[str] = field(default_factory=list)
    quotes: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    suggestion: str = ""
    llm: dict[str, Any] | None = None
    sentence_index: int = -1

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("sentence_index", None)
        return data


@dataclass
class Score:
    total: int
    counts: dict[str, int]
    score: float  # backed / total, 0..100
    weighted: float  # weight of backed / total weight, 0..100

    @property
    def backed(self) -> int:
        return self.counts.get(EVIDENCE, 0)


@dataclass
class Report:
    document: Document
    claims: list[Claim]
    score: Score
    evidence_dir: str = ""
    evidence_files: int = 0
    settings: dict[str, Any] = field(default_factory=dict)
    llm_note: str = ""
