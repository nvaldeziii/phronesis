"""Completion candidates for argcomplete (SPEC item 3.8).

Plain functions on the registry, so the CLI also runs where
argcomplete is not installed; completion is then off (SPEC item 1.5).
"""
from __future__ import annotations

from phronesis import harnesses
from phronesis import registry


def word_completer(prefix: str, **_kwargs) -> list[str]:
    """Category labels and skill names for the <category|skill> word (SPEC item 3.8)."""
    candidates = set(registry.CATEGORIES) | set(registry.SKILLS)
    return sorted(name for name in candidates if name.startswith(prefix))


def harness_completer(prefix: str, **_kwargs) -> list[str]:
    """Harness names for --harness (SPEC item 3.8)."""
    return sorted(name for name in harnesses.HARNESS_REGISTRY if name.startswith(prefix))
