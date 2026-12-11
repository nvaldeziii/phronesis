"""State tests: config path, roundtrip, record, and refresh (SPEC section 8)."""
import json
import pathlib

import pytest

from phronesis import registry, state


def test_config_home_honors_override():
    env = {"PHRONESIS_CONFIG": "/tmp/cfg"}
    assert state.config_home(env) == pathlib.Path("/tmp/cfg")


def test_config_home_uses_xdg_when_set(monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", "/home/me/.xdg")
    assert state.config_home() == pathlib.Path("/home/me/.xdg")


def test_state_path_lands_in_phronesis_dir(tmp_path):
    env = {"PHRONESIS_CONFIG": str(tmp_path)}
    assert state.state_path(env) == tmp_path / "phronesis" / "installed.json"


def test_load_missing_file_is_empty(tmp_path):
    assert state.load(tmp_path / "none.json") == []


def test_save_then_load_roundtrip(tmp_path):
    path = tmp_path / "installed.json"
    entries = [{"name": "specification-writer", "version": "1.2.0", "harness": "vibe",
                "scope": "global", "path": "/x/SKILL.md", "installed": "2026-11-19"}]
    state.save(entries, path)
    assert state.load(path) == entries
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["skills"] == entries


def test_load_rejects_garbage(tmp_path):
    path = tmp_path / "installed.json"
    path.write_text("{oops", encoding="utf-8")
    with pytest.raises(state.StateError):
        state.load(path)


def test_record_replaces_same_entry_keeps_others():
    skill = registry.load_skills()["specification-writer"]
    old = {"name": "specification-writer", "version": "1.0.0", "harness": "vibe",
           "scope": "project", "path": "/p/SKILL.md", "installed": "2026-01-01"}
    other = {"name": "other", "version": "9.9.9", "harness": "vibe",
             "scope": "global", "path": "/o/SKILL.md", "installed": "2026-01-02"}
    entries = state.record([old, other], skill, "vibe", "project",
                           pathlib.Path("/p/SKILL.md"))
    assert len(entries) == 2
    entry = next(e for e in entries if e["name"] == "specification-writer")
    assert entry["version"] == skill.version
    assert entry["harness"] == "vibe"
    assert entry["scope"] == "project"


def test_refresh_version_updates_in_place():
    entry = {"name": "specification-writer", "version": "1.0.0"}
    entries = [entry]
    state.refresh_version(entries, entry, "1.2.0")
    assert entry["version"] == "1.2.0"
