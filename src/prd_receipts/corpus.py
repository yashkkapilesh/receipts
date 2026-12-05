"""Load an evidence folder into passages and search it with a stdlib BM25."""

from __future__ import annotations

import csv
import io
import json
import math
import os
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

EVIDENCE_EXTS = {".md", ".txt", ".csv", ".vtt", ".srt", ".json"}
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 50 * 1024 * 1024
MAX_FILES = 5000
STRUCTURED = {".csv", ".json"}

_STOP_TEXT = """
a about above after again against all also am an and any are as at be because been before
being below between both but by can could did do does doing down during each few for from
further had has have having he her here hers herself him himself his how i if in into is it
its itself just me more most my myself no nor not now of off on once only or other our ours
ourselves out over own same she should so some such than that the their theirs them
themselves then there these they this those through to too under until up very was we were
what when where which while who whom why will with would you your yours yourself yourselves
per via vs etc one two get gets got make makes made us let lets new want wants need needs
like really thing things lot lots much many way
"""
STOPWORDS = frozenset(_STOP_TEXT.split())
_TOKEN = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
_SUFFIXES = ("ingly", "edly", "ings", "ing", "ies", "ied", "ers", "er", "ed", "es", "ly", "s")


def stem(word: str) -> str:
    """A tiny, deterministic suffix stripper (good enough for BM25 recall)."""
    if word.endswith("'s"):
        word = word[:-2]
    for suf in _SUFFIXES:
        if len(word) > len(suf) + 2 and word.endswith(suf):
            if suf in ("ies", "ied"):
                return word[: -len(suf)] + "y"
            return word[: -len(suf)]
    return word


def tokenize(text: str) -> list[str]:
    toks = []
    for t in _TOKEN.findall(text.lower()):
        if t in STOPWORDS or (t.isdigit() and len(t) < 2):
            continue
        toks.append(stem(t))
    return toks


@dataclass
class Passage:
    file: str  # path relative to the evidence folder
    line: int
    text: str
    structured: bool = False
    tokens: list[str] = field(default_factory=list)


@dataclass
class Hit:
    passage: Passage
    bm25: float
    coverage: float  # idf-weighted share of query terms found in the passage
    matched: int  # distinct query terms matched


def _norm_ws(text: str) -> str:
    return " ".join(text.split())


def _passages_text(rel: str, text: str) -> list[Passage]:
    out: list[Passage] = []
    buf: list[str] = []
    start = 1
    lines = text.splitlines()

    def flush(end_line: int) -> None:
        nonlocal buf
        if buf:
            # Long paragraphs are chunked into 6-line windows.
            for k in range(0, len(buf), 6):
                chunk = " ".join(s.strip() for s in buf[k : k + 6]).strip()
                if chunk:
                    out.append(Passage(rel, start + k, chunk))
        buf = []

    in_front = bool(lines and lines[0].strip() == "---")
    for i, line in enumerate(lines, start=1):
        if in_front:
            if i > 1 and line.strip() in ("---", "..."):
                in_front = False
            continue
        s = line.strip()
        if not s or s.startswith("#"):
            flush(i)
            if s.startswith("#"):
                out.append(Passage(rel, i, s.lstrip("#").strip()))
            start = i + 1
            continue
        if not buf:
            start = i
        buf.append(s.lstrip("-*> ").strip())
    flush(len(lines))
    return out


def _passages_csv(rel: str, text: str) -> list[Passage]:
    out: list[Passage] = []
    reader = csv.reader(io.StringIO(text))
    header: list[str] | None = None
    for row in reader:
        if not any(c.strip() for c in row):
            continue
        if header is None:
            header = [h.strip() for h in row]
            continue
        pairs = [f"{header[k] if k < len(header) else k}: {v.strip()}" for k, v in enumerate(row)
                 if v.strip()]
        out.append(Passage(rel, reader.line_num, "; ".join(pairs), structured=True))
    return out


_CUE_TIME = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3}\s*-->")
_VOICE = re.compile(r"<v(?:\.[^\s>]+)?\s+([^>]+)>")


