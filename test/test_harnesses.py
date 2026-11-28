"""Harness tests: lookup and the vibe locations (SPEC section 5)."""

import pytest

from phronesis import harnesses


def test_lookup_returns_the_vibe_harness():
    assert harnesses.lookup("vibe").name == "vibe"


def test_lookup_unknown_names_the_available():
    with pytest.raises(harnesses.HarnessError, match="vibe"):
        harnesses.lookup("colossus")


def test_vibe_global_dir(tmp_path):
    harness = harnesses.VibeHarness()
    harness.home = tmp_path
    assert harness.global_dir() == tmp_path / ".vibe" / "skills"


def test_vibe_project_dir(tmp_path):
    harness = harnesses.VibeHarness()
    assert harness.project_dir(tmp_path) == tmp_path / ".vibe" / "skills"


def test_chatgpt_global_and_project_dirs(tmp_path):
    harness = harnesses.ChatGPTHarness()
    harness.home = tmp_path
    assert harness.global_dir() == tmp_path / ".codex" / "skills"
    assert harness.project_dir(tmp_path) == tmp_path / ".codex" / "skills"


def test_chatgpt_is_detected_from_its_codex_dir(tmp_path):
    harness = harnesses.ChatGPTHarness()
    harness.home = tmp_path
    assert not harness.detect()
    (tmp_path / ".codex").mkdir()
    assert harness.detect()


def test_chatgpt_is_registered_under_its_name():
    assert harnesses.lookup("chatgpt").name == "chatgpt"


def test_hermes_global_and_project_dirs(tmp_path):
    harness = harnesses.HermesHarness()
    harness.home = tmp_path
    assert harness.global_dir() == tmp_path / ".hermes" / "skills"
    assert harness.project_dir(tmp_path) == tmp_path / ".hermes" / "skills"


def test_hermes_is_detected_from_its_config_dir(tmp_path):
    harness = harnesses.HermesHarness()
    harness.home = tmp_path
    assert not harness.detect()
    (tmp_path / ".hermes").mkdir()
    assert harness.detect()


def test_gemini_global_and_project_dirs(tmp_path):
    harness = harnesses.GeminiHarness()
    harness.home = tmp_path
    assert harness.global_dir() == tmp_path / ".gemini" / "skills"
    assert harness.project_dir(tmp_path) == tmp_path / ".gemini" / "skills"
    (tmp_path / ".gemini").mkdir()
    assert harness.detect()


def test_antigravity_global_and_project_dirs(tmp_path):
    harness = harnesses.AntigravityHarness()
    harness.home = tmp_path
    assert harness.global_dir() == tmp_path / ".gemini" / "config" / "skills"
    assert harness.project_dir(tmp_path) == tmp_path / ".agents" / "skills"
    assert not harness.detect()
    (tmp_path / ".gemini" / "config").mkdir(parents=True)
    assert harness.detect()


def test_copilot_global_and_project_dirs(tmp_path):
    harness = harnesses.CopilotHarness()
    harness.home = tmp_path
    assert harness.global_dir() == tmp_path / ".copilot" / "skills"
    assert harness.project_dir(tmp_path) == tmp_path / ".github" / "skills"
    assert not harness.detect()
    (tmp_path / ".copilot").mkdir()
    assert harness.detect()
