"""Completion candidates for argcomplete (SPEC item 3.8).

Plain functions on the registry, so the CLI also runs where
argcomplete is not installed; completion is then off (SPEC item 1.5).
Skill names are deliberately not completed: the catalog can grow
large, and search is the discovery path (SPEC item 3.8.1).
"""
from __future__ import annotations

from phronesis import harnesses


def harness_completer(prefix: str, **_kwargs) -> list[str]:
    """Harness names for --harness (SPEC item 3.8)."""
    return sorted(name for name in harnesses.HARNESS_REGISTRY if name.startswith(prefix))


def source_completer(prefix: str, **_kwargs) -> list[str]:
    """Source names for install --source (SPEC items 3.8, 3.8.2, 14.1)."""
    return [name for name in ("builtin",) if name.startswith(prefix)]
