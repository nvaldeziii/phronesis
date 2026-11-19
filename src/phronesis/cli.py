"""phronesis command line: list, install, and update skills (SPEC section 3).

Parsed with argparse; completion via argcomplete; every observable
behavior is stated in SPEC.md sections 3 to 7.
"""
from __future__ import annotations

import argparse
import difflib
import pathlib
import shutil
import sys

try:  # SPEC item 1.5: completion is optional and never breaks the CLI
    from argcomplete import autocomplete as _autocomplete
except ImportError:  # pragma: no cover - only hit without argcomplete
    _autocomplete = None

from phronesis import completions
from phronesis import harnesses
from phronesis import registry
from phronesis import state
from phronesis import version
from phronesis.formatting import format_list

USAGE = ("phronesis [-h] [-l | --list] [--version] [--update] "
         "[--harness <name>] [<category|skill>] [--install | --uninstall] "
         "[--project] [-f]")

PARSER_DESCRIPTION = "One CLI, a chest of skills (SPEC.md)."

PARSER_EPILOG = ("Forms: phronesis lists every skill; phronesis <category> filters "
                 "the list; phronesis <skill> shows one skill; phronesis <skill> "
                 "--install installs it and --uninstall removes it, --project "
                 "scopes either to the project; phronesis --update refreshes "
                 "every installed skill.")


class UsageError(Exception):
    """Bad phronesis arguments or an unknown skill (SPEC items 3.2, 3.5)."""


class PhronesisParser(argparse.ArgumentParser):
    """Parser that raises UsageError instead of exiting (SPEC item 3.6)."""

    def error(self, message: str) -> None:
        """argparse would exit(2); return the message through main instead."""
        raise UsageError(message)


def build_parser() -> PhronesisParser:
    """The phronesis parser (SPEC item 3.6)."""
    parser = PhronesisParser(prog="phronesis", usage=USAGE, allow_abbrev=False,
                             description=PARSER_DESCRIPTION, epilog=PARSER_EPILOG)
    parser.add_argument("-l", "--list", action="store_true",
                        help="list every bundled skill")
    parser.add_argument("--version", action="store_true", help="print the installed version")
    parser.add_argument("--update", action="store_true",
                        help="update every skill recorded in the state file")
    parser.add_argument("--install", action="store_true",
                        help="install <skill> globally for the harness")
    parser.add_argument("--uninstall", action="store_true",
                        help="remove <skill> from the harness (global, or the project with --project)")
    parser.add_argument("--project", action="store_true",
                        help="scope --install or --uninstall to the project only")
    parser.add_argument("-f", "--force", action="store_true",
                        help="install or update without the confirmation prompt")
    harness_action = parser.add_argument("--harness", metavar="<name>",
                                         default="vibe",
                                         choices=sorted(harnesses.HARNESS_REGISTRY),
                                         help="target harness (default: vibe)")
    words_action = parser.add_argument("words", nargs="*", metavar="<category|skill>",
                                       help="a category label to filter, or a skill name")
    harness_action.completer = completions.harness_completer
    words_action.completer = completions.word_completer
    return parser


def _close_matches(name: str, candidates: list[str]) -> list[str]:
    """Up to 3 names with similarity at least 0.6 (SPEC item 3.5)."""
    return difflib.get_close_matches(name, candidates, n=3)


def lookup_skill(name: str) -> registry.Skill:
    """Bundled skill by name; UsageError with close matches otherwise (SPEC item 3.5)."""
    skill = registry.SKILLS.get(name)
    if skill is not None:
        return skill
    matches = _close_matches(name, [*registry.SKILLS, *registry.CATEGORIES])
    hint = f"did you mean: {', '.join(matches)}" if matches else "run 'phronesis'"
    raise UsageError(f"unknown skill {name!r}; {hint}")


MEMORY_FILE = "MEMORIES.md"


def copy_skill(skill: registry.Skill, target_dir: pathlib.Path) -> pathlib.Path:
    """Copy the bundled skill directory; the memory file is add-only (SPEC item 6.8)."""
    destination = target_dir / skill.name
    target_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(skill.source_dir, destination, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns(MEMORY_FILE))
    memories = destination / MEMORY_FILE
    bundled_memories = skill.source_dir / MEMORY_FILE
    if not memories.is_file() and bundled_memories.is_file():
        shutil.copy2(bundled_memories, memories)
    legacy = destination / skill.name  # nested copy from a pre-0.3.0 --update
    if legacy.is_dir():
        shutil.rmtree(legacy)
    return destination / "SKILL.md"


def installed_version(skill_md: pathlib.Path) -> str:
    """The version recorded in an already installed SKILL.md (SPEC item 6.2)."""
    try:
        data = registry.parse_frontmatter(skill_md.read_text(encoding="utf-8"),
                                          origin=str(skill_md))
    except registry.RegistryError:
        return "unknown"
    return str(data["version"])


