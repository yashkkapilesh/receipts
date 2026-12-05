"""The deterministic core: extract claims, link evidence, classify, score."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import numbers as nums
from .citations import URL, find_citations
from .corpus import Corpus, Hit, Passage, empty_corpus, snippet
from .models import (
    ASSUMPTION,
    EVIDENCE,
    LABELS,
    OPINION,
    UNSUPPORTED,
    Citation,
    Claim,
    Document,
    EvidenceLink,
    Report,
    Score,
    Sentence,
)
from .rules import (
    ASSUMPTION_SECTIONS,
    DECISION_SECTIONS,
    DEFAULT_WEIGHT,
    PREDICTION_RULE,
    SOURCE_SECTIONS,
    RuleSet,
    all_matches,
    first_match,
)

QUOTE = re.compile(r"[\"“]([^\"“”]{8,400})[\"”]")
_CITE_NOISE = re.compile(
    r"\((?:source|src|via|per|data|ref|see)\s*[:\-][^)]*\)|\[\^[^\]]+\]", re.IGNORECASE)


@dataclass
class Options:
    min_match: float = 0.35
    strict: bool = False
    rewrite: bool = False
    rules: RuleSet = field(default_factory=RuleSet)


# --------------------------------------------------------------------------- extraction
def section_weight(section: str, rules: RuleSet) -> tuple[float, str]:
    parts = [p.strip().lower() for p in section.split("›") if p.strip()]
    for part in reversed(parts):
        for sw in rules.sections:
            if any(k in part for k in sw.keywords):
                return sw.weight, sw.importance
    return DEFAULT_WEIGHT.weight, DEFAULT_WEIGHT.importance


def _nearest(section: str) -> str:
    return section.split("›")[-1].strip().lower() if section else ""


def is_source_section(section: str) -> bool:
    """Sections that hold sources (appendix) or decisions (requirements, non-goals)."""
    near = _nearest(section)
    if any(near.startswith(s) for s in SOURCE_SECTIONS):
        return True
    return any(k in near for k in DECISION_SECTIONS)


def quotes_in(text: str) -> list[str]:
    return [q.strip() for q in QUOTE.findall(text) if len(q.split()) >= 3]


def extract_claims(doc: Document, rules: RuleSet) -> list[Claim]:
    claims: list[Claim] = []
    for idx, s in enumerate(doc.sentences):
        block = doc.blocks[s.block]
        if block.kind not in ("para", "item", "quote"):
            continue
        if is_source_section(s.section):
            continue
        text = s.text.strip()
        if text.endswith("?") or len(text.split()) < 4:
            continue
        if first_match(rules.non_claim, text):
            continue
        triggers = all_matches(rules.claim, text)
        if quotes_in(s.raw):
            triggers.append("quote")
        if not triggers:
            continue
        weight, importance = section_weight(s.section, rules)
        claims.append(Claim(
            id=f"C{len(claims) + 1}",
            text=text,
            line=s.line,
            section=s.section,
            triggers=triggers,
            weight=weight,
            importance=importance,
            sentence_index=idx,
        ))
    return claims


# --------------------------------------------------------------------------- linking
def _query_text(text: str) -> str:
    return URL.sub(" ", _CITE_NOISE.sub(" ", text))


def _interview_passages(corpus: Corpus, value: str) -> list[Passage]:
    v = value.lstrip("#")
    m = re.match(r"([A-Za-z]*)0*(\d+)$", v)
    if not m:
        return corpus.passages_with(v)
    prefix, num = m.group(1), m.group(2)
    if prefix and len(prefix) >= 2:
        direct = corpus.passages_with(v)
        if direct:
            return direct
    pat = re.compile(rf"(?:interview|participant|respondent|int|p|#)[\s#_-]*0*{num}(?!\d)",
                     re.IGNORECASE)
    files = {f for f in corpus.raw if pat.search(f.rsplit("/", 1)[-1])}
    if files:
        return [p for p in corpus.passages if p.file in files]
    return [p for p in corpus.passages if pat.search(p.text)]


def resolve_citations(cits: list[Citation], corpus: Corpus
                      ) -> tuple[list[Passage], list[str], list[Citation]]:
    """Return (local passages, unresolved local refs, external citations)."""
    pool: list[Passage] = []
    unresolved: list[str] = []
    external: list[Citation] = []
    have_corpus = corpus.n > 0
    for c in cits:
        if c.kind == "file":
            ref, _, line = c.value.partition(":")
            f = corpus.resolve_file(ref) if have_corpus else None
            if f:
                ps = [p for p in corpus.passages if p.file == f]
                if line.isdigit():
                    ln = int(line)
                    ps.sort(key=lambda p: abs(p.line - ln))
                pool.extend(ps)
            elif have_corpus:
                unresolved.append(c.value)
            else:
                external.append(c)
        elif c.kind in ("ticket", "interview"):
            if not have_corpus:
                external.append(c)
                continue
            ps = (corpus.passages_with(c.value) if c.kind == "ticket"
                  else _interview_passages(corpus, c.value))
            if ps:
                pool.extend(ps)
            else:
                unresolved.append(c.value)
        elif c.kind == "footnote":
            # Footnote contents are scanned separately; a footnote with plain text is a
            # named (external) source.
            nested = find_citations(c.resolved) if c.resolved else []
            if c.resolved and not nested:
                external.append(c)
        else:  # url, source
            external.append(c)
    seen: set[tuple[str, int]] = set()
    uniq = []
    for p in pool:
        if (p.file, p.line) not in seen:
            seen.add((p.file, p.line))
            uniq.append(p)
    return uniq, unresolved, external


def _rank_pool(corpus: Corpus, query: str, pool: list[Passage]) -> list[Passage]:
    if not pool:
        return []
    ids = {(p.file, p.line) for p in pool}
    hits = corpus.search(query, limit=len(corpus.passages), files={p.file for p in pool})
    ranked = [h.passage for h in hits if (h.passage.file, h.passage.line) in ids]
    rest = [p for p in pool if p not in ranked]
    return ranked + rest


def _link(p: Passage, method: str, verified: bool, score: float = 0.0) -> EvidenceLink:
    return EvidenceLink(p.file, p.line, snippet(p.text), method, round(score, 3), verified)


def _missing_msg(missing: list[nums.Num], p: Passage | None) -> str:
    said = ""
    if p is not None and missing:
        found = nums.same_unit_numbers(missing[0], p.text, p.structured)
        if found:
            said = f" (source says {', '.join(found)})"
    where = f" {p.file}:{p.line}" if p is not None else ""
    vals = ", ".join(str(m) for m in missing)
    return f"number not found in source{where}: {vals}{said}"


def _hint(claim: Claim, hits: list[Hit], min_match: float) -> None:
    for h in hits:
        if h.coverage >= min_match * 0.7 and h.matched >= 2:
            claim.links.append(_link(h.passage, "suggested", False, h.coverage))
            return


# --------------------------------------------------------------------------- classify
def classify(claim: Claim, sentence: Sentence, doc: Document, corpus: Corpus,
             opts: Options) -> None:
    text = claim.text
    rules = opts.rules
    claim.citations = find_citations(sentence.raw, doc.footnotes)
    claim_nums = nums.claim_numbers(_query_text(text))
    claim.numbers = [n.raw for n in claim_nums]
    claim.quotes = quotes_in(sentence.raw)
    query = _query_text(text)
    have_corpus = corpus.n > 0

    def decide(label: str, rule: str, reason: str) -> None:
        claim.label, claim.rule, claim.reason = label, rule, reason

    # 1. Explicit citations ------------------------------------------------------------
    if claim.citations:
        pool, unresolved, external = resolve_citations(claim.citations, corpus)
        if pool:
            ranked = _rank_pool(corpus, query, pool)
            best = ranked[0]
            if claim_nums:
                good = [p for p in ranked
                        if not nums.find_missing(claim_nums, p.text, p.structured)]
                if not good:
                    missing = nums.find_missing(claim_nums, best.text, best.structured)
                    claim.links.append(_link(best, "explicit", False))
                    claim.issues.append(_missing_msg(missing, best))
                    decide(UNSUPPORTED, "number-not-in-source",
                           "Cited source does not contain the claimed number.")
                    return
                best = good[0]
            if claim.quotes:
                files = {p.file for p in pool}
                for q in claim.quotes:
                    if corpus.find_quote(q, files) is None:
                        claim.links.append(_link(best, "explicit", False))
                        claim.issues.append(f"quote not found verbatim in cited source: “{q}”")
                        decide(UNSUPPORTED, "quote-not-verbatim",
                               "Quoted text is not in the cited source.")
                        return
            claim.links.append(_link(best, "explicit", True))
            decide(EVIDENCE, "explicit-citation-verified",
                   "Cited source found in the evidence folder" +
                   (" and numbers match." if claim_nums else "."))
            return
        if unresolved and not external:
            claim.issues.append(
                "cited source not found in evidence folder: " + ", ".join(unresolved))
            decide(UNSUPPORTED, "citation-not-found",
                   "The cited ticket/file/interview is not in the evidence folder.")
            return
        if external:
            ext = external[0]
            label = ext.resolved or ext.value
            claim.links.append(EvidenceLink(ext.value if ext.kind != "footnote" else
                                            f"[^{ext.value}]", 0, snippet(label, 160),
                                            "external", 0.0, False))
            if opts.strict:
                claim.issues.append("external citation cannot be verified offline (--strict)")
                decide(UNSUPPORTED, "citation-unverifiable",
                       "Strict mode: external citations must be verified locally.")
                return
            if claim_nums:
                claim.issues.append("external source: numbers not checked offline")
            decide(EVIDENCE, "explicit-citation-external",
                   f"Author cites an external source ({ext.kind}); not verified offline.")
            return

    hits = corpus.search(query, limit=10) if have_corpus else []

    # 2. First-person stance -> Opinion ------------------------------------------------
    stance = first_match(rules.stance, text)
    if stance:
        decide(OPINION, "first-person-stance", "Stated as a personal view.")
        _hint(claim, hits, opts.min_match)
        return
    # 3. Hedged language -> Assumption -------------------------------------------------
    hedge = first_match(rules.hedge, text)
    if hedge:
        decide(ASSUMPTION, "hedged-language", "Hedged wording signals a belief, not a fact.")
        _hint(claim, hits, opts.min_match)
        return
    # 4. Declared assumptions section ---------------------------------------------------
    near = _nearest(claim.section)
    if any(k in near for k in ASSUMPTION_SECTIONS):
        decide(ASSUMPTION, "assumption-section", "Listed under an assumptions heading.")
        _hint(claim, hits, opts.min_match)
        return
    # 5. Causal prediction without a source --------------------------------------------
    if PREDICTION_RULE.pattern.search(text):
        decide(ASSUMPTION, "unsourced-prediction",
               "Predicts an outcome without a source; treat as a hypothesis to test.")
        _hint(claim, hits, opts.min_match)
        return
    # 6. Quoted text must exist verbatim ------------------------------------------------
    if claim.quotes and have_corpus:
        located = [corpus.find_quote(q) for q in claim.quotes]
        if all(located):
            f, ln = located[0]  # type: ignore[misc]
            ps = [p for p in corpus.passages if p.file == f]
            ps.sort(key=lambda p: (p.line > ln, abs(p.line - ln)))
            p = ps[0] if ps else Passage(f, ln, claim.quotes[0])
            missing = [m for m in claim_nums if nums.find_missing([m], corpus.raw[f])]
            if not missing:
                claim.links.append(EvidenceLink(f, ln, snippet(p.text), "quote", 1.0, True))
                decide(EVIDENCE, "verbatim-quote", "Quote found verbatim in the evidence folder.")
                return
        bad = [q for q, loc in zip(claim.quotes, located, strict=True) if loc is None]
        if bad:
            claim.issues.append(f"quote not found verbatim in evidence: “{bad[0]}”")
            _hint(claim, hits, opts.min_match)
            decide(UNSUPPORTED, "quote-not-verbatim",
                   "Quoted text does not appear in any evidence file.")
            return
    # 7. Automatic BM25 matching ---------------------------------------------------------
    candidates = [h for h in hits if h.coverage >= opts.min_match and h.matched >= 2]
    if candidates:
        if claim_nums:
            good = [h for h in candidates if not nums.find_missing(
                claim_nums, h.passage.text, h.passage.structured)]
            if good:
                claim.links.append(_link(good[0].passage, "auto", True, good[0].coverage))
                decide(EVIDENCE, "auto-matched-verified",
                       "Matching passage found and every number in the claim appears in it.")
                return
            top = candidates[0]
            missing = nums.find_missing(claim_nums, top.passage.text, top.passage.structured)
            claim.links.append(_link(top.passage, "auto", False, top.coverage))
            claim.issues.append(_missing_msg(missing, top.passage))
            decide(UNSUPPORTED, "number-not-in-source",
                   "Related source found, but it does not contain the claimed number.")
            return
        if not first_match(rules.opinion, text) or candidates[0].coverage >= opts.min_match + 0.15:
            top = candidates[0]
            claim.links.append(_link(top.passage, "auto", True, top.coverage))
            decide(EVIDENCE, "auto-matched", "Matching passage found in the evidence folder.")
            return
    # 8. Evaluative language -> Opinion ------------------------------------------------
    if first_match(rules.opinion, text) and not claim_nums:
        decide(OPINION, "evaluative-language", "Subjective / evaluative wording.")
        _hint(claim, hits, opts.min_match)
        return
    # 9. Nothing backs it up --------------------------------------------------------------
    decide(UNSUPPORTED, "no-source",
           "Factual-sounding claim with no citation or matching evidence.")
    _hint(claim, hits, opts.min_match)


# --------------------------------------------------------------------------- scoring
def compute_score(claims: list[Claim]) -> Score:
    counts = {label: 0 for label in LABELS}
    for c in claims:
        counts[c.label] = counts.get(c.label, 0) + 1
    total = len(claims)
    backed = counts[EVIDENCE]
    total_w = sum(c.weight for c in claims)
    backed_w = sum(c.weight for c in claims if c.label == EVIDENCE)
    score = round(100.0 * backed / total, 1) if total else 0.0
    weighted = round(100.0 * backed_w / total_w, 1) if total_w else 0.0
    return Score(total, counts, score, weighted)


def analyze(doc: Document, corpus: Corpus | None = None, opts: Options | None = None,
            evidence_dir: str = "") -> Report:
    from .suggest import suggest  # local import keeps module graph acyclic

    corpus = corpus or empty_corpus()
    opts = opts or Options()
    claims = extract_claims(doc, opts.rules)
    for c in claims:
        classify(c, doc.sentences[c.sentence_index], doc, corpus, opts)
        if opts.rewrite:
            c.suggestion = suggest(c)
    return Report(
        document=doc,
        claims=claims,
        score=compute_score(claims),
        evidence_dir=evidence_dir,
        evidence_files=len(corpus.raw),
        settings={"min_match": opts.min_match, "strict": opts.strict},
    )
