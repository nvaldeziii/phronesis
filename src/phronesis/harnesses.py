"""Harness interface and the registry of harnesses (SPEC section 5).

A harness only knows where its agent keeps skills; the CLI does the
install (SPEC item 1.4). A harness can also detect that its agent is
installed, so the default target follows the machine (audit item 4.1.5).
"""
from __future__ import annotations

import abc
import pathlib

HARNESS_REGISTRY: dict[str, Harness] = {}  # filled after the classes below
FALLBACK_HARNESS = "vibe"  # the default when nothing is detected; VibeHarness.name


class HarnessError(Exception):
    """Unknown or broken harness (SPEC item 5.2)."""


class Harness(abc.ABC):
    """Where one agent keeps skills, machine-wide and per project (SPEC item 5.1)."""

    name: str
    home: pathlib.Path | None = None  # tests override instead of the real home

    @abc.abstractmethod
    def global_dir(self) -> pathlib.Path:
        """The machine-level skill directory."""

    @abc.abstractmethod
    def project_dir(self, cwd: pathlib.Path) -> pathlib.Path:
        """The project-level skill directory for the project at cwd."""

    @abc.abstractmethod
    def agent_dir(self) -> pathlib.Path:
        """The agent's own config directory; its presence means the agent is installed."""

    def detect(self) -> bool:
        """True when the agent looks installed on this machine (audit 4.1.4)."""
        return self.agent_dir().is_dir()

    def transform(self, skill_dir: pathlib.Path) -> None:
        """Adjust the staged copy for this agent before it is swapped in (audit 4.1.4).

        The default changes nothing; a harness whose agent reads a
        different front matter or file layout overrides it.
        """
        return

    def memory_file(self) -> str | None:
        """The memory file this agent reads beside a skill, or None (audit 4.1.4).

        None by default: no harness has a memory convention that phronesis
        writes to yet. A harness that does returns the file name.
        """
        return None

    def _home(self) -> pathlib.Path:
        return self.home if self.home is not None else pathlib.Path.home()


class VibeHarness(Harness):
    """Mistral Vibe: ~/.vibe/skills and <project>/.vibe/skills (SPEC item 5.4)."""

    name = "vibe"

    def global_dir(self) -> pathlib.Path:
        """~/.vibe/skills (SPEC item 5.4.1); tests may redirect home."""
        return self._home() / ".vibe" / "skills"

    def project_dir(self, cwd: pathlib.Path) -> pathlib.Path:
        """<cwd>/.vibe/skills (SPEC item 5.4.2)."""
        return cwd / ".vibe" / "skills"

    def agent_dir(self) -> pathlib.Path:
        """~/.vibe, the Vibe config directory."""
        return self._home() / ".vibe"


class ClaudeCodeHarness(Harness):
    """Claude Code: ~/.claude/skills and <project>/.claude/skills (audit 4.1.1)."""

    name = "claude-code"

    def global_dir(self) -> pathlib.Path:
        """~/.claude/skills; tests may redirect home."""
        return self._home() / ".claude" / "skills"

    def project_dir(self, cwd: pathlib.Path) -> pathlib.Path:
        """<cwd>/.claude/skills."""
        return cwd / ".claude" / "skills"

    def agent_dir(self) -> pathlib.Path:
        """~/.claude, the Claude Code config directory."""
        return self._home() / ".claude"


class ChatGPTHarness(Harness):
    """ChatGPT's Codex agent: ~/.codex/skills and <project>/.codex/skills."""

    name = "chatgpt"

    def global_dir(self) -> pathlib.Path:
        """~/.codex/skills, the user-scoped skill directory of Codex."""
        return self._home() / ".codex" / "skills"

    def project_dir(self, cwd: pathlib.Path) -> pathlib.Path:
        """<cwd>/.codex/skills, the repo-scoped skill directory of Codex."""
        return cwd / ".codex" / "skills"

    def agent_dir(self) -> pathlib.Path:
        """~/.codex, the Codex config directory; its presence means it is installed."""
        return self._home() / ".codex"


