"""phronesis command line: catalog, search, install, update, uninstall,
list, and shell init (SPEC sections 3 to 14).

Parsed with argparse; completion via argcomplete; every observable
behavior is stated in SPEC.md sections 3 to 7 and 13.
"""
from __future__ import annotations

import argparse
import dataclasses
import difflib
import fnmatch
import json
import os
import re
import pathlib
import shlex
import shutil
import subprocess
import sys

try:  # SPEC item 1.5: completion is optional and never breaks the CLI
    from argcomplete import autocomplete as _autocomplete
except ImportError:  # pragma: no cover - only hit without argcomplete
    _autocomplete = None

from phronesis import completions
from phronesis import harnesses
from phronesis import registry
from phronesis import sources
from phronesis import state
from phronesis import version
from phronesis.formatting import (CATEGORY_COLOR, NAME_COLOR, VERSION_COLOR,
                                  colorize, format_list)

USAGE = ("phronesis [-h] [--version] [--init] [--bashrc <path>] "
         "[--dry-run] | phronesis <verb> [<args>]")

PARSER_DESCRIPTION = "One CLI, a chest of skills (SPEC.md)."

PARSER_EPILOG = ("Verbs: a bare phronesis lists the bundled skills; "
                 "search runs a regex over the catalog; show prints one "
                 "skill card; install drafts, confirms, and installs a "
                 "skill by name or id (--project scopes it, --source "
                 "picks the origin source); uninstall removes it "
                 "again; update refreshes every installed skill or one; "
                 "list shows every installation, tracked or not; "
                 "`source add` adds a source feed (planned, exits 2); "
                 "`source edit` opens the sources file in your editor. "
                 "install and update print a draft and ask [Y/n] unless "
                 "-f / --force is passed. phronesis --init registers "
                 "tab completion.")

USAGE_VERBS = (
    ("catalog", "list every bundled (builtin) skill"),
    ("search", "search skills by a regex over name, id, description, category"),
    ("show", "show one skill card and the install hint"),
    ("install", "install a skill by name or id (globally, or in the project)"),
    ("uninstall", "remove an installed skill"),
    ("update", "update every installed skill, or one"),
    ("list", "list every installation, tracked or untracked"),
    ("source", "manage source feeds: add (planned), edit (open $EDITOR)"),
)


class UsageError(Exception):
    """Bad phronesis arguments or an unknown skill (SPEC items 3.2, 3.5)."""


class PhronesisParser(argparse.ArgumentParser):
    """Parser that raises UsageError instead of exiting (SPEC item 3.6)."""

    def error(self, message: str) -> None:
        """argparse would exit(2); return the message through main instead."""
        raise UsageError(message)


