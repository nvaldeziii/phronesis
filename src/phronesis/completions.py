"""Completion candidates for argcomplete (SPEC item 3.8).

Plain functions on the registry, so the CLI also runs where
argcomplete is not installed; completion is then off (SPEC item 1.5).
Skill names are deliberately not completed: the catalog can grow
large, and search is the discovery path (SPEC item 3.8.1).
"""
from __future__ import annotations

from phronesis import harnesses
from phronesis import sources


def harness_completer(prefix: str, **_kwargs) -> list[str]:
    """Harness names for --harness (SPEC item 3.8)."""
    return sorted(name for name in harnesses.HARNESS_REGISTRY if name.startswith(prefix))


def source_completer(prefix: str, **_kwargs) -> list[str]:
    """Registered source names for install --source (SPEC items 3.8, 3.8.2)."""
    try:
        names = [row["name"] for row in sources.registered()]
    except sources.SourcesError:
        names = [sources.DEFAULT_SOURCES[0]["name"]]
    return [name for name in names if name.startswith(prefix)]
