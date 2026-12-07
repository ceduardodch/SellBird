"""Provider order and fallback. One provider keeps the old single-CLI path."""
import time
from textwrap import dedent

import pytest

from sellbird.brain import FALLBACK_KINDS, Brain, classify_failure, resolve_provider_order
from sellbird.config import BrainConfig, load_brain_config, load_config


def test_a_cli_failure_names_the_provider_and_both_streams():
    from sellbird.brain import format_process_failure

    line, kind = format_process_failure(
        "Codex", 1, b'{"error":"model_not_found"}', b"")
    assert line.startswith("Codex exited with code 1:")
    assert "stderr: (empty)" in line and "model_not_found" in line
    assert kind == ""
    line, kind = format_process_failure(
        "Claude", 1, b"Please run `claude login`", b"")
    assert kind == "auth" and "stdout: Please run `claude login`" in line
    line, kind = format_process_failure("Claude", 1, b"", b"")
    assert kind == "unavailable" and "(empty)" in line


def test_setup_tests_the_chosen_cli_not_the_env_list(monkeypatch):
    monkeypatch.setenv("SELLBIRD_LLM_PROVIDERS", "claude,codex")
    brain = Brain(None, BrainConfig(provider="codex"), provider_order=["codex"])
    assert brain.provider == "codex" and brain._children == []


def test_model_not_found_names_the_chatgpt_limit():
    from sellbird.codex import explain_model_error
    text = explain_model_error(
        "The 'gpt-5.5' model is not supported when using Codex with a ChatGPT account. model_not_found")
    assert "SELLBIRD_CODEX_MODEL" in text and "gpt-5.5" in text


def test_classify_failure_names_only_the_switchable_kinds():
    assert classify_failure("usage limit reached") == "usage_limit"
    assert classify_failure("429 too many requests") == "rate_limit"
    assert classify_failure("quota exceeded") == "quota"
    assert classify_failure("Please run `claude login`") == "auth"
    assert classify_failure("No Codex login found at /tmp/auth.json") == "auth"
    assert classify_failure("Claude CLI not found") == "unavailable"
    assert classify_failure("", "usage_limit") == "usage_limit"
    assert classify_failure("timed out after 300s") == ""
    assert classify_failure("isolation could not be verified") == ""
    assert "usage_limit" in FALLBACK_KINDS and "timeout" not in FALLBACK_KINDS


def test_one_provider_has_no_fallback_chain(monkeypatch):
    monkeypatch.delenv("SELLBIRD_LLM_PROVIDERS", raising=False)
    brain = Brain(None, BrainConfig(provider="claude", model="claude-sonnet"))
    assert brain._children == []
    assert brain.provider_order == ["claude"]
    assert resolve_provider_order(BrainConfig(providers=["codex"])) == ["codex"]


def test_env_order_overrides_the_yaml_list(monkeypatch):
    monkeypatch.setenv("SELLBIRD_LLM_PROVIDERS", "codex, claude, codex")
    brain = Brain(None, BrainConfig(provider="claude", model="claude-sonnet", providers=["claude"]))
    assert [child.provider for child in brain._children] == ["codex", "claude"]
    assert brain._children[0].model == ""
    assert brain._children[1].model == "claude-sonnet"
    assert brain.provider_label == "Codex, then Claude"


def test_unknown_provider_is_refused(monkeypatch):
    monkeypatch.setenv("SELLBIRD_LLM_PROVIDERS", "gpt")
    with pytest.raises(ValueError):
        Brain(None)


def test_yaml_llm_providers_reach_the_brain(tmp_path):
    path = tmp_path / "sellbird.yaml"
    path.write_text(dedent("""\
        persona: {name: A, company: Acme, role: R, email: a@example.com, linkedin: "", tone: t}
        product:
          name: P
          description: D
          pricing: $1
          key_benefits: ["b"]
          objection_responses: {}
        icp: {industries: ["x"], company_size: "1", titles: ["t"], geography: ["Quito"]}
        llm: {providers: [codex, claude]}
    """), encoding="utf-8")
    loaded = load_config(str(path))
    assert loaded.brain.providers == ["codex", "claude"]
    assert load_brain_config(str(path)).providers == ["codex", "claude"]