def build_parser() -> PhronesisParser:
    """The phronesis parser (SPEC items 3.1, 3.8)."""
    parser = PhronesisParser(prog="phronesis", usage=USAGE,
                             description=PARSER_DESCRIPTION,
                             epilog=PARSER_EPILOG, allow_abbrev=False)
    parser.add_argument("--version", action="store_true",
                        help="print the installed version")
    parser.add_argument("--init", action="store_true",
                        help="register the argcomplete tab-completion hook "
                             "in the shell (section 13)")
    parser.add_argument("--bashrc", metavar="<path>", type=pathlib.Path,
                        default=None,
                        help="with --init: the target file (default ~/.bashrc)")
    parser.add_argument("--dry-run", action="store_true",
                        help="with --init: print the hook block, change nothing")
    verbs = parser.add_subparsers(dest="verb", metavar="<verb>")

    verbs.add_parser("catalog",
                     help="list every bundled (builtin) skill")
    search = verbs.add_parser("search",
                              help="regex search over the bundled skills")
    search.add_argument("pattern", nargs="?", default=None,
                        help="a regex over name, id, description, category")
    show = verbs.add_parser("show", help="one skill card and an install hint")
    show.add_argument("skill", metavar="<skill>")
    install = verbs.add_parser("install", help="draft, confirm, install a skill")
    install.add_argument("skill", metavar="<skill>")
    install.add_argument("-f", "--force", action="store_true",
                         help="run the plan without the confirmation")
    install.add_argument("--project", action="store_true",
                         help="install in the project only")
    install.add_argument("--source", metavar="<source>", default=None,
                         help="install from this registered source name "
                              "(SPEC item 3.11.2)"
                         ).completer = completions.source_completer
    harness_action = install.add_argument("--harness", metavar="<name>",
                                          default="vibe",
                                          choices=sorted(
                                              harnesses.HARNESS_REGISTRY),
                                          help="target harness (default: vibe)")
    uninstall = verbs.add_parser("uninstall", help="remove an installed skill")
    uninstall.add_argument("skill", metavar="<skill>")
    uninstall.add_argument("--project", action="store_true",
                           help="remove from the project scope")
    uninstall.add_argument("--harness", metavar="<name>", default="vibe",
                           choices=sorted(harnesses.HARNESS_REGISTRY),
                           help="target harness (default: vibe)"
                           ).completer = completions.harness_completer
    update = verbs.add_parser("update", help="update every installed skill, or one")
    update.add_argument("skill", nargs="?", default=None, metavar="<skill>",
                        help="limit the update to this skill")
    update.add_argument("-f", "--force", action="store_true",
                        help="run the plan without the confirmation")
    verbs.add_parser("list", help="list every installation, tracked or not")
    source = verbs.add_parser("source",
                              help="manage source feeds (SPEC section 14)")
    source_subs = source.add_subparsers(dest="source_verb",
                                        metavar="<sub>")
    source_add = source_subs.add_parser(
        "add", help="add a source feed (planned, not implemented)")
    source_add.add_argument("ref", metavar="<path-or-url>",
                            help="path or URL of a source JSON feed")
    source_subs.add_parser(
        "edit", help="edit the sources file in your $VISUAL / $EDITOR")
    harness_action.completer = completions.harness_completer
    return parser


def _close_matches(name: str, candidates: list[str]) -> list[str]:
    """Up to 3 names with similarity at least 0.6 (SPEC item 3.5)."""
    return difflib.get_close_matches(name, candidates, n=3)


def resolve_entry(word: str, feeds: list[sources.Feed],
                  source: str | None = None) -> sources.Entry:
    """A catalog entry for a word; UsageError with close matches (3.5, 3.11)."""
    if source is not None and not any(feed.name == source
                                      for feed in feeds):
        raise UsageError(f"unknown source {source!r}")  # SPEC 3.11.2
    entry = sources.resolve(feeds, word, source)
    if entry is not None:
        return entry
    candidates = {item.name for feed in feeds for item in feed.entries}
    candidates |= {item.id for feed in feeds for item in feed.entries}
    candidates |= {item.category for feed in feeds for item in feed.entries}
    word_for_matches = word.rpartition(".")[2]  # an id word hints on its name
    matches = _close_matches(word_for_matches, sorted(candidates))
    hint = f"did you mean: {', '.join(matches)}" if matches else "run 'phronesis search'"
    raise UsageError(f"unknown skill {word!r}; {hint}")


def feed_entries() -> list[sources.Entry]:
    """The name-deduped catalog of every registered source (14.4)."""
    return sources.catalog(sources.load_feeds())


def _relative(source_dir: pathlib.Path, path: pathlib.Path) -> str:
    """A source-root-relative posix path, robust to directory links."""
    relative = os.path.relpath(path, start=source_dir).replace(os.sep, "/")
    return relative


def _protected_paths(root: pathlib.Path, base: pathlib.Path,
                     protected: tuple[str, ...]) -> list[str]:
    """Sorted root-relative paths of the files under base matching a
    protected pattern (SPEC items 14.2.1 protection, 6.8, 6.9)."""
    matches = []
    for directory, dirs, names in os.walk(base):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in names:
            path = pathlib.Path(directory) / name
            relative = _relative(root, path)
            if any(fnmatch.fnmatch(relative, pattern) for pattern in protected):
                matches.append(relative)
    return sorted(set(matches))


