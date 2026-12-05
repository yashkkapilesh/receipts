"""Deterministic rule registry.

Every rule is a plain regular expression with an id and a human description, so the
community can add rules without touching the engine. Extra rules can also be loaded at
runtime from a JSON file with ``--rules my-rules.json`` (see CONTRIBUTING.md).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

FLAGS = re.IGNORECASE


@dataclass(frozen=True)
class Rule:
    id: str
    description: str
    pattern: re.Pattern[str]

    @classmethod
    def make(cls, rid: str, description: str, regex: str, flags: int = FLAGS) -> Rule:
        return cls(rid, description, re.compile(regex, flags))


_SUBJECTS = (
    r"users?|customers?|buyers?|people|teams?|admins?|managers?|clients?|shoppers?|"
    r"merchants?|developers?|members?|subscribers?|prospects?|pms|students|patients|"
    r"drivers|sellers|hosts|guests|employees|owners|operators|engineers|designers|"
    r"leaders|executives|smbs|enterprises|accounts|parents|readers|viewers|players"
)
_NEEDS = (
    r"want|wants|need|needs|hate|hates|love|loves|prefer|prefers|expect|expects|"
    r"struggle|struggles|complain|complains|ask(?:s|ed)? for|demand|demands|churn|churns|"
    r"abandon|abandons|forget|forgets|miss|misses|ignore|ignores|are frustrated|"
    r"are confused|get confused|don't|do not|can't|cannot|rely on|relies on|care about|"
    r"cares about|wish|wishes|switch(?:es)? to|leave|leaves|value|values|trust|distrust|"
    r"said|say|says|told us|tell us|report|reported|mentioned|described|asked"
)

# --- Claim extraction: a sentence is a claim if ANY of these fire -----------------------
CLAIM_RULES: list[Rule] = [
    Rule.make(
        "quantity",
        "Quantity, percentage, money or multiplier",
        r"\d(?:[\d,]*\d)?(?:\.\d+)?\s*(?:%|percent\b|pct\b|x\b|×)"
        r"|[$€£]\s?\d"
        r"|\b\d+(?:\.\d+)?\s*(?:k|m|bn|million|billion|thousand)\b"
        r"|\b\d[\d,]{1,}\s+(?:of\s+)?(?:users|customers|tickets|accounts|teams|people|"
        r"requests|signups|sessions|orders|interviews|interviewees|respondents|companies|"
        r"merchants|minutes|hours|days|complaints|reviews|calls|deals|seats)\b"
        r"|\b(?:half|a third|a quarter|two thirds|twice|double|triple|tripled|doubled)\b"
        r"|\b\d+\s+(?:out\s+)?of\s+\d+\b"
        r"|\bfrom\s+[$€£]?\d[\d,.]*%?\s+to\s+[$€£]?\d"
        r"|\b(?:rose|fell|dropped|grew|jumped|declined|increased|decreased|doubled|tripled|"
        r"halved)\b(?:\s+\w+){0,3}\s+(?:by\s+)?[$€£]?\d",
    ),
    Rule.make(
        "user-need",
        "Claim about what users/customers want, need or hate",
        rf"\b(?:{_SUBJECTS})\b(?:\s+[\w'-]+){{0,5}}?\s+(?:{_NEEDS})\b",
    ),
    Rule.make(
        "comparative",
        "Comparative or superlative claim",
        r"\b\w+er\s+than\b|\b(?:more|less|fewer)\s+(?:\w+\s+){0,2}than\b"
        r"|\b(?:best|worst|fastest|slowest|biggest|largest|highest|lowest|leading|"
        r"cheapest|#1|number one|top-rated|most popular|most requested)\b",
    ),
    Rule.make(
        "causal",
        "Causal or impact claim (will increase / reduce / drive ...)",
        r"\bwill\s+(?:\w+\s+){0,2}?(?:increase|reduce|decrease|cause|drive|boost|improve|"
        r"lift|grow|cut|lower|raise|lead to|result in|unlock|eliminate|double|triple|"
        r"prevent|accelerate|save|generate|retain|convert|win|halve)\b"
        r"|\b(?:leads? to|led to|results? in|resulted in|drives|driven by|causes?|caused by|"
        r"because|due to|thanks to|is the (?:main|top|primary|biggest) (?:reason|driver|cause))\b",
    ),
    Rule.make(
        "market",
        "Market, competitor or industry claim",
        r"\b(?:market|markets|competitors?|competition|industry|tam|sam|som|market share|"
        r"analysts?|gartner|forrester|incumbents?|category leader|trend|trends)\b",
    ),
    Rule.make(
        "universal",
        "Universal claim (everyone / most / nobody / always / never)",
        r"\b(?:everyone|everybody|nobody|no one|no-one|all (?:users|customers|teams|of our)|"
        r"every (?:user|customer|team|admin)|most (?:users|customers|people|teams|admins)|"
        r"always|never|the majority|none of)\b",
    ),
    Rule.make(
        "evaluative",
        "Evaluative / subjective language",
        r"\b(?:terrible|awful|amazing|beautiful|ugly|clunky|intuitive|delightful|elegant|"
        r"obvious|obviously|clearly|painful|frustrating|confusing|broken|outdated|"
        r"seamless|best-in-class|world-class|game[- ]changer|must-have|no-brainer|"
        r"annoying|cumbersome|slick|polished|excellent|horrible|magical|killer)\b",
    ),
    Rule.make(
        "stance",
        "First-person stance (I think / in my opinion)",
        r"\b(?:i think|i feel|we feel|i'm convinced|i am convinced|in my (?:opinion|view)|"
        r"personally|imo|my gut|gut feel)\b",
    ),
    Rule.make(
        "hedged",
        "Hedged belief (we believe / we expect / hypothesis)",
        r"\b(?:we|i|the team)\s+(?:believe|expect|assume|suspect|hypothesi[sz]e|bet|"
        r"anticipate|predict|estimate|hope)\b|\bhypothesis\b|\bour bet\b",
    ),
]

# --- Classification helpers ------------------------------------------------------------
HEDGE_RULES: list[Rule] = [
    Rule.make(
        "hedged-language",
        "Author signals a belief, not a fact",
        r"\b(?:we|i|the team)\s+(?:believe|expect|assume|think|suspect|hypothesi[sz]e|bet|"
        r"anticipate|predict|estimate|hope)\b"
        r"|\b(?:likely|unlikely|probably|possibly|perhaps|maybe|might|may|could|should|"
        r"potentially|presumably|hypothesis|assumption|assuming|our bet|hopefully|"
        r"we hope|in theory|plausibly)\b",
    ),
]

STANCE_RULES: list[Rule] = [r for r in CLAIM_RULES if r.id == "stance"]
OPINION_RULES: list[Rule] = [r for r in CLAIM_RULES if r.id == "evaluative"]

PREDICTION_RULE = Rule.make(
    "unsourced-prediction",
    "Causal prediction about the future",
    r"\bwill\s+(?:\w+\s+){0,3}?(?:increase|reduce|decrease|cause|drive|boost|improve|lift|"
    r"grow|cut|lower|raise|lead to|result in|unlock|eliminate|double|triple|prevent|"
    r"accelerate|save|generate|retain|convert|win|halve|pay for itself)\b"
    r"|\b(?:is|are) (?:going|expected|projected|forecast) to\b",
)

# Sentences matching any of these are never treated as claims.
NON_CLAIM_RULES: list[Rule] = [
    Rule.make("requirement-ears", "EARS requirement",
              r"^\s*(?:when|while|if|where)\b.*\bshall\b"),
    Rule.make("requirement-shall", "System requirement",
              r"\bthe (?:system|app|service) (?:shall|must)\b"),
    Rule.make("user-story", "User story", r"^\s*as an?\s+.+?,?\s+i want\b"),
    Rule.make("requirement-label", "Labelled requirement",
              r"^\s*(?:r\d+|req-?\d+|must|should|could|won't)\s*[:.)-]"),
    Rule.make("acceptance", "Given/When/Then", r"^\s*(?:given|then|and then)\b"),
    # Imperative targets ("Increase conversion to 3% by Q2") are commitments, not claims.
    Rule.make("target", "Imperative goal / target statement",
              r"^\s*(?:increase|reduce|decrease|grow|improve|cut|lift|raise|lower|achieve|hit|"
              r"reach|double|halve|keep|maintain|ship|launch|deliver)\b",
              FLAGS),
]

# --- Section weights (claim importance) --------------------------------------------------
@dataclass
class SectionWeight:
    keywords: tuple[str, ...]
    weight: float
    importance: str


SECTION_WEIGHTS: list[SectionWeight] = [
    # Order matters: the first matching entry wins, so "Non-goals" must precede "goal".
    SectionWeight(("non-goal", "non goal", "nongoal", "out of scope", "risk", "open question",
                   "future", "alternatives"), 0.5, "low"),
    SectionWeight(("problem", "background", "context", "why now", "why", "opportunity",
                   "pain", "insight"), 2.0, "high"),
    SectionWeight(("goal", "success", "metric", "objective", "kpi", "impact", "outcome",
                   "business case"), 2.0, "high"),
    SectionWeight(("tl;dr", "tldr", "summary", "overview", "executive"), 1.5, "high"),
]
DEFAULT_WEIGHT = SectionWeight((), 1.0, "medium")

# Claims under these headings are treated as declared assumptions.
ASSUMPTION_SECTIONS = ("assumption", "hypothes", "bets", "open question")
# These headings hold scope decisions, not claims: skip extraction there.
DECISION_SECTIONS = ("non-goal", "non goal", "nongoal", "out of scope", "requirement",
                     "acceptance criteria", "user stor", "functional spec")
# These headings hold sources, not claims: skip extraction there.
SOURCE_SECTIONS = ("appendix", "references", "sources", "evidence", "footnotes", "citations",
                   "bibliography", "changelog", "revision history")


@dataclass
class RuleSet:
    claim: list[Rule] = field(default_factory=lambda: list(CLAIM_RULES))
    hedge: list[Rule] = field(default_factory=lambda: list(HEDGE_RULES))
    stance: list[Rule] = field(default_factory=lambda: list(STANCE_RULES))
    opinion: list[Rule] = field(default_factory=lambda: list(OPINION_RULES))
    non_claim: list[Rule] = field(default_factory=lambda: list(NON_CLAIM_RULES))
    sections: list[SectionWeight] = field(default_factory=lambda: list(SECTION_WEIGHTS))


MAX_RULES_FILE = 256 * 1024


def load_ruleset(path: str | None = None) -> RuleSet:
    """Return the default rules, extended with a user JSON rules file if given.

    JSON shape::

        {"claim": [{"id": "x", "description": "...", "regex": "..."}],
         "hedge": [...], "opinion": [...], "non_claim": [...],
         "sections": [{"keywords": ["discovery"], "weight": 2.0, "importance": "high"}]}
    """
    rules = RuleSet()
    if not path:
        return rules
    p = Path(path)
    if p.stat().st_size > MAX_RULES_FILE:
        raise ValueError(f"rules file too large: {path}")
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("rules file must contain a JSON object")
    for key in ("claim", "hedge", "opinion", "non_claim"):
        for item in data.get(key, []) or []:
            if not isinstance(item, dict) or "regex" not in item:
                raise ValueError(f"invalid {key} rule: {item!r}")
            rule = Rule.make(str(item.get("id", f"custom-{key}")),
                             str(item.get("description", "custom rule")), str(item["regex"]))
            getattr(rules, key).append(rule)
    for item in data.get("sections", []) or []:
        rules.sections.insert(0, SectionWeight(tuple(str(k).lower() for k in item["keywords"]),
                                               float(item.get("weight", 1.0)),
                                               str(item.get("importance", "medium"))))
    return rules


def first_match(rules: list[Rule], text: str) -> Rule | None:
    for rule in rules:
        if rule.pattern.search(text):
            return rule
    return None


def all_matches(rules: list[Rule], text: str) -> list[str]:
    return [rule.id for rule in rules if rule.pattern.search(text)]