@pytest.mark.asyncio
async def test_usage_limit_retries_the_same_prompt_on_the_next_cli(monkeypatch, caplog):
    monkeypatch.delenv("SELLBIRD_LLM_PROVIDERS", raising=False)
    brain = Brain(None, BrainConfig(providers=["claude", "codex"]))
    seen = []

    async def claude(prompt, **kwargs):
        seen.append(("claude", prompt))
        brain._children[0].failure_kind = "usage_limit"
        return ""

    async def codex(prompt, **kwargs):
        seen.append(("codex", prompt))
        return "answered-by-codex"

    brain._children[0]._think_active = claude
    brain._children[1]._think_active = codex
    with caplog.at_level("INFO"):
        assert await brain.think("hello prospect") == "answered-by-codex"
    assert seen == [("claude", "hello prospect"), ("codex", "hello prospect")]
    assert "Brain used Codex" in caplog.text
    assert "usage_limit" in caplog.text


@pytest.mark.asyncio
async def test_a_timeout_does_not_switch_provider(monkeypatch):
    monkeypatch.delenv("SELLBIRD_LLM_PROVIDERS", raising=False)
    brain = Brain(None, BrainConfig(providers=["claude", "codex"]))
    called = []

    async def claude(prompt, **kwargs):
        called.append("claude")
        brain._children[0].failure_kind = ""
        return ""

    async def codex(prompt, **kwargs):
        called.append("codex")
        return "nope"

    brain._children[0]._think_active = claude
    brain._children[1]._think_active = codex
    assert await brain.think("hello") == ""
    assert called == ["claude"]


@pytest.mark.asyncio
async def test_auth_failure_switches(monkeypatch):
    monkeypatch.delenv("SELLBIRD_LLM_PROVIDERS", raising=False)
    brain = Brain(None, BrainConfig(providers=["codex", "claude"]))

    async def codex(prompt, **kwargs):
        brain._children[0].failure_kind = "auth"
        return ""

    async def claude(prompt, **kwargs):
        return "from-claude"

    brain._children[0]._think_active = codex
    brain._children[1]._think_active = claude
    assert await brain.think("hello") == "from-claude"


@pytest.mark.asyncio
async def test_a_paused_primary_is_skipped_when_the_pause_is_a_limit(monkeypatch):
    monkeypatch.delenv("SELLBIRD_LLM_PROVIDERS", raising=False)
    brain = Brain(None, BrainConfig(providers=["claude", "codex"]))
    brain._children[0]._usage_limited_until = time.monotonic() + 3600
    called = []

    async def claude(prompt, **kwargs):
        called.append("claude")
        return "should-not-run"

    async def codex(prompt, **kwargs):
        called.append("codex")
        return "from-codex"

    brain._children[0]._think_active = claude
    brain._children[1]._think_active = codex
    assert "usage limit" in brain._children[0].paused_reason
    assert brain.paused_reason == ""
    assert await brain.think("hello") == "from-codex"
    assert called == ["codex"]


@pytest.mark.asyncio
async def test_budget_allows_the_cycle_when_the_next_provider_has_room(monkeypatch):
    monkeypatch.delenv("SELLBIRD_LLM_PROVIDERS", raising=False)
    brain = Brain(None, BrainConfig(providers=["claude", "codex"]))

    async def blocked(*args, **kwargs):
        return False

    async def open_(*args, **kwargs):
        return True

    brain._children[0].is_within_budget = blocked
    brain._children[1].is_within_budget = open_
    assert await brain.is_within_budget(10, max_percent=80) is True

    brain._children[1].is_within_budget = blocked
    assert await brain.is_within_budget(10, max_percent=80) is False


@pytest.mark.asyncio
async def test_preflight_passes_if_any_provider_is_ready(monkeypatch):
    monkeypatch.delenv("SELLBIRD_LLM_PROVIDERS", raising=False)
    brain = Brain(None, BrainConfig(providers=["claude", "codex"]))

    async def down():
        return "not logged in"

    async def ready():
        return ""

    brain._children[0].preflight = down
    brain._children[1].preflight = ready
    assert await brain.preflight() == ""

    brain._children[1].preflight = down
    problem = await brain.preflight()
    assert "Claude" in problem and "Codex" in problem