class HermesHarness(Harness):
    """Hermes Agent: ~/.hermes/skills and <project>/.hermes/skills (SPEC item 5.9)."""

    name = "hermes"

    def global_dir(self) -> pathlib.Path:
        """~/.hermes/skills, the primary, read-write skill directory of Hermes."""
        return self._home() / ".hermes" / "skills"

    def project_dir(self, cwd: pathlib.Path) -> pathlib.Path:
        """<cwd>/.hermes/skills; Hermes loads it only after `hermes skills trust`."""
        return cwd / ".hermes" / "skills"

    def agent_dir(self) -> pathlib.Path:
        """~/.hermes, the Hermes config directory; its presence means it is installed."""
        return self._home() / ".hermes"


class GeminiHarness(Harness):
    """Gemini CLI: ~/.gemini/skills and <project>/.gemini/skills (SPEC item 5.10)."""

    name = "gemini"

    def global_dir(self) -> pathlib.Path:
        """~/.gemini/skills, the user-level skill directory of Gemini CLI."""
        return self._home() / ".gemini" / "skills"

    def project_dir(self, cwd: pathlib.Path) -> pathlib.Path:
        """<cwd>/.gemini/skills, the workspace skill directory of Gemini CLI."""
        return cwd / ".gemini" / "skills"

    def agent_dir(self) -> pathlib.Path:
        """~/.gemini, the Gemini config directory; its presence means it is installed."""
        return self._home() / ".gemini"


class AntigravityHarness(Harness):
    """Google Antigravity: ~/.gemini/config/skills and <project>/.agents/skills (SPEC item 5.11)."""

    name = "antigravity"

    def global_dir(self) -> pathlib.Path:
        """~/.gemini/config/skills, shared by the Antigravity App and CLI."""
        return self._home() / ".gemini" / "config" / "skills"

    def project_dir(self, cwd: pathlib.Path) -> pathlib.Path:
        """<cwd>/.agents/skills, the workspace skill directory of Antigravity."""
        return cwd / ".agents" / "skills"

    def agent_dir(self) -> pathlib.Path:
        """~/.gemini/config, the Antigravity config directory; its presence means it is installed."""
        return self._home() / ".gemini" / "config"


class CopilotHarness(Harness):
    """GitHub Copilot: ~/.copilot/skills and <project>/.github/skills (SPEC item 5.12)."""

    name = "copilot"

    def global_dir(self) -> pathlib.Path:
        """~/.copilot/skills, the recommended personal skill directory."""
        return self._home() / ".copilot" / "skills"

    def project_dir(self, cwd: pathlib.Path) -> pathlib.Path:
        """<cwd>/.github/skills, the repository skill directory."""
        return cwd / ".github" / "skills"

    def agent_dir(self) -> pathlib.Path:
        """~/.copilot, the Copilot config directory; its presence means it is installed."""
        return self._home() / ".copilot"


HARNESS_REGISTRY.update({
    VibeHarness.name: VibeHarness(),
    ClaudeCodeHarness.name: ClaudeCodeHarness(),
    ChatGPTHarness.name: ChatGPTHarness(),
    HermesHarness.name: HermesHarness(),
    GeminiHarness.name: GeminiHarness(),
    AntigravityHarness.name: AntigravityHarness(),
    CopilotHarness.name: CopilotHarness(),
})


def lookup(name: str) -> Harness:
    """The harness by name; HarnessError with known names otherwise (SPEC item 5.2)."""
    harness = HARNESS_REGISTRY.get(name)
    if harness is not None:
        return harness
    raise HarnessError(f"unknown harness {name!r}; available: "
                       f"{', '.join(sorted(HARNESS_REGISTRY))} (or 'all')")


def detected() -> list[str]:
    """Names of the harnesses whose agent is installed here, registry order."""
    return [name for name, harness in HARNESS_REGISTRY.items() if harness.detect()]


def default_name() -> str:
    """The harness a bare --harness picks: the first detected, else vibe (audit 4.1.5)."""
    found = detected()
    return found[0] if found else FALLBACK_HARNESS


def default_targets() -> list[Harness]:
    """The harnesses a bare install targets: every detected one, else the fallback."""
    found = detected()
    return [HARNESS_REGISTRY[name] for name in found] if found \
        else [lookup(FALLBACK_HARNESS)]


def targets(name: str) -> list[Harness]:
    """The harnesses a --harness value names; 'all' means every registered one."""
    if name == "all":
        return list(HARNESS_REGISTRY.values())
    return [lookup(name)]
