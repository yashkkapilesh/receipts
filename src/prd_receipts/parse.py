"""Parse .md / .txt / .html documents into blocks and line-numbered sentences."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from typing import ClassVar

from .models import Block, Document, Sentence

MAX_DOC_BYTES = 2 * 1024 * 1024  # 2 MiB per input document

_ATX = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^\s{0,3}(```|~~~)")
_HR = re.compile(r"^\s{0,3}(?:\*\s*){3,}$|^\s{0,3}(?:-\s*){3,}$|^\s{0,3}(?:_\s*){3,}$")
_SETEXT = re.compile(r"^\s{0,3}(=+|-+)\s*$")
_FOOTDEF = re.compile(r"^\s{0,3}\[\^([^\]]+)\]:\s*(.*)$")
_LINKDEF = re.compile(r"^\s{0,3}\[[^\]^][^\]]*\]:\s*\S+")
_ITEM = re.compile(r"^(\s*)(?:[-*+]|\d{1,3}[.)])\s+(?:\[[ xX]\]\s+)?(.*)$")
_QUOTE = re.compile(r"^\s{0,3}>\s?(.*)$")
_TABLE = re.compile(r"^\s*\|")

_INLINE_SUBS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"!\[[^\]]*\]\([^)]*\)"), ""),
    (re.compile(r"\[([^\]]+)\]\((?:[^)\s]+)(?:\s+\"[^\"]*\")?\)"), r"\1"),
    (re.compile(r"\[\^[^\]]+\]"), ""),
    (re.compile(r"(\*\*|__)(.+?)\1"), r"\2"),
    (re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])"), r"\1"),
    (re.compile(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])"), r"\1"),
    (re.compile(r"`([^`]+)`"), r"\1"),
    (re.compile(r"<[^>]{1,200}>"), ""),
    (re.compile(r"\s+"), " "),
]

_ABBREV = {
    "e.g", "i.e", "etc", "vs", "mr", "mrs", "ms", "dr", "approx", "inc", "no", "fig", "cf",
    "u.s", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov",
    "dec", "est", "avg", "min", "max", "ca", "al", "ltd", "co", "st",
}
_BOUNDARY = re.compile(r"[.!?]+[\"”’)\]]*(?:\[\^[^\]]+\])*\s+")
_NEXT_START = re.compile(r"[\"“‘(\[]?[A-Z0-9$€£#*_`]")


def clean_inline(text: str) -> str:
    """Strip markdown inline markup, keep the visible words."""
    for pattern, repl in _INLINE_SUBS:
        text = pattern.sub(repl, text)
    return text.strip()


def split_sentences(text: str) -> list[tuple[int, str]]:
    """Split text into sentences. Returns (start_offset, sentence) pairs."""
    out: list[tuple[int, str]] = []
    start = 0
    for m in _BOUNDARY.finditer(text):
        end = m.end()
        if not _NEXT_START.match(text, end):
            continue
        before = text[start:m.start()].rsplit(None, 1)
        last = before[-1].lower().strip("([\"'") if before else ""
        if last in _ABBREV or re.fullmatch(r"[a-z]", last):
            continue
        chunk = text[start:end].strip()
        if chunk:
            out.append((start + (len(text[start:end]) - len(text[start:end].lstrip())), chunk))
        start = end
    tail = text[start:].strip()
    if tail:
        out.append((start + (len(text[start:]) - len(text[start:].lstrip())), tail))
    return out


class _Builder:
    """Collects blocks and turns them into a Document with sentences."""

    def __init__(self, path: str) -> None:
        self.doc = Document(path=path, title="")
        self.path_stack: list[tuple[int, str]] = []
        self.first_block = True

    def heading(self, level: int, text: str, line: int) -> None:
        text = clean_inline(text)
        self.doc.blocks.append(Block("heading", line, text, level))
        if level == 1 and not self.doc.title:
            self.doc.title = text
            if self.first_block:
                self.first_block = False
                return
        self.first_block = False
        while self.path_stack and self.path_stack[-1][0] >= level:
            self.path_stack.pop()
        self.path_stack.append((level, text))

    @property
    def section(self) -> str:
        return " › ".join(t for _, t in self.path_stack)

    def text_block(self, kind: str, lines: list[tuple[int, str]]) -> None:
        if not lines:
            return
        self.first_block = False
        start_line = lines[0][0]
        joined = "\n".join(t for _, t in lines)
        block = Block(kind, start_line, clean_inline(joined))
        bidx = len(self.doc.blocks)
        self.doc.blocks.append(block)
        if kind in ("code", "table", "rule"):
            block.text = joined if kind != "table" else block.text
            return
        # Map each sentence back to its line via the offset into the joined text.
        line_starts = []
        offset = 0
        for ln, t in lines:
            line_starts.append((offset, ln))
            offset += len(t) + 1
        for off, raw in split_sentences(joined):
            line = start_line
            for o, ln in line_starts:
                if o <= off:
                    line = ln
                else:
                    break
            cleaned = clean_inline(raw)
            if not cleaned:
                continue
            block.sentences.append(len(self.doc.sentences))
            self.doc.sentences.append(Sentence(cleaned, raw.replace("\n", " "), line, bidx,
                                               self.section))


def _is_txt_heading(line: str, prev_blank: bool, next_blank: bool) -> bool:
    s = line.strip()
    if not s or len(s) > 60 or not (prev_blank or next_blank):
        return False
    letters = [c for c in s if c.isalpha()]
    if letters and all(c.isupper() for c in letters) and len(letters) >= 3:
        return True
    return s.endswith(":") and len(s.split()) <= 6 and prev_blank


def parse_markdown(text: str, path: str = "<string>", txt_mode: bool = False) -> Document:
    b = _Builder(path)
    lines = text.splitlines()
    i = 0
    n = len(lines)
    para: list[tuple[int, str]] = []
    kind = "para"

    def flush() -> None:
        nonlocal para, kind
        if para:
            b.text_block(kind, para)
        para = []
        kind = "para"

    # YAML front matter
    if lines and lines[0].strip() == "---":
        for j in range(1, min(n, 200)):
            if lines[j].strip() in ("---", "..."):
                i = j + 1
                break
    in_comment = False
    while i < n:
        line = lines[i]
        ln = i + 1
        stripped = line.strip()
        if in_comment:
            if "-->" in line:
                in_comment = False
            i += 1
            continue
        if stripped.startswith("<!--"):
            flush()
            in_comment = "-->" not in stripped
            i += 1
            continue
        fence = _FENCE.match(line)
        if fence:
            flush()
            marker = fence.group(1)
            code: list[tuple[int, str]] = []
            i += 1
            while i < n and not lines[i].strip().startswith(marker):
                code.append((i + 1, lines[i]))
                i += 1
            b.text_block("code", code or [(ln, "")])
            i += 1
            continue
        if not stripped:
            flush()
            i += 1
            continue
        atx = _ATX.match(line)
        if atx and not txt_mode:
            flush()
            b.heading(len(atx.group(1)), atx.group(2), ln)
            i += 1
            continue
        setext = _SETEXT.match(line)
        if setext and kind == "para" and len(para) == 1 and not txt_mode:
            text0 = para[0]
            para = []
            b.heading(1 if setext.group(1).startswith("=") else 2, text0[1], text0[0])
            i += 1
            continue
        if _HR.match(line) and not para:
            b.text_block("rule", [(ln, "")])
            i += 1
            continue
        foot = _FOOTDEF.match(line)
        if foot:
            flush()
            key, body = foot.group(1), [foot.group(2)]
            i += 1
            while i < n and lines[i].startswith(("    ", "\t")) and lines[i].strip():
                body.append(lines[i].strip())
                i += 1
            b.doc.footnotes[key] = " ".join(body).strip()
            continue
        if _LINKDEF.match(line):
            flush()
            i += 1
            continue
        if _TABLE.match(line):
            if kind != "table":
                flush()
                kind = "table"
            if not re.fullmatch(r"[\s|:\-]+", stripped):
                para.append((ln, stripped))
            i += 1
            continue
        if txt_mode:
            prev_blank = i == 0 or not lines[i - 1].strip()
            next_blank = i + 1 >= n or not lines[i + 1].strip()
            if _is_txt_heading(line, prev_blank, next_blank):
                flush()
                b.heading(2, stripped.rstrip(":"), ln)
                i += 1
                continue
        item = _ITEM.match(line)
        if item and not (kind == "para" and para and not item.group(1) and txt_mode):
            flush()
            kind = "item"
            para = [(ln, item.group(2))]
            i += 1
            continue
        quote = _QUOTE.match(line)
        if quote:
            if kind != "quote":
                flush()
                kind = "quote"
            if quote.group(1).strip():
                para.append((ln, quote.group(1)))
            i += 1
            continue
        if kind in ("table", "quote"):
            flush()
        para.append((ln, stripped))
        i += 1
    flush()
    if not b.doc.title:
        b.doc.title = Path(path).stem.replace("-", " ").replace("_", " ")
    return b.doc


class _HTMLDoc(HTMLParser):
    BLOCKS: ClassVar[set[str]] = {"p", "li", "blockquote", "td", "th", "dd", "dt",
                                  "figcaption", "caption"}
    SKIP: ClassVar[set[str]] = {"script", "style", "noscript", "template", "svg", "head", "title"}
    HEADINGS: ClassVar[dict[str, int]] = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}

    def __init__(self, builder: _Builder) -> None:
        super().__init__(convert_charrefs=True)
        self.b = builder
        self.skip = 0
        self.pre = 0
        self.cur: str | None = None
        self.buf: list[str] = []
        self.line = 1
        self.href: list[str | None] = []

    def _open(self, tag: str) -> None:
        self._close()
        self.cur = tag
        self.buf = []
        self.line = self.getpos()[0]

    def _close(self) -> None:
        if self.cur is None:
            return
        text = "".join(self.buf)
        tag = self.cur
        self.cur = None
        self.buf = []
        if not text.strip():
            return
        if tag in self.HEADINGS:
            self.b.heading(self.HEADINGS[tag], " ".join(text.split()), self.line)
            return
        lines = text.split("\n")
        start = self.line
        # leading newlines shift the first text line down
        while lines and not lines[0].strip():
            lines.pop(0)
            start += 1
        pairs = [(start + k, ln.strip()) for k, ln in enumerate(lines) if ln.strip()]
        kind = "code" if tag == "pre" else ("item" if tag == "li" else "para")
        self.b.text_block(kind, pairs)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in self.HEADINGS or tag in self.BLOCKS or tag == "pre":
            self._open(tag)
        elif tag == "br" and self.cur:
            self.buf.append("\n")
        elif tag == "a":
            href = dict(attrs).get("href")
            self.href.append(href)
            if self.cur and href:
                self.buf.append("[")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag == "a":
            href = self.href.pop() if self.href else None
            if self.cur and href:
                self.buf.append(f"]({href.replace(' ', '%20')})")
        elif (tag in self.HEADINGS or tag in self.BLOCKS or tag == "pre") and self.cur == tag:
            self._close()

    def handle_data(self, data: str) -> None:
        if self.skip:
            return
        if self.cur is None:
            if data.strip():
                self._open("p")
                self.line = self.getpos()[0]
            else:
                return
        self.buf.append(data)

    def close(self) -> None:
        super().close()
        self._close()


def parse_html(text: str, path: str = "<string>") -> Document:
    b = _Builder(path)
    parser = _HTMLDoc(b)
    parser.feed(text)
    parser.close()
    if not b.doc.title:
        b.doc.title = Path(path).stem
    return b.doc


def read_text_capped(path: Path, limit: int = MAX_DOC_BYTES) -> str:
    size = path.stat().st_size
    if size > limit:
        raise ValueError(f"{path} is {size} bytes; limit is {limit} bytes")
    return path.read_text(encoding="utf-8", errors="replace")


def parse_file(path: str | Path) -> Document:
    p = Path(path)
    text = read_text_capped(p)
    suffix = p.suffix.lower()
    if suffix in (".html", ".htm"):
        return parse_html(text, str(path))
    return parse_markdown(text, str(path), txt_mode=suffix == ".txt")
