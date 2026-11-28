"""Tests for the linter gate of autotest.py: daedalus linter all over the repo (SPEC 9.7).

The gate calls ``daedalus.linter.api.run`` in process; these tests stub it,
so they need no network and lint nothing.
"""
import importlib.util
import logging
import pathlib

from daedalus.linter.base import LinterError

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_autotest():
    """Import autotest.py from the repository root as a module."""
    spec = importlib.util.spec_from_file_location("autotest", ROOT / "autotest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeResult:
    """Stand-in for a daedalus LintResult with a failing-check list."""

    def __init__(self, failing):
        self.failing = failing


def test_linter_gate_counts_failing_checks(monkeypatch, tmp_path, capsys):
    """Every failing check is one error and the report is printed."""
    autotest = load_autotest()
    seen = {}

    def fake_run(check, paths, **kwargs):
        seen.update(check=check, paths=list(paths))
        return FakeResult(["markdown", "ruff"])

    monkeypatch.setattr(autotest.linter_api, "run", fake_run)
    monkeypatch.setattr(autotest, "format_all", lambda result, color=False: "REPORT")
    assert autotest.run_linter(tmp_path) == 2
    assert seen == {"check": "all", "paths": [tmp_path]}
    assert "REPORT" in capsys.readouterr().out


def test_linter_gate_passes_with_no_failing_check(monkeypatch, tmp_path):
    """No failing check is no error."""
    autotest = load_autotest()
    monkeypatch.setattr(autotest.linter_api, "run", lambda check, paths, **kw: FakeResult([]))
    monkeypatch.setattr(autotest, "format_all", lambda result, color=False: "")
    assert autotest.run_linter(tmp_path) == 0


def test_linter_gate_reports_a_linter_error(monkeypatch, tmp_path, caplog):
    """A linter failure (say, a broken settings file) fails the gate with its message."""
    autotest = load_autotest()

    def broken(check, paths, **kwargs):
        raise LinterError("settings file is broken")

    monkeypatch.setattr(autotest.linter_api, "run", broken)
    with caplog.at_level(logging.ERROR):
        assert autotest.run_linter(tmp_path) == 1
    assert "settings file is broken" in caplog.text


def test_linter_is_a_registered_check():
    """The gate is part of the default run, next to sanity and pytest."""
    autotest = load_autotest()
    assert "linter" in autotest.all_checks()
    assert "markdown" not in autotest.all_checks()