def copy_skill(skill: registry.Skill, target_dir: pathlib.Path,
               force: bool = False, ask=None) -> pathlib.Path:
    """Copy the fetched tree; protected files are add-only or
    wipe-guarded by the skip-or-overwrite prompt (SPEC items 6.8, 6.18)."""
    if ask is None:
        ask = input
    destination = target_dir / skill.name
    target_dir.mkdir(parents=True, exist_ok=True)

    def ignore(directory, names):
        skipped = set()
        for name in names:
            relative = _relative(skill.source_dir,
                                 pathlib.Path(directory) / name)
            if any(fnmatch.fnmatch(relative, pattern)
                   for pattern in skill.protected):
                skipped.add(name)
        return skipped | {".git"}

    shutil.copytree(skill.source_dir, destination, dirs_exist_ok=True,
                    ignore=ignore)
    protected = _protected_paths(skill.source_dir, skill.source_dir,
                                 skill.protected)
    for relative in protected:
        incoming = skill.source_dir / relative
        kept_file = destination / relative
        if not kept_file.is_file():
            kept_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(incoming, kept_file)  # add-only (SPEC item 6.8)
        elif (kept_file.read_bytes() != incoming.read_bytes()
                and prompt_skip_or_overwrite(
                    f"{skill.name}: the incoming {relative} differs from "
                    f"the kept one", force, ask)):
            shutil.copy2(incoming, kept_file)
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
    """Draft, confirm, then install or update the skills (SPEC section 6).

    `skills` is the single selected skill wrapped in a list; the plan
    loop stays name-ordered so a future bulk form would need no rework.
    """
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
        skill_md = copy_skill(skill, root, force, ask)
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


def prompt_skip_or_overwrite(context: str, force: bool, ask) -> bool:
    """[s]kip or [o]verwrite; only an explicit overwrite wipes (SPEC items 6.18, 6.18.1).

    force and end of stdin both keep the file: no unattended run
    ever wipes a protected file.
    """
    if force:
        return False
    try:
        print(f"{context} [s]kip or [o]verwrite? (skip) ", end="",
              file=sys.stderr, flush=True)
        answer = ask("").strip().lower()
    except EOFError:
        return False
    return answer in ("o", "overwrite")


def uninstall_skill(name: str, harness: harnesses.Harness, scope: str,
                    ask=None) -> int:
    """Remove one installed skill; protected files prompt first (SPEC items 6.6, 6.9, 6.18)."""
    if ask is None:
        ask = input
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
    path = state.state_path()
    entries = state.load(path)
    recorded = next((entry for entry in entries
                     if (entry.get("name"), entry.get("harness"),
                         entry.get("scope"))
                     == (name, harness.name, scope)), None)
    protected = tuple(recorded.get("protected") or ()) if recorded else ()
    kept = _protected_paths(target, target, protected)  # SPEC item 6.9
    if kept and prompt_skip_or_overwrite(
            f"{name}: uninstalling would wipe the protected {kept[0]}"
            + (f" (+{len(kept) - 1} more)" if len(kept) > 1 else ""),
            False, ask):
        kept = []
    if kept:
        backup = [(relative, (target / relative).read_bytes())
                  for relative in kept]
        shutil.rmtree(target)
        target.mkdir(parents=True)
        for relative, content in backup:
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
    else:
        shutil.rmtree(target)
    remaining = [entry for entry in entries
                 if (entry.get("name"), entry.get("harness"),
                     entry.get("scope")) != (name, harness.name, scope)]
    if len(remaining) != len(entries):
        state.save(remaining, path)
    print(f"removed {name} {data['version']} ({harness.name}, {scope}) "
          f"-> {skill_md}")
    for relative in kept:
        print(f"kept {relative} -> {target / relative}")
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


