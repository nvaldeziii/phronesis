"""Harness tests: lookup and the vibe locations (SPEC section 5)."""
import pathlib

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
