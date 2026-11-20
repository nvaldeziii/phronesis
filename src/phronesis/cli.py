"""phronesis command line: list, install, update, and shell init (SPEC section 3).

Parsed with argparse; completion via argcomplete; every observable
behavior is stated in SPEC.md sections 3 to 7 and 13.
"""
from __future__ import annotations

import argparse
import difflib
import os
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
from phronesis.formatting import (CATEGORY_COLOR, NAME_COLOR, VERSION_COLOR,
                                  colorize, format_list)

USAGE = ("phronesis [-h] [-l | --list] [--version] [--update] [--init] "
         "[--bashrc <path>] [--dry-run] [--harness <name>] "
         "[<category|all|skill>] [--install | --uninstall] [--project] [-f]")

PARSER_DESCRIPTION = "One CLI, a chest of skills (SPEC.md)."

PARSER_EPILOG = ("Forms: phronesis lists every skill; phronesis <category> "
                 "filters the list; phronesis all is the bare call; phronesis "
                 "<skill> shows one skill; phronesis <skill|category|all> "
                 "--install drafts, confirms, and installs one skill, a "
                 "whole category, or everything (a bare --project installs "
                 "in the project only); --uninstall removes one skill; "
                 "phronesis --update drafts and confirms the update of "
                 "every installed skill; -f skips the confirmation; "
                 "phronesis --init registers tab completion.")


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
    parser.add_argument("--init", action="store_true",
                        help="register the argcomplete tab-completion hook "
                             "in the shell (section 13)")
    parser.add_argument("--bashrc", metavar="<path>", type=pathlib.Path,
                        default=None,
                        help="with --init: the target file (default ~/.bashrc)")
    parser.add_argument("--dry-run", action="store_true",
                        help="with --init: print the hook block, change nothing")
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


def install_skills(skills, harness: harnesses.Harness, scope: str,
                   force: bool, ask=None) -> int:
    """Draft, confirm, then install or update the skills (SPEC section 6)."""
    if ask is None:
        ask = input
    if scope == "global":
        root = harness.global_dir()
    else:
        root = harness.project_dir(pathlib.Path.cwd())
    rows = []  # (kind, line, skill, existing): kind install / update / uptodate
    for skill in sorted(skills, key=lambda item: item.name):
        skill_md = root / skill.name / "SKILL.md"
        where = f"({harness.name}, {scope}) -> {skill_md}"
        name = colorize(skill.name, NAME_COLOR)
        version = colorize(skill.version, VERSION_COLOR)
        if not skill_md.is_file():
            rows.append(("install", f"would install {name} {version} {where}",
                         skill, None))
            continue
        existing = installed_version(skill_md)
        if existing == skill.version:  # SPEC items 6.2, 6.13
            rows.append(("uptodate",
                         f"{name} {version} is already up to date "
                         f"({harness.name}, {scope})", skill, existing))
            continue
        installed_colored = colorize(existing, CATEGORY_COLOR)
        rows.append(("update",
                     f"would update {name} {installed_colored} -> "
                     f"{version} {where}", skill, existing))
    for _kind, line, _skill, _existing in rows:
        print(line)
    actions = [row for row in rows if row[0] != "uptodate"]
    if not actions:  # SPEC item 6.13
        print("nothing to install")
        return 0
    if not confirm("install", len(actions), force, ask):
        print("aborted")
        return 0
    path = state.state_path()
    entries = state.load(path)
    for kind, _line, skill, existing in actions:
        skill_md = copy_skill(skill, root)
        entries = state.record(entries, skill, harness.name, scope, skill_md)
        if kind == "update":  # SPEC item 6.4, the 7.2 line shape
            print(f"updated {skill.name} {existing} -> {skill.version} "
                  f"({harness.name}, {scope})")
        else:
            print(f"installed {skill.name} {skill.version} "
                  f"({harness.name}, {scope}) -> {skill_md}")
    state.save(entries, path)
    return 0


def confirm(plan: str, count: int, force: bool, ask) -> bool:
    """One [Y/n] question on stderr; the empty default is yes (SPEC item 6.2)."""
    if force:
        return True
    print(f"proceed with {count} {plan}(s)? [Y/n] ", end="",
          file=sys.stderr, flush=True)
    try:
        answer = ask("").strip().lower()
    except EOFError:  # SPEC item 6.2.2: end of stdin means no
        return False
    return answer in ("", "y", "yes")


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


# --- tab-completion init (SPEC section 13, daedalus init pattern)

INIT_MARKER_BEGIN = "# BEGIN phronesis init: argcomplete"
INIT_MARKER_END = "# END phronesis init: argcomplete"
EXIT_NO_REGISTER = 3


def register_script_path() -> pathlib.Path | None:
    """This interpreter's register-python-argcomplete (SPEC item 13.3)."""
    beside = (pathlib.Path(sys.executable).parent
              / "register-python-argcomplete")
    # No resolve(): a venv python is a symlink into the system install;
    # resolving it would look beside the wrong python.
    if beside.is_file():
        return beside
    found = shutil.which("register-python-argcomplete")
    return pathlib.Path(found) if found else None


def build_hook_block(register_path: pathlib.Path) -> str:
    """The managed hook block for one register path (SPEC item 13.2)."""
    line = f"eval \"$('{register_path}' phronesis)\""
    return f"{INIT_MARKER_BEGIN}\n{line}\n{INIT_MARKER_END}\n"