def update_all(force: bool, ask=None, name: str | None = None) -> int:
    """Draft, confirm, then update installed skills (SPEC section 7).

    With a skill word the update covers only the entries named after
    it; a word with no tracked entry exits 2.
    """
    if ask is None:
        ask = input
    path = state.state_path()
    all_entries = state.load(path)
    entries = all_entries
    if name is not None:
        # the selected entries are the same objects: refreshing a
        # version and saving all_entries keeps every other record
        entries = [entry for entry in all_entries if entry.get("name") == name]
        if not entries:
            tracked = sorted({entry["name"] for entry in all_entries})
            matches = _close_matches(name, tracked)
            hint = (f"; did you mean: {', '.join(matches)}"
                    if matches else "")
            raise UsageError(f"no tracked installation named {name!r}{hint}")
    if not entries:
        print("nothing installed")
        return 0
    feeds = sources.load_feeds()  # SPEC item 14.5: re-fetch from origins
    updates = []  # (state entry, fetched skill, root, temp dir or None)
    for entry in entries:
        origin = entry.get("source", "builtin")  # legacy rows are builtin
        resolved = sources.resolve(feeds, entry["name"], source=origin)
        if resolved is None:
            print(f"phronesis: skill {entry['name']!r} is in no registered "
                  f"source anymore; kept as is", file=sys.stderr)
            continue
        try:
            skill, temp = sources.fetch(resolved, feeds)
        except sources.SourcesError as error:
            print(f"phronesis: {error}", file=sys.stderr)
            continue
        # path is <skills root>/<name>/SKILL.md: the root is two levels up
        root = pathlib.Path(entry["path"]).parent.parent
        updates.append((entry, skill, root, temp))
    up_to_date = [entry for entry, skill, _root, _temp in updates
                  if entry["version"] == skill.version
                  and pathlib.Path(entry["path"]).is_file()]  # 7.9
    updates = [row for row in updates if row[0] not in up_to_date]
    for entry in up_to_date:
        print(f"{entry['name']} {entry['version']} is already up to date "
              f"({entry['harness']}, {entry['scope']})")
    if not updates:
        print("nothing to update")
        return 0
    try:
        for entry, skill, _root, _temp in updates:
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
        for entry, skill, root, _temp in updates:
            copy_skill(skill, root, force, ask)
            print(f"updated {skill.name} {entry['version']} -> {skill.version} "
                  f"({entry['harness']}, {entry['scope']})")
            state.refresh_version(all_entries, entry, skill.version,
                                  skill.protected)
    finally:
        for _entry, _skill, _root, temp in updates:
            if temp is not None:
                temp.cleanup()
    state.save(all_entries, path)
    return 0


def show_skills(skills) -> None:
    """The version line and table for skills (SPEC items 3.3.1 to 3.3.5)."""
    print(format_list(f"Phronesis Version: {version()}", list(skills)))


def search_skills(pattern: str | None) -> int:
    """Regex search over every registered source (SPEC item 3.4)."""
    matcher = None
    if pattern:
        try:
            matcher = re.compile(pattern, re.IGNORECASE)
        except re.error as error:
            raise UsageError(f"invalid regex {pattern!r}: {error}") from error
    matches = []
    for entry in sorted(feed_entries(), key=lambda e: e.name):
        if matcher is None or matcher.search(
                f"{entry.name} {entry.id} {entry.description} {entry.category}"):
            matches.append(entry)
    if not matches:
        print("no match")
        return 0
    show_skills(matches)
    return 0


@dataclasses.dataclass
class InstalledRow:
    """One installation row for `phronesis list` (SPEC items 3.9, 6.16)."""

    name: str
    id: str
    version: str
    category: str
    source: str
    skill_dir: pathlib.Path

    @property
    def description(self) -> str:
        """The line under the row: the installed directory path."""
        return str(self.skill_dir)


