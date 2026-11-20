"""Completion candidate tests (SPEC items 3.8, 3.8.1).

Only verbs and arguments complete; skill names never do - search is
the discovery path.
"""
from phronesis import cli
from phronesis import completions
from phronesis import registry


def test_harness_completer_lists_registered():
    assert completions.harness_completer("") == ["vibe"]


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
    assert hasattr(registry, "SKILLS")
