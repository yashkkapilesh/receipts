"""Command-line interface: ``receipts PRD.md --evidence ./research``."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys
from pathlib import Path

from . import __version__
from .badge import badge_markdown
from .corpus import Corpus, empty_corpus, load_corpus
from .engine import Options, analyze
from .models import UNSUPPORTED, Report
from .parse import parse_file
from .redact import Redactor
from .redact import apply as apply_redaction
from .report import FORMATS, render, render_sarif, render_summary
from .report.jsonout import to_dict
from .rules import load_ruleset

DEMO_DIR = Path(__file__).parent / "demo"
DOC_EXTS = {".md", ".markdown", ".txt", ".html", ".htm"}

EPILOG = """examples:
  receipts --demo                               keyless demo on the bundled example PRD
  receipts PRD.md --evidence ./research         grade a PRD against your research folder
  receipts PRD.md -e research -f html -o report.html
  receipts PRD.md -e research --out-dir receipts-out --rewrite-suggestions
  receipts docs/*.md -e research --fail-under 50          CI gate (exit 1 if below)

exit codes: 0 ok, 1 gate failed (--fail-under / --max-unsupported), 2 usage or input error
"""


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="receipts",
        description="Show me the receipts: grade every claim in a PRD as Evidence, Assumption, "
                    "Opinion or Unsupported, link it to a quote, metric or ticket, and compute "
                    "an Evidence Score. Deterministic, local, stdlib-only.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("files", nargs="*", help="PRD files (.md, .txt, .html)")
    p.add_argument("-e", "--evidence", metavar="DIR",
                   help="research folder (.md .txt .csv .vtt .srt .json) to verify claims against")
    p.add_argument("-f", "--format", choices=FORMATS, default="text", help="stdout format")
    p.add_argument("-o", "--output", metavar="FILE", help="write the --format output to FILE")
    p.add_argument("--out-dir", metavar="DIR",
                   help="write HTML, Markdown, JSON, SVG card, SARIF and badge for every document")
    p.add_argument("--summary", metavar="FILE",
                   help="append a Markdown summary (e.g. $GITHUB_STEP_SUMMARY)")
    p.add_argument("--fail-under", type=float, metavar="N",
                   help="exit 1 if any document's score is below N (0-100)")
    p.add_argument("--fail-metric", choices=("score", "weighted"), default="score",
                   help="which score --fail-under checks (default: score)")
    p.add_argument("--max-unsupported", type=int, metavar="N",
                   help="exit 1 if any document has more than N unsupported claims")
    p.add_argument("--strict", action="store_true",
                   help="external citations (URLs, named sources) must be verified locally")
    p.add_argument("--min-match", type=float, default=0.35, metavar="F",
                   help="minimum evidence match strength 0-1 for automatic linking (default 0.35)")
    p.add_argument("--rewrite-suggestions", action="store_true",
                   help="add deterministic rewrite suggestions to every claim")
    p.add_argument("--rules", metavar="FILE", help="extra rules JSON (see CONTRIBUTING.md)")
    p.add_argument("--files-from", metavar="FILE",
                   help="read document paths from FILE (one per line), e.g. changed files in a PR")
    p.add_argument("--include", action="append", metavar="GLOB", default=[],
                   help="only grade paths matching GLOB (repeatable; * also matches /)")
    p.add_argument("--redact", action="store_true",
                   help="redact emails and phone numbers in evidence snippets and LLM payloads")
    p.add_argument("--redact-names", metavar="LIST", default="",
                   help="comma-separated names to redact (implies --redact)")
    p.add_argument("--llm", action="store_true",
                   help="optional BYOK LLM pass on borderline claims (sends those sentences only)")
    p.add_argument("--llm-override", action="store_true",
                   help="let LLM labels replace deterministic ones (never to Evidence)")
    p.add_argument("--provider", choices=("auto", "anthropic", "openai", "ollama"),
                   default="auto", help="LLM provider (default: from env vars)")
    p.add_argument("--model", help="LLM model name (or env RECEIPTS_MODEL)")
    p.add_argument("--demo", action="store_true",
                   help="run on the bundled example PRD and research folder (no key needed)")
    p.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    p.add_argument("-q", "--quiet", action="store_true", help="only print errors and gate result")
    p.add_argument("--version", action="version", version=f"receipts {__version__}")
    return p


def _collect_files(args: argparse.Namespace) -> list[str]:
    files = list(args.files)
    if args.files_from:
        text = Path(args.files_from).read_text(encoding="utf-8")
        files.extend(line.strip() for line in text.splitlines() if line.strip())
    out = []
    seen = set()
    for f in files:
        if f in seen:
            continue
        seen.add(f)
        if args.include and not any(fnmatch.fnmatch(f, g) for g in args.include):
            continue
        if Path(f).suffix.lower() not in DOC_EXTS:
            continue
        if args.files_from and not Path(f).is_file():
            continue  # deleted in the PR
        out.append(f)
    return out


def _display(path: str | None, demo: bool = False) -> str:
    """Path shown in reports: relative to the working directory when possible."""
    if not path:
        return ""
    p = Path(path)
    if demo and DEMO_DIR in (p, *p.parents):
        return (Path("demo") / p.relative_to(DEMO_DIR)).as_posix()
    try:
        rel = os.path.relpath(p)
    except ValueError:
        return p.as_posix()
    return Path(rel).as_posix() if not rel.startswith("..") else p.as_posix()


def _write(path: str | Path, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _gate(reports: list[Report], args: argparse.Namespace) -> list[str]:
    failures = []
    for r in reports:
        value = r.score.score if args.fail_metric == "score" else r.score.weighted
        if args.fail_under is not None and value < args.fail_under:
            failures.append(f"{r.document.path}: {args.fail_metric} {value:g}% < "
                            f"{args.fail_under:g}%")
        unsupported = r.score.counts.get(UNSUPPORTED, 0)
        if args.max_unsupported is not None and unsupported > args.max_unsupported:
            failures.append(f"{r.document.path}: {unsupported} unsupported > "
                            f"{args.max_unsupported}")
    return failures


def _write_out_dir(reports: list[Report], out_dir: str) -> None:
    root = Path(out_dir)
    used: set[str] = set()
    index = []
    for r in reports:
        stem = Path(r.document.path).stem or "document"
        name = stem
        k = 2
        while name in used:
            name = f"{stem}-{k}"
            k += 1
        used.add(name)
        for fmt, ext in (("html", "html"), ("md", "md"), ("json", "json"), ("svg", "svg")):
            _write(root / f"{name}.receipts.{ext}", render(r, fmt))
        _write(root / f"{name}.badge.md", badge_markdown(r.score.score) + "\n")
        index.append({"document": r.document.path, "name": name,
                      "evidence_score": r.score.score, "weighted_score": r.score.weighted,
                      "backed": r.score.backed, "total": r.score.total,
                      "unsupported": r.score.counts.get(UNSUPPORTED, 0)})
    _write(root / "receipts.sarif", render_sarif(reports))
    lowest = min((d["evidence_score"] for d in index), default=None)
    _write(root / "summary.json", json.dumps({"documents": index, "lowest_score": lowest},
                                             indent=2) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.redact_names:
        args.redact = True
    if args.llm_override:
        args.llm = True
    if args.demo:
        args.files = [str(DEMO_DIR / "prd-smart-reminders.md")]
        args.evidence = args.evidence or str(DEMO_DIR / "research")
        args.rewrite_suggestions = True
    try:
        files = _collect_files(args)
    except OSError as exc:
        print(f"receipts: error: {exc}", file=sys.stderr)
        return 2
    if not files:
        if args.files_from or args.include:
            msg = "receipts: no matching PRDs to grade."
            print(msg, file=sys.stderr)
            if args.summary:
                with open(args.summary, "a", encoding="utf-8") as fh:
                    fh.write(render_summary([]))
            if args.out_dir:
                _write_out_dir([], args.out_dir)
            return 0
        parser.print_usage(sys.stderr)
        print("receipts: error: give a PRD file or try `receipts --demo`", file=sys.stderr)
        return 2
    if len(files) > 1 and args.format in ("html", "svg") and not args.out_dir:
        print("receipts: error: use --out-dir for HTML/SVG output with several documents",
              file=sys.stderr)
        return 2
    try:
        rules = load_ruleset(args.rules)
        corpus: Corpus = load_corpus(args.evidence) if args.evidence else empty_corpus()
    except (OSError, ValueError) as exc:
        print(f"receipts: error: {exc}", file=sys.stderr)
        return 2
    opts = Options(min_match=args.min_match, strict=args.strict,
                   rewrite=args.rewrite_suggestions, rules=rules)
    redactor = Redactor(args.redact, args.redact_names.split(","))
    reports: list[Report] = []
    for f in files:
        try:
            doc = parse_file(f)
        except (OSError, ValueError) as exc:
            print(f"receipts: error: {exc}", file=sys.stderr)
            return 2
        doc.path = _display(f, args.demo)
        r = analyze(doc, corpus, opts, evidence_dir=_display(args.evidence, args.demo))
        r.settings["evidence_file_names"] = corpus.files
        apply_redaction(r, redactor)
        if args.llm:
            from .llm import LLMError, apply_llm

            try:
                apply_llm(r, args.provider, args.model, args.llm_override,
                          notify=None if not args.quiet else (lambda _m: None))
            except LLMError as exc:
                print(f"receipts: error: {exc}", file=sys.stderr)
                return 2
            if args.rewrite_suggestions:
                from .suggest import suggest

                for c in r.claims:
                    c.suggestion = suggest(c)
        r.settings.pop("evidence_file_names", None)
        reports.append(r)

    color = (not args.no_color and not os.environ.get("NO_COLOR") and sys.stdout.isatty()
             and not args.output)
    if args.format == "json" and len(reports) > 1:
        output = json.dumps({"documents": [to_dict(r) for r in reports]}, indent=2,
                            ensure_ascii=False) + "\n"
    elif args.format == "sarif":
        output = render_sarif(reports)
    else:
        output = "\n".join(render(r, args.format, color=color) for r in reports)
    if args.output:
        _write(args.output, output)
    elif not args.quiet:
        sys.stdout.write(output)
    if args.out_dir:
        _write_out_dir(reports, args.out_dir)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as fh:
            fh.write(render_summary(reports, args.fail_under, args.fail_metric))

    failures = _gate(reports, args)
    for msg in failures:
        print(f"receipts: gate failed: {msg}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