def init_shell_completion(bashrc: pathlib.Path | None, dry_run: bool) -> int:
    """Register the argcomplete hook in the shell (SPEC section 13)."""
    if os.name != "posix":  # SPEC item 13.8
        print("nothing to do: tab completion is bash/zsh only")
        return 0
    register = register_script_path()
    if register is None:  # SPEC item 13.3
        print(f"phronesis: register-python-argcomplete not found next to "
              f"python ({sys.executable}) nor on PATH; reinstall phronesis "
              f"(argcomplete is a declared dependency)", file=sys.stderr)
        return EXIT_NO_REGISTER
    target = bashrc if bashrc is not None else pathlib.Path.home() / ".bashrc"
    if bashrc is None and os.environ.get("SHELL", "").endswith("zsh"):
        print("phronesis: SHELL is zsh: bash-completion emulation needs "
              "'autoload -U bashcompinit' and 'bashcompinit' before the "
              "hook", file=sys.stderr)
    existing = (target.read_text(encoding="utf-8") if target.exists() else "")
    if INIT_MARKER_BEGIN in existing:  # SPEC item 13.5
        print(f"already enabled: {INIT_MARKER_BEGIN} found in {target}")
        return 0
    block = build_hook_block(register)
    if dry_run:  # SPEC item 13.7
        print(block, end="")
        print(f"dry run: would append the block to {target}")
        return 0
    content = existing
    if content and not content.endswith("\n"):
        content += "\n"  # never glue the marker onto a line
    if content.strip():
        content += "\n"  # blank line before the block (SPEC item 13.4)
    target.write_text(content + block, encoding="utf-8")
    print(f"registered tab completion for phronesis in {target}")
    print("activate it now with: exec bash   (or open a new shell)")
    return 0


def update_all(force: bool, ask=None) -> int:
    """Draft, confirm, then update every installed skill (SPEC section 7)."""
    if ask is None:
        ask = input
    path = state.state_path()
    entries = state.load(path)
    if not entries:
        print("nothing installed")
        return 0
    updates = []  # (entry, skill, root)
    for entry in entries:
        skill = registry.SKILLS.get(entry["name"])
        if skill is None:
            print(f"phronesis: skill {entry['name']!r} is no longer bundled; "
                  f"kept as is", file=sys.stderr)
            continue
        # path is <skills root>/<name>/SKILL.md: the root is two levels up
        updates.append((entry, skill, pathlib.Path(entry["path"]).parent.parent))
    if not updates:
        print("nothing to update")
        return 0
    for entry, skill, _root in updates:
        name = colorize(skill.name, NAME_COLOR)
        old = colorize(entry["version"], CATEGORY_COLOR)
        new = colorize(skill.version, VERSION_COLOR)
        if pathlib.Path(entry["path"]).is_file():
            print(f"would update {name} {old} -> {new} "
                  f"({entry['harness']}, {entry['scope']})")
        else:
            print(f"would reinstall {name} {new} "
                  f"({entry['harness']}, {entry['scope']})")
    if not confirm("update", len(updates), force, ask):
        print("aborted")
        return 0
    for entry, skill, root in updates:
        copy_skill(skill, root)
        print(f"updated {skill.name} {entry['version']} -> {skill.version} "
              f"({entry['harness']}, {entry['scope']})")
        state.refresh_version(entries, entry, skill.version)
    state.save(entries, path)
    return 0


def show_skills(skills) -> None:
    """The version line and table for skills (SPEC items 3.3.1 to 3.3.5)."""
    print(format_list(f"Phronesis Version: {version()}", list(skills)))


def resolve_installs(word: str) -> list[registry.Skill]:
    """The skills behind one install word: all, a category, or one (SPEC 3.1.1, 6.10)."""
    if word == "all":
        return list(registry.SKILLS.values())
    if word in registry.CATEGORIES:
        return list(registry.skills_in_category(word).values())
    return [lookup_skill(word)]


def dispatch(parsed: argparse.Namespace) -> int:
    """Handle the parsed arguments (SPEC items 3.1 to 3.5, sections 6, 7, 13)."""
    if parsed.version:
        print(f"phronesis {version()}")
        return 0
    if (parsed.bashrc is not None or parsed.dry_run) and not parsed.init:
        raise UsageError("usage: phronesis --init [--bashrc <path>] [--dry-run]")
    if parsed.init:  # SPEC item 13.9
        return init_shell_completion(parsed.bashrc, parsed.dry_run)
    if parsed.update:
        return update_all(parsed.force)
    if parsed.install and parsed.project:
        raise UsageError("pick one of --install or --project, not both")
    if parsed.install and parsed.uninstall:
        raise UsageError("pick one of --install or --uninstall, not both")
    if parsed.uninstall:
        if len(parsed.words) != 1:
            raise UsageError("usage: phronesis <skill> --uninstall [--project] "
                             "[--harness <name>] - one skill at a time; "
                             "'all' and categories are not removable")
        word = parsed.words[0]
        if word == "all" or word in registry.CATEGORIES:
            raise UsageError("usage: phronesis <skill> --uninstall [--project] "
                             "[--harness <name>] - one skill at a time; "
                             "'all' and categories are not removable")
        scope = "project" if parsed.project else "global"
        harness = harnesses.lookup(parsed.harness)
        return uninstall_skill(word, harness, scope)
    if parsed.install or parsed.project:
        if len(parsed.words) != 1:
            raise UsageError("usage: phronesis <skill|category|all> "
                             "--install | --project [-f] [--harness <name>]")
        scope = "global" if parsed.install else "project"
        skills = resolve_installs(parsed.words[0])
        harness = harnesses.lookup(parsed.harness)
        return install_skills(skills, harness, scope, parsed.force)
    if parsed.list or not parsed.words:
        show_skills(registry.SKILLS.values())
        return 0
    word = parsed.words[0]
    if len(parsed.words) == 1 and (word == "all" or word in registry.CATEGORIES):
        skills = (registry.SKILLS.values() if word == "all"
                  else registry.skills_in_category(word).values())
        show_skills(skills)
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
