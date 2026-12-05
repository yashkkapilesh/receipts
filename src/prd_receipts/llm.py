"""Optional bring-your-own-key LLM pass (``--llm``). Never runs by default.

What is sent: only the text of *borderline* claim sentences (deterministic rule
``no-source`` or ``evaluative-language``), their section heading, and the *file names*
in the evidence folder. Evidence file contents and the rest of the PRD are never sent.

Deterministic labels stay authoritative. LLM verdicts are stored as labelled
suggestions unless ``--llm-override`` is passed, and even then the LLM can never mark
a claim as Evidence (only a locatable source can do that).
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from .engine import compute_score
from .models import ASSUMPTION, OPINION, UNSUPPORTED, Claim, Report

DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"
BORDERLINE_RULES = {"no-source", "evaluative-language"}
MAX_CLAIMS = 25
TIMEOUT = 60
OVERRIDABLE = {ASSUMPTION, OPINION, UNSUPPORTED}

Transport = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]

SYSTEM = (
    "You review product requirement documents. For each claim, decide whether it is an "
    "Evidence-backed fact, an Assumption (belief or prediction), an Opinion (subjective), "
    "Unsupported (stated as fact with no source) or NotAClaim. Suggest which evidence file "
    "(from the given list) is most likely to back it up, or an empty string. Reply with ONLY "
    'a JSON array: [{"id": "C1", "label": "...", "reason": "<= 20 words", "look_in": "..."}]'
)


class LLMError(RuntimeError):
    pass


def detect_provider(explicit: str | None = None) -> str | None:
    if explicit and explicit != "auto":
        return explicit
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("OLLAMA_HOST"):
        return "ollama"
    return None


def borderline(report: Report) -> list[Claim]:
    return [c for c in report.claims if c.rule in BORDERLINE_RULES][:MAX_CLAIMS]


def build_prompt(claims: list[Claim], evidence_files: list[str]) -> str:
    items = [{"id": c.id, "section": c.section, "sentence": c.text} for c in claims]
    return (
        "Evidence files available (names only):\n"
        + json.dumps(evidence_files[:200], ensure_ascii=False)
        + "\n\nClaims:\n"
        + json.dumps(items, ensure_ascii=False, indent=1)
    )


def _check_url(url: str) -> None:
    u = urlparse(url)
    local = u.hostname in ("localhost", "127.0.0.1", "::1")
    if u.scheme != "https" and not (u.scheme == "http" and local):
        raise LLMError(f"refusing non-HTTPS endpoint: {url} (http is allowed for localhost only)")


def _http_post(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    _check_url(url)
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",  # noqa: S310 (scheme checked)
                                 headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310
            return json.loads(resp.read(5 * 1024 * 1024).decode("utf-8"))
    except Exception as exc:  # network, HTTP or JSON errors; never echo headers (keys)
        raise LLMError(f"LLM request failed: {type(exc).__name__}: {exc}") from None


def request(provider: str, model: str | None, prompt: str,
            transport: Transport | None = None) -> tuple[str, str]:
    """Send the prompt; return (reply text, model used)."""
    post = transport or _http_post
    if provider == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        model = model or os.environ.get("RECEIPTS_MODEL") or DEFAULT_ANTHROPIC_MODEL
        resp = post("https://api.anthropic.com/v1/messages",
                    {"x-api-key": key, "anthropic-version": "2023-06-01"},
                    {"model": model, "max_tokens": 2000, "system": SYSTEM,
                     "messages": [{"role": "user", "content": prompt}]})
        text = "".join(b.get("text", "") for b in resp.get("content", []) if isinstance(b, dict))
        return text, model
    if provider == "openai":
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise LLMError("OPENAI_API_KEY is not set")
        model = model or os.environ.get("RECEIPTS_MODEL") or os.environ.get("OPENAI_MODEL")
        if not model:
            raise LLMError("set --model, RECEIPTS_MODEL or OPENAI_MODEL for the openai provider")
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        resp = post(f"{base}/chat/completions", {"authorization": f"Bearer {key}"},
                    {"model": model, "temperature": 0,
                     "messages": [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": prompt}]})
        return resp["choices"][0]["message"]["content"], model
    if provider == "ollama":
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        if "://" not in host:
            host = "http://" + host
        model = model or os.environ.get("RECEIPTS_MODEL") or os.environ.get("OLLAMA_MODEL")
        if not model:
            raise LLMError("set --model, RECEIPTS_MODEL or OLLAMA_MODEL for the ollama provider")
        resp = post(f"{host}/api/chat", {},
                    {"model": model, "stream": False, "options": {"temperature": 0},
                     "messages": [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": prompt}]})
        return resp["message"]["content"], model
    raise LLMError(f"unknown provider: {provider}")


def parse_reply(text: str) -> list[dict[str, Any]]:
    m = re.search(r"\[.*\]", text, re.DOTALL)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return []
    return [d for d in data if isinstance(d, dict) and "id" in d] if isinstance(data, list) else []


def apply_llm(report: Report, provider: str | None, model: str | None = None,
              override: bool = False, transport: Transport | None = None,
              notify: Callable[[str], None] | None = None) -> None:
    """Run the optional LLM pass and attach labelled results to claims."""
    provider = detect_provider(provider)
    if not provider:
        raise LLMError("--llm needs ANTHROPIC_API_KEY, OPENAI_API_KEY or OLLAMA_HOST")
    claims = borderline(report)
    if not claims:
        report.llm_note = "LLM pass: no borderline claims, nothing sent."
        return
    files = sorted({link.file for c in report.claims for link in c.links} |
                   set(report.settings.get("evidence_file_names", [])))
    prompt = build_prompt(claims, files)
    say = notify or (lambda msg: print(msg, file=sys.stderr))
    say(f"receipts: sending {len(claims)} borderline sentences and {len(files)} evidence file "
        f"names to {provider} (no evidence contents, no other PRD text).")
    text, used = request(provider, model, prompt, transport)
    by_id = {c.id: c for c in claims}
    applied = 0
    for item in parse_reply(text):
        c = by_id.get(str(item.get("id")))
        if c is None:
            continue
        label = str(item.get("label", "")).strip().title().replace("Notaclaim", "NotAClaim")
        do_apply = override and label in OVERRIDABLE and label != c.label
        c.llm = {"provider": provider, "model": used, "label": label,
                 "reason": str(item.get("reason", ""))[:300],
                 "look_in": str(item.get("look_in", ""))[:200], "applied": do_apply}
        if do_apply:
            c.label = label
            c.rule = "llm-override"
            c.reason = f"LLM ({provider}) relabelled from deterministic '{c.reason}'"
            applied += 1
    report.score = compute_score(report.claims)
    mode = f"override applied to {applied}" if override else "suggestions only"
    report.llm_note = (f"LLM pass ({provider}, {used}): reviewed {len(claims)} borderline "
                       f"claims; {mode}. Deterministic labels are authoritative unless "
                       f"--llm-override.")
