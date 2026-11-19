"""Harness interface and the registry of harnesses (SPEC section 5).

A harness only knows where its agent keeps skills; the CLI does the
install (SPEC item 1.4).
"""
from __future__ import annotations

import abc
import pathlib


class HarnessError(Exception):
    """Unknown or broken harness (SPEC item 5.2)."""


class Harness(abc.ABC):
    """Where one agent keeps skills, machine-wide and per project (SPEC item 5.1)."""

    name: str

    @abc.abstractmethod
    def global_dir(self) -> pathlib.Path:
        """The machine-level skill directory."""

    @abc.abstractmethod
    def project_dir(self, cwd: pathlib.Path) -> pathlib.Path:
        """The project-level skill directory for the project at cwd."""


class VibeHarness(Harness):
    """Mistral Vibe: ~/.vibe/skills and <project>/.vibe/skills (SPEC item 5.4)."""

    name = "vibe"
    home: pathlib.Path | None = None  # tests override instead of the real home

    def global_dir(self) -> pathlib.Path:
        """~/.vibe/skills (SPEC item 5.4.1); tests may redirect home."""
        home = self.home if self.home is not None else pathlib.Path.home()
        return home / ".vibe" / "skills"

    def project_dir(self, cwd: pathlib.Path) -> pathlib.Path:
        """<cwd>/.vibe/skills (SPEC item 5.4.2)."""
        return cwd / ".vibe" / "skills"


HARNESS_REGISTRY: dict[str, Harness] = {VibeHarness.name: VibeHarness()}


def lookup(name: str) -> Harness:
    """The harness by name; HarnessError with known names otherwise (SPEC item 5.2)."""
    harness = HARNESS_REGISTRY.get(name)
    if harness is not None:
        return harness
    raise HarnessError(f"unknown harness {name!r}; available: {', '.join(sorted(HARNESS_REGISTRY))}")