def tracked_row(entry: dict, feed_by_name: dict) -> InstalledRow:
    """One tracked entry as a row (SPEC items 6.16, 6.17, 14.5)."""
    skill_dir = pathlib.Path(entry["path"]).parent
    catalog_entry = feed_by_name.get((entry.get("source", "builtin"),
                                      entry["name"]))
    category = "-"
    if catalog_entry is not None:
        category = catalog_entry.category
    else:
        skill_md = skill_dir / "SKILL.md"
        try:
            data = registry.parse_frontmatter(
                skill_md.read_text(encoding="utf-8"), origin=str(skill_md))
            category = str(data["category"])
        except (registry.RegistryError, OSError):
            pass
    return InstalledRow(name=entry["name"],
                        id=entry.get("id") or (catalog_entry.id
                                               if catalog_entry is not None
                                               else entry["name"]),
                        version=entry["version"],
                        category=category,
                        source=entry.get("source", "builtin")
                        if catalog_entry is not None else "unknown",
                        skill_dir=skill_dir)


def untracked_rows() -> list[InstalledRow]:
    """Skill directories on disk with no state entry (SPEC item 6.16)."""
    tracked = {(entry.get("name"), entry.get("harness"), entry.get("scope"))
               for entry in state.load(state.state_path())}
    rows = []
    seen_roots: set[pathlib.Path] = set()  # SPEC item 6.16.1
    for harness in harnesses.HARNESS_REGISTRY.values():
        for scope, root in (("global", harness.global_dir()),
                            ("project",
                             harness.project_dir(pathlib.Path.cwd()))):
            if root.resolve() in seen_roots:
                continue  # the same directory under two scopes counts once
            seen_roots.add(root.resolve())
            if not root.is_dir():
                continue
            for item in sorted(root.iterdir()):
                if (item.name, harness.name, scope) in tracked:
                    continue
                skill_md = item / "SKILL.md"
                if not skill_md.is_file():
                    continue
                try:  # SPEC items 4.8, 6.16: a lenient read
                    data = registry.lenient_frontmatter(
                        skill_md.read_text(encoding="utf-8"))
                except OSError:
                    continue
                if data is None or str(data.get("name", "")) != item.name:
                    continue
                rows.append(InstalledRow(name=item.name,
                                         id=item.name,
                                         version=str(data.get("version")
                                                     or "unknown"),
                                         category=str(data.get("category")
                                                      or "-"),
                                         source="untracked", skill_dir=item))
    return rows


def list_installed() -> int:
    """Every installation, tracked or not (SPEC items 6.16 to 6.17)."""
    loaded_feeds = sources.load_feeds()
    feed_by_name = {(feed.name, item.name): item
                    for feed in loaded_feeds for item in feed.entries}
    rows = [tracked_row(entry, feed_by_name)
            for entry in state.load(state.state_path())]
    rows.extend(untracked_rows())
    if not rows:
        print("nothing installed")
        return 0
    rows.sort(key=lambda row: (row.name, str(row.skill_dir)))
    print(format_list(f"Phronesis Version: {version()}", rows))
    return 0


SOURCES_SHAPE = ('{"sources": [{"name": "...", '
                 '"ref": "<path-or-url>"}]}')
FALLBACK_EDITOR = "vi"


def editor_command(path: pathlib.Path) -> list[str]:
    """The editor plus the file path: $VISUAL, $EDITOR, else vi (SPEC item 14.8)."""
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR") \
        or FALLBACK_EDITOR
    return [*shlex.split(editor), str(path)]


def edit_source_file() -> int:
    """Create or bootstrap the sources file, then open it (SPEC item 14.8)."""
    path = sources.sources_path()
    if not path.is_file() or sources.registered() == sources.DEFAULT_SOURCES \
            and not path.read_text(encoding="utf-8").strip().endswith("builtin}"):
        # a missing file, or the 0.9.x "{"sources": []}" placeholder:
        # both materialize the default (SPEC items 14.1, 14.8)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"sources": sources.DEFAULT_SOURCES},
                                   indent=2) + "\n",
                        encoding="utf-8")
        print(f"bootstrapped {path} with the default builtin source;")
        print(f"a source row: {SOURCES_SHAPE}")
    command = editor_command(path)
    try:
        completed = subprocess.run(command, check=False)
    except OSError as error:  # an editor that cannot launch exits 2 (14.8)
        raise UsageError(f"editor {command[0]!r} cannot launch: {error}") \
            from error
    return completed.returncode


