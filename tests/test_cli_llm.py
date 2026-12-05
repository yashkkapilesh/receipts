import json
from pathlib import Path

from prd_receipts import llm
from prd_receipts.cli import main
from prd_receipts.models import OPINION, UNSUPPORTED
from prd_receipts.redact import Redactor

from helpers import EXAMPLES, ROOT, grade


def test_demo_runs_and_reports_score(capsys):
    assert main(["--demo", "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "Evidence Score" in out and "of claims have receipts" in out
    assert "number not found in source" in out


def test_fail_under_gate(capsys):
    prd = str(EXAMPLES / "prd-smart-reminders.md")
    ev = str(EXAMPLES / "research")
    assert main([prd, "-e", ev, "-q", "--fail-under", "90"]) == 1
    assert main([prd, "-e", ev, "-q", "--fail-under", "10"]) == 0
    assert main([prd, "-e", ev, "-q", "--max-unsupported", "0"]) == 1


def test_out_dir_and_summary(tmp_path):
    prd = str(EXAMPLES / "prd-smart-reminders.md")
    summary = tmp_path / "summary.md"
    rc = main([prd, "-e", str(EXAMPLES / "research"), "-q", "--out-dir", str(tmp_path / "o"),
               "--summary", str(summary)])
    assert rc == 0
    names = {p.name for p in (tmp_path / "o").iterdir()}
    assert {"prd-smart-reminders.receipts.html", "prd-smart-reminders.receipts.svg",
            "receipts.sarif", "summary.json"} <= names
    assert "evidence gate" in summary.read_text()
    data = json.loads((tmp_path / "o" / "summary.json").read_text())
    assert data["documents"][0]["total"] > 0


def test_files_from_with_include(tmp_path, capsys):
    lst = tmp_path / "changed.txt"
    lst.write_text("src/app.py\nREADME.md\n" + str(EXAMPLES / "prd-smart-reminders.md") + "\n")
    assert main(["--files-from", str(lst), "--include", "*prd-*.md", "-f", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["document"].endswith("prd-smart-reminders.md")
    lst.write_text("src/app.py\n")
    assert main(["--files-from", str(lst), "--include", "*prd*.md"]) == 0


def test_missing_file_is_usage_error(capsys):
    assert main(["does-not-exist.md"]) == 2
    assert main([]) == 2


def test_demo_copy_matches_examples():
    demo = ROOT / "src" / "prd_receipts" / "demo"
    for p in [EXAMPLES / "prd-smart-reminders.md", *sorted((EXAMPLES / "research").rglob("*.*"))]:
        rel = p.relative_to(EXAMPLES)
        assert (demo / rel).read_text() == p.read_text(), rel


def _fake_transport(reply):
    sent = {}

    def transport(url, headers, body):
        sent.update(url=url, headers=headers, body=body)
        return {"content": [{"type": "text", "text": reply}]}

    return transport, sent


def test_llm_suggestions_do_not_override_by_default(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    r = grade("Competitors already ship this feature.\n\nThe settings page is clunky.\n")
    reply = json.dumps([{"id": "C1", "label": "Assumption", "reason": "market belief"},
                        {"id": "C2", "label": "Evidence", "reason": "x"}])
    transport, sent = _fake_transport(reply)
    llm.apply_llm(r, "anthropic", None, override=False, transport=transport, notify=lambda m: None)
    assert r.claims[0].label == UNSUPPORTED and r.claims[0].llm["label"] == "Assumption"
    assert r.claims[0].llm["applied"] is False
    prompt = sent["body"]["messages"][0]["content"]
    assert "Competitors already ship" in prompt
    assert sent["body"]["model"] == llm.DEFAULT_ANTHROPIC_MODEL


def test_llm_override_never_grants_evidence(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    r = grade("Competitors already ship this feature.\n\nThe settings page is clunky.\n")
    reply = json.dumps([{"id": "C1", "label": "Opinion", "reason": "subjective"},
                        {"id": "C2", "label": "Evidence", "reason": "x"}])
    transport, _ = _fake_transport(reply)
    llm.apply_llm(r, "anthropic", None, override=True, transport=transport, notify=lambda m: None)
    assert (r.claims[0].label, r.claims[0].rule) == (OPINION, "llm-override")
    assert r.claims[1].label == OPINION and r.claims[1].rule == "evaluative-language"
    assert r.score.counts[OPINION] == 2


def test_llm_refuses_plain_http_remote():
    try:
        llm._check_url("http://example.com/v1")
    except llm.LLMError:
        pass
    else:
        raise AssertionError("expected LLMError")
    llm._check_url("http://localhost:11434/api/chat")


def test_redaction():
    red = Redactor(True, ["Dana"])
    assert red("Dana (dana@example.com, +1 415 555 0100) said hi") == \
        "[name] ([email], [phone]) said hi"
    assert Redactor(False)("dana@example.com") == "dana@example.com"


def test_python_m_entrypoint():
    import subprocess
    import sys

    out = subprocess.run([sys.executable, "-m", "prd_receipts", "--version"], check=True,
                         capture_output=True, text=True,
                         env={"PYTHONPATH": str(ROOT / "src"), "PATH": ""})
    assert out.stdout.strip() == "receipts 0.1.0"
    assert Path(ROOT / "src" / "prd_receipts" / "__main__.py").exists()
