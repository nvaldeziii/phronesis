"""Shared test setup: every harness reads a temp home, never the real one."""
import pytest

from phronesis import harnesses


@pytest.fixture(autouse=True)
def isolated_extra_homes(tmp_path, monkeypatch):
    """Point the newer harnesses at empty temp homes for each test."""
    monkeypatch.setattr(harnesses.HARNESS_REGISTRY["copilot"], "home",
                        tmp_path / "copilot-home")
    monkeypatch.setattr(harnesses.HARNESS_REGISTRY["gemini"], "home",
                        tmp_path / "gemini-home")
    monkeypatch.setattr(harnesses.HARNESS_REGISTRY["antigravity"], "home",
                        tmp_path / "antigravity-home")
    monkeypatch.setattr(harnesses.HARNESS_REGISTRY["chatgpt"], "home",
                        tmp_path / "chatgpt-home")
    monkeypatch.setattr(harnesses.HARNESS_REGISTRY["hermes"], "home",
                        tmp_path / "hermes-home")