def show_usage() -> None:
    """The apt-style usage block for the bare call (SPEC item 3.10)."""
    print(f"phronesis {version()} ({len(feed_entries())} skills)")
    print("Usage: phronesis [options] <verb> [<args>]")
    print()
    print("phronesis is a package manager for agent skills: SKILL.md "
          "instruction")
    print("packages bundled in this install and installed into agent "
          "harnesses")
    print("such as Vibe; a per-machine state file drives updates.")
    print()
    print("Most used verbs:")
    for name, summary in USAGE_VERBS:
        print(f"  {name} - {summary}")
    print()
    print("See 'phronesis <verb> --help' about a verb's arguments.")
    print("Tab completion: run 'phronesis --init' once.")


def dispatch(parsed: argparse.Namespace) -> int:
    """Handle the parsed arguments (SPEC items 3.1, 3.8, sections 6, 7, 13)."""
    if parsed.version:
        print(f"phronesis {version()}")
        return 0
    if (parsed.bashrc is not None or parsed.dry_run) and not parsed.init:
        raise UsageError("usage: phronesis --init [--bashrc <path>] [--dry-run]")
    if parsed.init:  # SPEC item 13.9
        return init_shell_completion(parsed.bashrc, parsed.dry_run)
    verb = parsed.verb
    if verb is None:  # the apt-style usage block (SPEC item 3.10)
        show_usage()
        return 0
    if verb == "catalog":  # SPEC item 3.1.1
        show_skills(feed_entries())
        return 0
    if verb == "search":
        return search_skills(parsed.pattern)
    if verb == "show":
        entry = resolve_entry(parsed.skill, sources.load_feeds())
        show_skills([entry])
        print()
        print(f"install: phronesis install {entry.id}")
        return 0
    if verb == "install":
        feeds = sources.load_feeds()
        entry = resolve_entry(parsed.skill, feeds, parsed.source)
        harness = harnesses.lookup(parsed.harness)
        scope = "project" if parsed.project else "global"
        skill, temp = sources.fetch(entry, feeds)
        try:
            return install_skills([skill], harness, scope, parsed.force)
        finally:
            if temp is not None:
                temp.cleanup()
    if verb == "uninstall":
        harness = harnesses.lookup(parsed.harness)
        scope = "project" if parsed.project else "global"
        return uninstall_skill(parsed.skill, harness, scope)
    if verb == "update":
        return update_all(parsed.force, name=parsed.skill)
    if verb == "list":
        return list_installed()
    if verb == "source":  # SPEC item 3.1.2
        if parsed.source_verb == "edit":  # SPEC item 14.8: the shipped piece
            return edit_source_file()
        if parsed.source_verb == "add":  # SPEC item 14.6
            name = sources.add_source(parsed.ref)
            print(f"added source {name} -> {parsed.ref}")
            return 0
        raise UsageError("a `source` sub-command is required: add or edit")
    raise UsageError(f"unknown command {verb!r}")


def main(argv: list[str] | None = None) -> int:
    """CLI entry point; phronesis errors exit with 2 (SPEC items 3.1, 3.5)."""
    parser = build_parser()
    if _autocomplete is not None:  # SPEC item 3.8
        _autocomplete(parser)
    try:
        parsed = parser.parse_args(sys.argv[1:] if argv is None else argv)
        return dispatch(parsed)
    except (UsageError, state.StateError, harnesses.HarnessError,
            sources.SourcesError) as error:
        print(f"phronesis: {error}", file=sys.stderr)
        return 2