def _passages_subs(rel: str, text: str) -> list[Passage]:
    cues: list[tuple[int, str]] = []
    pending: list[str] = []
    pline = 0
    for i, line in enumerate(text.splitlines(), start=1):
        s = line.strip()
        if not s or s == "WEBVTT" or s.startswith(("NOTE", "STYLE", "REGION")) or s.isdigit():
            if pending:
                cues.append((pline, " ".join(pending)))
                pending = []
            continue
        if _CUE_TIME.search(s):
            if pending:
                cues.append((pline, " ".join(pending)))
                pending = []
            continue
        s = _VOICE.sub(lambda m: m.group(1).strip() + ": ", s)
        s = re.sub(r"</?[^>]{1,40}>", "", s)
        if not pending:
            pline = i
        pending.append(s)
    if pending:
        cues.append((pline, " ".join(pending)))
    # Group cues into windows of 3 so short lines still carry context.
    out = []
    for k in range(0, len(cues), 3):
        group = cues[k : k + 3]
        out.append(Passage(rel, group[0][0], " ".join(t for _, t in group)))
    return out


def _flatten(obj: object, prefix: str = "", depth: int = 0) -> list[str]:
    if depth > 8:
        return []
    if isinstance(obj, dict):
        parts: list[str] = []
        for k, v in list(obj.items())[:200]:
            key = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, (dict, list)):
                parts.extend(_flatten(v, key, depth + 1))
            else:
                parts.append(f"{key}: {v}")
        return parts
    if isinstance(obj, list):
        parts = []
        for v in obj[:1000]:
            parts.extend(_flatten(v, prefix, depth + 1))
        return parts
    return [f"{prefix}: {obj}" if prefix else str(obj)]


def _line_of(text: str, needle: str, default: int = 1) -> int:
    if not needle:
        return default
    idx = text.find(needle)
    return text.count("\n", 0, idx) + 1 if idx >= 0 else default


def _passages_json(rel: str, text: str) -> list[Passage]:
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        return _passages_text(rel, text)
    records: list[object]
    context = ""
    if isinstance(data, list):
        records = data[:5000]
    elif isinstance(data, dict):
        lists = [(k, v) for k, v in data.items() if isinstance(v, list)]
        if len(lists) == 1:
            # Carry top-level scalars (e.g. survey name) into every record for context.
            scalars = [f"{k}: {v}" for k, v in data.items()
                       if not isinstance(v, (dict, list))][:10]
            context = "; ".join([*scalars, str(lists[0][0])])
            records = lists[0][1][:5000]
        else:
            records = [data]
    else:
        records = [data]
    out = []
    for rec in records:
        parts = _flatten(rec)
        body = "; ".join(([context] if context else []) + parts)
        first_val = ""
        if isinstance(rec, dict):
            for v in rec.values():
                if isinstance(v, str) and v:
                    first_val = json.dumps(v)[1:-1]
                    break
        out.append(Passage(rel, _line_of(text, first_val), body, structured=True))
    return out


def passages_for(rel: str, suffix: str, text: str) -> list[Passage]:
    if suffix == ".csv":
        return _passages_csv(rel, text)
    if suffix in (".vtt", ".srt"):
        return _passages_subs(rel, text)
    if suffix == ".json":
        return _passages_json(rel, text)
    return _passages_text(rel, text)


