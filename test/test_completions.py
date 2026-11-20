"""Completion candidate tests (SPEC item 3.8)."""
from phronesis import completions
from phronesis import registry


def test_word_completer_offers_categories_skills_and_all():
    candidates = completions.word_completer("")
    assert set(registry.CATEGORIES) <= set(candidates)
    assert "python-tdd" in candidates
    assert "all" in candidates


def test_word_completer_respects_the_prefix():
    assert completions.word_completer("python") == ["python-tdd"]
    assert completions.word_completer("dev") == ["development"]


def test_harness_completer_lists_registered():
    assert completions.harness_completer("") == ["vibe"]
