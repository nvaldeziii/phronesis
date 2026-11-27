"""Completion candidate tests (SPEC items 3.8, 3.8.1).

Only verbs and arguments complete; skill names never do - search is
the discovery path.
"""
import json
import pathlib
import tempfile

from phronesis import cli
from phronesis import completions
from phronesis import registry


def test_harness_completer_lists_registered():
    assert completions.harness_completer("") == ["claude-code", "vibe"]


def test_source_completer_lists_registered(tmp_path, monkeypatch):
    # SPEC item 3.8.2: completion offers the registered source names
    with tempfile.TemporaryDirectory() as scratch:
        monkeypatch.setenv("PHRONESIS_CONFIG",
                           str(pathlib.Path(scratch) / "cfg"))
        assert completions.source_completer("") == ["builtin"]
        assert completions.source_completer("b") == ["builtin"]
        assert completions.source_completer("x") == []
        from phronesis import sources
        path = sources.sources_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"sources": [
            {"name": "acme", "ref": "https://example.org/acme.json"},
            {"name": "builtin", "ref": "builtin://"},
        ]}), encoding="utf-8")
        assert completions.source_completer("") == ["acme", "builtin"]
        assert completions.source_completer("a") == ["acme"]


def test_source_argument_keeps_its_completer():
    parser = cli.build_parser()
    install = parser._subparsers._group_actions[0].choices["install"]
    actions = [a for a in install._actions if a.dest == "source"]
    assert actions and actions[0].completer is completions.source_completer


def test_source_sub_verbs_are_choices():
    # SPEC items 3.1.2, 3.8: argcomplete offers add and edit for source
    parser = cli.build_parser()
    source = parser._subparsers._group_actions[0].choices["source"]
    subs = source._subparsers._group_actions[0].choices
    assert sorted(subs) == ["add", "edit", "list", "remove", "update"]


def test_no_skill_argument_carries_a_completer():
    parser = cli.build_parser()
    for verb, args in parser._subparsers._group_actions[0].choices.items():
        for action in args._actions:
            if action.dest == "skill":
                assert getattr(action, "completer", None) is None, verb


def test_harness_argument_keeps_its_completer():
    parser = cli.build_parser()
    choices = parser._subparsers._group_actions[0].choices
    for verb in ("install", "uninstall"):
        actions = [a for a in choices[verb]._actions if a.dest == "harness"]
        assert actions and actions[0].completer is completions.harness_completer


def test_skill_names_are_not_completion_candidates():
    assert not hasattr(completions, "skill_completer")
    assert not hasattr(registry, "SKILLS")  # no import-time scan (audit 2.5)
