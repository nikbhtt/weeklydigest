import json

from weeklydigest.cli import main
from weeklydigest.digest import build_digest, week_window
from weeklydigest.parse import load_updates
from weeklydigest.render import to_html
from weeklydigest.summarize import StubClient, summarize, validate_summary
from tests.conftest import EXAMPLES


def digest():
    updates, warnings = load_updates(EXAMPLES)
    return build_digest(updates, *week_window("2026-W51"), warnings=warnings)


def test_validate_summary_requires_real_citations():
    assert validate_summary("Payments shipped [1]. Refunds blocked [3][5].", {1, 3, 5})[0]
    assert not validate_summary("Payments shipped [1]. Everything is great.", {1})[0]
    assert not validate_summary("Revenue doubled [99].", {1, 2})[0]
    assert not validate_summary("", {1})[0]


def test_llm_summary_used_only_when_grounded():
    d = summarize(digest(), StubClient())
    assert d.summary_source == "llm" and "[" in d.summary

    d = summarize(digest(), StubClient("Revenue doubled and the team is thrilled."))
    assert d.summary_source == "extractive"
    assert any("rejected" in w for w in d.warnings)


def test_llm_prompt_contains_numbered_items_and_blocker_age():
    client = StubClient()
    summarize(digest(), client)
    prompt = client.prompts[0]
    assert "[3] BLOCKER | checkout-api" in prompt and "(open 11 days)" in prompt
    assert "Use ONLY the numbered items" in prompt


def test_failing_llm_falls_back_without_crashing():
    class Boom:
        def complete(self, prompt):
            raise TimeoutError("gateway timeout")
    d = summarize(digest(), Boom())
    assert d.summary_source == "extractive" and "Top item" in d.summary
    assert any("gateway timeout" in w for w in d.warnings)


def test_html_escapes_update_text(write, tmp_path):
    write("2026-12-15-x.md", "## Done\n- Fixed <script>alert(1)</script> in comments\n")
    d = build_digest(load_updates(tmp_path)[0], *week_window("2026-W51"))
    out = to_html(summarize(d))
    assert "<script>" not in out and "&lt;script&gt;" in out


def test_cli_json_output_and_stale_gate(tmp_path, capsys):
    out = tmp_path / "digest.json"
    assert main([str(EXAMPLES), "--week", "2026-W51", "--format", "json", "--out", str(out)]) == 0
    data = json.loads(out.read_text())
    assert data["stats"]["entries"] == 18 and len(data["blockers"]) == 3
    assert main([str(EXAMPLES), "--week", "2026-W51", "--fail-on-stale", "7"]) == 1
    assert main([str(EXAMPLES), "--week", "2026-W51", "--fail-on-stale", "30"]) == 0
    assert main([str(tmp_path / "missing")]) == 2
    assert main([str(EXAMPLES), "--week", "last week"]) == 2