def install_skill(skill: registry.Skill, harness: harnesses.Harness, scope: str,
                  force: bool, ask=None) -> int:
    """Install one skill, prompting when the target exists (SPEC section 6)."""
    if ask is None:
        ask = input
    if scope == "global":
        target_dir = harness.global_dir()
    else:
        target_dir = harness.project_dir(pathlib.Path.cwd())
    skill_md = target_dir / skill.name / "SKILL.md"
    if skill_md.is_file() and not force:
        try:
            answer = ask(f"skill installed as {installed_version(skill_md)}, "
                         f"bundle has {skill.version}. update? [y/N] ")
        except EOFError:  # SPEC item 6.2.2: end of stdin leaves the target untouched
            answer = ""
        if answer.strip().lower() != "y":
            print("skipped")
            return 0
    skill_md = copy_skill(skill, target_dir)
    path = state.state_path()
    entries = state.record(state.load(path), skill, harness.name, scope, skill_md)
    state.save(entries, path)
    print(f"installed {skill.name} {skill.version} ({harness.name}, {scope}) -> {skill_md}")
    return 0


def uninstall_skill(name: str, harness: harnesses.Harness, scope: str) -> int:
    """Remove one installed skill, with a skill-directory safety guard (SPEC item 6.6)."""
    if scope == "global":
        target_dir = harness.global_dir()
    else:
        target_dir = harness.project_dir(pathlib.Path.cwd())
    target = target_dir / name
    skill_md = target / "SKILL.md"
    if not skill_md.is_file():
        raise UsageError(f"{name!r} is not installed for {harness.name} "
                         f"in {scope} scope; nothing to remove")
    try:
        data = registry.parse_frontmatter(skill_md.read_text(encoding="utf-8"),
                                          origin=str(skill_md))
    except registry.RegistryError as error:
        raise UsageError(f"refusing to remove {target}: {error}") from error
    if str(data["name"]) != name:
        raise UsageError(f"refusing to remove {target}: its SKILL.md name "
                         f"{data['name']!r} does not match the directory")
    shutil.rmtree(target)
    path = state.state_path()
    entries = state.load(path)
    kept = [entry for entry in entries
            if (entry.get("name"), entry.get("harness"), entry.get("scope"))
            != (name, harness.name, scope)]
    if len(kept) != len(entries):
        state.save(kept, path)
    print(f"removed {name} {data['version']} ({harness.name}, {scope}) "
          f"-> {skill_md}")
    return 0


def update_all() -> int:
    """Update every installed skill from the state file (SPEC section 7)."""
    path = state.state_path()
    entries = state.load(path)
    if not entries:
        print("nothing installed")
        return 0
    for entry in entries:
        skill = registry.SKILLS.get(entry["name"])
        if skill is None:
            print(f"phronesis: skill {entry['name']!r} is no longer bundled; kept as is",
                  file=sys.stderr)
            continue
        # path is <skills root>/<name>/SKILL.md: the root is two levels up
        copy_skill(skill, pathlib.Path(entry["path"]).parent.parent)
        print(f"updated {skill.name} {entry['version']} -> {skill.version} "
              f"({entry['harness']}, {entry['scope']})")
        state.refresh_version(entries, entry, skill.version)
    state.save(entries, path)
    return 0


def show_skills(skills) -> None:
    """The version line and table for skills (SPEC items 3.3.1 to 3.3.5)."""
    print(format_list(f"Phronesis Version: {version()}", list(skills)))


def dispatch(parsed: argparse.Namespace) -> int:
    """Handle the parsed arguments (SPEC items 3.1 to 3.5, sections 6 and 7)."""
    if parsed.version:
        print(f"phronesis {version()}")
        return 0
    if parsed.update:
        return update_all()
    if parsed.install and parsed.project:
        raise UsageError("pick one of --install or --project, not both")
    if parsed.install and parsed.uninstall:
        raise UsageError("pick one of --install or --uninstall, not both")
    if parsed.uninstall:
        if len(parsed.words) != 1:
            raise UsageError("usage: phronesis <skill> --uninstall [--project] "
                             "[--harness <name>]")
        scope = "project" if parsed.project else "global"
        harness = harnesses.lookup(parsed.harness)
        return uninstall_skill(parsed.words[0], harness, scope)
    if parsed.install or parsed.project:
        if len(parsed.words) != 1:
            raise UsageError("usage: phronesis <skill> --install | --project [-f] "
                             "[--harness <name>]")
        scope = "global" if parsed.install else "project"
        skill = lookup_skill(parsed.words[0])
        harness = harnesses.lookup(parsed.harness)
        return install_skill(skill, harness, scope, parsed.force)
    if parsed.list or not parsed.words:
        show_skills(registry.SKILLS.values())
        return 0
    word = parsed.words[0]
    if word in registry.CATEGORIES and len(parsed.words) == 1:
        show_skills(registry.skills_in_category(word).values())
        return 0
    skill = lookup_skill(word)
    show_skills([skill])
    print()
    print(f"install: phronesis {skill.name} --install --harness {parsed.harness}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point; phronesis errors exit with 2 (SPEC items 3.1, 3.5)."""
    parser = build_parser()
    if _autocomplete is not None:  # SPEC item 3.8
        _autocomplete(parser)
    try:
        parsed = parser.parse_args(sys.argv[1:] if argv is None else argv)
        return dispatch(parsed)
    except (UsageError, state.StateError, harnesses.HarnessError) as error:
        print(f"phronesis: {error}", file=sys.stderr)
        return 2