class Corpus:
    """Evidence passages plus a BM25 index."""

    def __init__(self, passages: list[Passage], raw: dict[str, str], root: str = "") -> None:
        self.passages = passages
        self.raw = raw  # rel path -> full text
        self.root = root
        self.k1 = 1.5
        self.b = 0.75
        for p in passages:
            p.tokens = tokenize(p.text)
        self.df: Counter[str] = Counter()
        # Inverted index: term -> [(passage index, term frequency)].
        self.postings: dict[str, list[tuple[int, int]]] = {}
        for i, p in enumerate(passages):
            tf = Counter(p.tokens)
            self.df.update(tf.keys())
            for term, f in tf.items():
                self.postings.setdefault(term, []).append((i, f))
        self.n = len(passages)
        self.avgdl = (sum(len(p.tokens) for p in passages) / self.n) if self.n else 0.0
        self._norm_raw = {k: _norm_quote(v) for k, v in raw.items()}

    @property
    def files(self) -> list[str]:
        return sorted(self.raw)

    def idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def search(self, query: str, limit: int = 5, files: set[str] | None = None) -> list[Hit]:
        q = list(dict.fromkeys(tokenize(query)))
        if not q or not self.n:
            return []
        weights = {t: self.idf(t) for t in q}
        total_w = sum(weights.values()) or 1.0
        scores: dict[int, float] = {}
        cover: dict[int, float] = {}
        matched: Counter[int] = Counter()
        avgdl = self.avgdl or 1.0
        for t in q:
            w = weights[t]
            for i, f in self.postings.get(t, ()):
                p = self.passages[i]
                if files is not None and p.file not in files:
                    continue
                dl = len(p.tokens) or 1
                scores[i] = scores.get(i, 0.0) + w * f * (self.k1 + 1) / (
                    f + self.k1 * (1 - self.b + self.b * dl / avgdl))
                cover[i] = cover.get(i, 0.0) + w
                matched[i] += 1
        hits = [Hit(self.passages[i], sc, cover[i] / total_w, matched[i])
                for i, sc in scores.items()]
        hits.sort(key=lambda h: (-h.bm25, h.passage.file, h.passage.line))
        return hits[:limit]

    def resolve_file(self, ref: str) -> str | None:
        """Map a file reference like 'research/metrics.csv' to a corpus file."""
        ref = ref.replace("\\", "/").lstrip("./")
        ref_l = ref.lower()
        for f in self.raw:
            fl = f.lower()
            if fl == ref_l or fl.endswith("/" + ref_l) or ref_l.endswith("/" + fl):
                return f
        base = ref_l.rsplit("/", 1)[-1]
        for f in self.raw:
            if f.lower().rsplit("/", 1)[-1] == base:
                return f
        return None

    def passages_with(self, token: str) -> list[Passage]:
        """Passages containing an id such as SUP-1042 (case-insensitive, word-bounded)."""
        pat = re.compile(rf"(?<![\w-]){re.escape(token)}(?![\w])", re.IGNORECASE)
        return [p for p in self.passages if pat.search(p.text)]

    def find_quote(self, quote: str, files: set[str] | None = None) -> tuple[str, int] | None:
        """Locate a verbatim quote (case/whitespace/punctuation-quote insensitive)."""
        nq = _norm_quote(quote)
        if len(nq) < 8:
            return None
        for f, norm in self._norm_raw.items():
            if files is not None and f not in files:
                continue
            idx = norm.find(nq)
            if idx >= 0:
                return f, _approx_line(self.raw[f], norm, idx)
        return None


def _norm_quote(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[\"“”‘’'`]", "", text)
    text = re.sub(r"[^\w%$]+", " ", text)
    return " " + " ".join(text.split()) + " "


def _approx_line(raw: str, norm: str, idx: int) -> int:
    # Map a position in the normalised text back to a line by proportional word count.
    words_before = len(norm[:idx].split())
    count = 0
    for i, line in enumerate(raw.splitlines(), start=1):
        count += len(_norm_quote(line).split())
        if count > words_before:
            return i
    return 1


def load_corpus(folder: str | Path) -> Corpus:
    root = Path(folder)
    if not root.is_dir():
        raise ValueError(f"evidence folder not found: {folder}")
    passages: list[Passage] = []
    raw: dict[str, str] = {}
    total = 0
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in sorted(filenames):
            p = Path(dirpath) / name
            suffix = p.suffix.lower()
            if suffix not in EVIDENCE_EXTS or name.startswith(".") or p.is_symlink():
                continue
            size = p.stat().st_size
            if size > MAX_FILE_BYTES or total + size > MAX_TOTAL_BYTES or len(raw) >= MAX_FILES:
                continue
            total += size
            text = p.read_text(encoding="utf-8", errors="replace")
            rel = p.relative_to(root).as_posix()
            raw[rel] = text
            for ps in passages_for(rel, suffix, text):
                ps.structured = ps.structured or suffix in STRUCTURED
                passages.append(ps)
    return Corpus(passages, raw, str(root))


def empty_corpus() -> Corpus:
    return Corpus([], {}, "")


def snippet(text: str, limit: int = 220) -> str:
    text = _norm_ws(text)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"
