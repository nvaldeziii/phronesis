"""Shared test setup: every harness reads a temp home, never the real one."""
import pytest

from phronesis import harnesses, sources


@pytest.fixture(autouse=True)
def isolated_extra_homes(tmp_path, monkeypatch):
    """Point every harness that is not set per test at an empty temp home."""
    monkeypatch.setattr(harnesses.HARNESS_REGISTRY["claude-code"], "home",
                        tmp_path / "claude-home")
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


@pytest.fixture(autouse=True)
def builtin_only_default(monkeypatch):
    """No test reaches the phronesis-skills default source (skills plan 6.3.1).

    The default is builtin only here. Tests that want the real default
    restore it from test_default_source.py.
    """
    monkeypatch.setattr(sources, "DEFAULT_SOURCES",
                        [{"name": "builtin", "ref": sources.BUILTIN_REF}])


@pytest.fixture(autouse=True)
def no_default_git(monkeypatch):
    """Fail loudly if anything clones the phronesis-skills default (skills plan 6.3.2)."""
    real_git = sources._git

    def guarded(arguments, what, cwd=None, url=None):
        text = " ".join(map(str, [*arguments, what, url or ""]))
        if sources.PHRONESIS_SKILLS_REF in text:
            raise AssertionError("a test tried to reach the phronesis-skills default: "
                                 + text)
        return real_git(arguments, what, cwd=cwd, url=url)

    monkeypatch.setattr(sources, "_git", guarded)


@pytest.fixture(autouse=True)
def clear_run_checkouts():
    """Each test is its own run: no checkout carries over (SPEC item 15.16)."""
    sources.RUN_CHECKOUTS.clear()
