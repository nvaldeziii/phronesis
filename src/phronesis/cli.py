"""phronesis command line: catalog, search, install, update, uninstall,
list, verify, outdated, export, import, source, and shell init (SPEC
sections 3 to 14).

Parsed with argparse; completion via argcomplete; every observable
behavior is stated in SPEC.md sections 3 to 7 and 13.
"""
from __future__ import annotations

import argparse
import dataclasses
import difflib
import fnmatch
import importlib.util
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

if importlib.util.find_spec("argcomplete") is not None:  # SPEC item 1.5: optional
    from argcomplete import autocomplete as _autocomplete
else:  # pragma: no cover - only hit without argcomplete
    _autocomplete = None

from phronesis import (
    completions,
    dependencies,
    harnesses,
    progress,
    registry,
    self_update,
    sources,
    state,
    version,
)
from phronesis.formatting import (
    CATEGORY_COLOR,
    DESCRIPTION_INDENT,
    NAME_COLOR,
    VERSION_COLOR,
    colorize,
    fit_install_line,
    format_list,
)

NO_PROGRESS = progress.disabled()
USAGE = ("phronesis [-h] [--version] [--init] [--bashrc <path>] "
         "[--profile <path>] [--dry-run] | phronesis --update [--dry-run] "
         "| phronesis <verb> [<args>]")
UPDATE_USAGE = "usage: phronesis --update [--dry-run]"

PARSER_DESCRIPTION = "One CLI, a chest of skills (SPEC.md)."

PARSER_EPILOG = ("Verbs: a bare phronesis lists the bundled skills; "
                 "search runs a regex over the catalog; show prints one "
                 "skill card; install drafts, confirms, and installs a "
                 "skill by name or id (--project scopes it, --source "
                 "picks the origin source, --harness all targets every "
                 "harness); uninstall removes it again; update refreshes "
                 "every installed skill or one; list shows every "
                 "installation; verify checks installed files against "
                 "the state; outdated compares with the origins; export "
                 "and import write and read a lock file; source add, "
                 "list, update, remove, and edit manage the feeds. "
                 "install and update print a draft and ask [Y/n] unless "
                 "-f / --force is passed (-y / --yes confirms but fails "
                 "on any protected-file conflict). --offline uses only "
                 "cached feeds and checkouts; --json prints lists as "
                 "JSON. phronesis --init registers tab completion; "
                 "phronesis --update upgrades phronesis itself.")

USAGE_VERBS = (
    ("catalog", "list every skill in the registered sources"),
    ("search", "search skills by a regex over name, id, description, category"),
    ("show", "show one skill card and the install hint"),
    ("install", "install a skill by name or id (globally, or in the project)"),
    ("uninstall", "remove an installed skill"),
    ("update", "update every installed skill, or one"),
    ("list", "list every installation, tracked or untracked"),
    ("verify", "check installed files against the recorded hashes"),
    ("outdated", "compare installed versions with the origins, for every skill or one"),
    ("export", "write the installed set as a lock file"),
    ("import", "install the set a lock file records"),
    ("source", "manage source feeds: add, list, update, remove, edit"),
)

EXIT_PROBLEMS = 1  # verify found modified or missing installs (SPEC 3.7)
COLUMNS = ("name", "id", "version", "harness", "scope", "path")


INIT_MARKER_BEGIN = "# BEGIN phronesis init: argcomplete"
INIT_MARKER_END = "# END phronesis init: argcomplete"
EXIT_NO_REGISTER = 3

SOURCES_SHAPE = ('{"sources": [{"name": "...", '
                 '"ref": "<path-or-url>"}]}')
FALLBACK_EDITOR = "notepad" if os.name == "nt" else "vi"  # vi is absent on Windows (audit 4.3.3)


MIGRATING_VERBS = ("show", "list", "update", "uninstall", "verify", "outdated",
                   "export", "install", "import")  # verbs that read installed.json (14.12.2)


class UsageError(Exception):
    """Bad phronesis arguments or an unknown skill (SPEC items 3.2, 3.5)."""


class PhronesisParser(argparse.ArgumentParser):
    """Parser that raises UsageError instead of exiting (SPEC item 3.6)."""

    def error(self, message: str) -> None:
        """argparse would exit(2); return the message through main instead."""
        raise UsageError(message)


def _offline_parent() -> argparse.ArgumentParser:
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument("--offline", action="store_true",
                        help="use only cached feeds and checkouts; no network")
    return parent


def _progress_parent() -> argparse.ArgumentParser:
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument("--no-progress", action="store_true",
                        help="do not draw the progress line on stderr")
    return parent


def _json_parent() -> argparse.ArgumentParser:
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument("--json", action="store_true",
                        help="print the rows as JSON")
    return parent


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
                        help="with --init on bash/zsh: the target file "
                             "(default ~/.bashrc)")
    parser.add_argument("--profile", metavar="<path>", type=pathlib.Path,
                        default=None,
                        help="with --init on Windows: the PowerShell profile "
                             "(default: $PROFILE)")
    parser.add_argument("--update", action="store_true",
                        help="upgrade phronesis itself with the tool that "
                             "installed it (SPEC item 3.12)")
    parser.add_argument("--dry-run", action="store_true",
                        help="with --init: print the hook block; with "
                             "--update: print what would run; change nothing")
    offline = _offline_parent()
    no_progress = _progress_parent()
    as_json = _json_parent()
    harness_names = sorted(harnesses.HARNESS_REGISTRY) + ["all"]
    verbs = parser.add_subparsers(dest="verb", metavar="<verb>")

    verbs.add_parser("catalog", parents=[offline, no_progress, as_json],
                     help="list every skill in the registered sources")
    search = verbs.add_parser("search", parents=[offline, no_progress, as_json],
                              help="regex search over the registered sources")
    search.add_argument("pattern", nargs="?", default=None,
                        help="a regex over name, id, description, category")
    show = verbs.add_parser("show", parents=[offline, no_progress],
                            help="one skill card and an install hint")
    show.add_argument("skill", metavar="<skill>")
    install = verbs.add_parser("install", parents=[offline, no_progress],
                               help="draft, confirm, install a skill")
    install.add_argument("skill", metavar="<skill>")
    install.add_argument("-f", "--force", action="store_true",
                         help="run the plan without the confirmation")
    install.add_argument("-y", "--yes", action="store_true",
                         help="confirm, but fail on any protected-file conflict")
    install.add_argument("--no-deps", action="store_true",
                         help="do not plan the skill's dependencies "
                              "(SPEC item 16.6)")
    install.add_argument("--project", action="store_true",
                         help="install in the project only")
    install.add_argument("--source", metavar="<source>", default=None,
                         help="install from this registered source name "
                              "(SPEC item 3.11.2)"
                         ).completer = completions.source_completer
    install.add_argument("--harness", metavar="<name>", default=None,
                         choices=harness_names,
                         help="target harness, or 'all' (default: every "
                              "harness detected on this machine, else vibe)"
                         ).completer = completions.harness_completer
    uninstall = verbs.add_parser("uninstall", help="remove an installed skill")
    uninstall.add_argument("skill", metavar="<skill>")
    uninstall.add_argument("--project", action="store_true",
                           help="remove from the project scope")
    uninstall.add_argument("--harness", metavar="<name>", default=None,
                           choices=sorted(harnesses.HARNESS_REGISTRY),
                           help="target harness (default: detected or vibe)"
                           ).completer = completions.harness_completer
    update = verbs.add_parser("update", parents=[offline, no_progress],
                              help="update every installed skill, or one")
    update.add_argument("skill", nargs="?", default=None, metavar="<skill>",
                        help="limit the update to this skill")
    update.add_argument("-f", "--force", action="store_true",
                        help="run the plan without the confirmation")
    update.add_argument("-y", "--yes", action="store_true",
                        help="confirm, but fail on any protected-file conflict")
    update.add_argument("--no-deps", action="store_true",
                        help="do not plan or check dependencies "
                             "(SPEC item 16.6)")
    verbs.add_parser("list", parents=[offline, no_progress, as_json],
                     help="list every installation, tracked or untracked")
    verbs.add_parser("verify", parents=[as_json],
                     help="check installed files against the recorded hashes")
    outdated = verbs.add_parser("outdated", parents=[offline, no_progress, as_json],
                                help="compare installed versions with the origins")
    outdated.add_argument("skill", metavar="<skill>", nargs="?", default=None,
                          help="only this skill, by name or id (default: all)")
    export = verbs.add_parser("export", help="write the installed set as a lock file")
    export.add_argument("file", metavar="<file>",
                        help="the lock file to write, or - for stdout")
    import_ = verbs.add_parser("import", parents=[offline, no_progress],
                               help="install the set a lock file records")
    import_.add_argument("file", metavar="<file>", help="the lock file to read")
    import_.add_argument("-f", "--force", action="store_true",
                         help="run the plan without the confirmation")
    import_.add_argument("-y", "--yes", action="store_true",
                         help="confirm, but fail on any protected-file conflict")
    source = verbs.add_parser("source",
                              help="manage source feeds (SPEC section 14)")
    source_subs = source.add_subparsers(dest="source_verb",
                                        metavar="<sub>")
    source_add = source_subs.add_parser(
        "add", help="add a source feed (SPEC section 14)")
    source_add.add_argument("ref", metavar="<path-or-url>",
                            help="path or URL of a source JSON feed")
    source_subs.add_parser("list", parents=[as_json],
                           help="list the registered sources and cache ages")
    source_subs.add_parser(
        "update", parents=[no_progress],
        help="re-read every registered feed from its origin")
    source_remove = source_subs.add_parser(
        "remove", help="unregister a source (installed skills stay)")
    source_remove.add_argument("name", metavar="<name>")
    source_subs.add_parser(
        "edit", help="edit the sources file in your $VISUAL / $EDITOR")
    return parser


def _close_matches(name: str, candidates: list[str]) -> list[str]:
    """Up to 3 names with similarity at least 0.6 (SPEC item 3.5)."""
    return difflib.get_close_matches(name, candidates, n=3)


def _migrate_installed() -> None:
    """Rename retired ids and sources in installed.json once (SPEC item 14.12.2)."""
    try:
        notes = state.migrate(state.state_path(), sources.MOVED_IDS,
                              sources.RETIRED_SOURCES)
    except OSError as error:  # a read-only state file: warn and go on (7.3.4)
        print(f"phronesis: installed.json could not be updated ({error}); "
              "retired ids are mapped for this run only", file=sys.stderr)
        return
    except state.StateError:
        return  # the verb reports the broken file itself
    for note in notes:
        print(f"phronesis: {note}", file=sys.stderr)


def resolve_entry(word: str, feeds: list[sources.Feed],
                  source: str | None = None) -> sources.Entry:
    """A catalog entry for a word; UsageError with close matches (3.5, 3.11)."""
    if source in sources.RETIRED_SOURCES:  # --source <retired name> (SPEC 14.12.3)
        new = sources.RETIRED_SOURCES[source]
        print(f"phronesis: source {source!r} is now {new!r}", file=sys.stderr)
        source = new
    if source is not None and not any(feed.name == source
                                      for feed in feeds):
        raise UsageError(f"unknown source {source!r}")  # SPEC 3.11.2
    entry = sources.resolve(feeds, word, source)  # may raise AmbiguousError
    if entry is not None:
        return entry
    candidates = {item.name for feed in feeds for item in feed.entries}
    candidates |= {item.id for feed in feeds for item in feed.entries}
    candidates |= {item.category for feed in feeds for item in feed.entries}
    word_for_matches = word.rpartition(".")[2]  # an id word hints on its name
    matches = _close_matches(word_for_matches, sorted(candidates))
    hint = f"did you mean: {', '.join(matches)}" if matches else "run 'phronesis search'"
    raise UsageError(f"unknown skill {word!r}; {hint}")


def feed_entries(offline: bool = False,
                 bar: progress.Progress = NO_PROGRESS) -> list[sources.Entry]:
    """Every entry of every registered source (SPEC item 14.4)."""
    return sources.catalog(sources.load_feeds(offline=offline, progress=bar))


def make_progress(no_progress: bool, as_json: bool) -> progress.Progress:
    """The run's progress line: on a terminal only (SPEC item 3.13.5)."""
    enabled = sys.stderr.isatty() and not no_progress and not as_json
    return progress.Progress(sys.stderr, enabled)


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


def local_edits(installed_dir: pathlib.Path, recorded: dict | None) -> list[str]:
    """Files changed or added under an installed skill since its install,
    protected files excluded (audit item 3.4). Empty without hashes."""
    if not recorded or "files" not in recorded or not installed_dir.is_dir():
        return []
    protected = tuple(recorded.get("protected") or ())
    current = state.tree_files(installed_dir)
    recorded_files = recorded["files"]
    edits = []
    for relative in sorted(set(current) | set(recorded_files)):
        if any(fnmatch.fnmatch(relative, pattern) for pattern in protected):
            continue
        if current.get(relative) != recorded_files.get(relative):
            edits.append(relative)
    return edits


def copy_skill(skill: registry.Skill, target_dir: pathlib.Path,
               force: bool = False, ask=None, assume_yes: bool = False,
               transform=None) -> pathlib.Path:
    """Build the new tree beside the target, then swap it in (audit 2.2).

    Protected files keep the local copy (add-only when it is missing;
    a differing one prompts skip or overwrite, SPEC items 6.8, 6.18).
    The new tree is staged next to the destination and renamed into
    place, so an interruption leaves either the old or the new tree,
    never a mix. Files a new version removed are gone with the old tree.
    """
    if ask is None:
        ask = input
    destination = target_dir / skill.name
    target_dir.mkdir(parents=True, exist_ok=True)
    staging = pathlib.Path(tempfile.mkdtemp(dir=target_dir,
                                            prefix=f".{skill.name}.staging-"))
    try:
        staged = staging / skill.name

        def ignore(directory, names):
            skipped = set()
            for name in names:
                relative = _relative(skill.source_dir,
                                     pathlib.Path(directory) / name)
                if any(fnmatch.fnmatch(relative, pattern)
                       for pattern in skill.protected):
                    skipped.add(name)
            return skipped | {".git"}

        shutil.copytree(skill.source_dir, staged, ignore=ignore)
        incoming_paths = _protected_paths(skill.source_dir, skill.source_dir,
                                          skill.protected)
        kept_paths = set(_protected_paths(destination, destination,
                                          skill.protected)) \
            if destination.is_dir() else set()
        for relative in sorted(set(incoming_paths) | kept_paths):
            out = staged / relative
            out.parent.mkdir(parents=True, exist_ok=True)
            incoming = skill.source_dir / relative
            kept = destination / relative
            if relative not in kept_paths:  # add-only (SPEC item 6.8)
                shutil.copy2(incoming, out)
                continue
            if (relative in incoming_paths
                    and kept.read_bytes() != incoming.read_bytes()
                    and prompt_skip_or_overwrite(
                        f"{skill.name}: the incoming {relative} differs from "
                        f"the kept one", force, ask, assume_yes)):
                shutil.copy2(incoming, out)
            else:
                shutil.copy2(kept, out)
        if transform is not None:  # the harness may adjust its staged copy (audit 4.1.4)
            transform(staged)
        previous = None
        if destination.exists() or destination.is_symlink():
            previous = staging / "previous"
            os.rename(destination, previous)
        try:
            os.rename(staged, destination)
        except OSError:
            if previous is not None:
                os.rename(previous, destination)  # put the old tree back
            raise
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return destination / "SKILL.md"


def installed_version(skill_md: pathlib.Path) -> str:
    """The version recorded in an already installed SKILL.md (SPEC item 6.2)."""
    try:
        data = registry.parse_frontmatter(skill_md.read_text(encoding="utf-8"),
                                          origin=str(skill_md))
    except registry.RegistryError:
        return "unknown"
    return str(data["version"])


def _find_recorded(entries: list[dict], name: str, harness: str, scope: str) -> dict | None:
    return next((entry for entry in entries
                 if (entry.get("name"), entry.get("harness"), entry.get("scope"))
                 == (name, harness, scope)), None)


def plan_graph(roots, feeds, no_deps: bool, offline: bool = False,
                refresh: bool = False) -> dependencies.Graph:
    """The roots and their dependencies in draft order (SPEC section 16).

    `--no-deps` plans the roots only (SPEC item 16.6). The caller calls
    `cleanup()` on the graph once the copies are written.
    """
    if no_deps:
        return dependencies.Graph(order=list(roots))
    return dependencies.build(
        roots, lambda skill_id: sources.resolve(feeds, skill_id),
        lambda entry: sources.fetch(entry, feeds, refresh=refresh,
                                    offline=offline))


def required_suffix(graph, skill) -> str:
    """` (required by <name>[, <name>...])` for a dependency line (SPEC item 16.5.5)."""
    names = graph.required_by(skill.id) if graph is not None else []
    return f" (required by {', '.join(names)})" if names else ""


def install_skills(skills, harness: harnesses.Harness, scope: str,
                   force: bool, ask=None, assume_yes: bool = False,
                   graph: dependencies.Graph | None = None) -> int:
    """Draft, confirm, then install or update the skills (SPEC section 6).

    `skills` is the plan in draft order: the dependencies, then the
    selected skill (SPEC item 16.5.3); `graph` says who requires what. A name
    already installed from a different id is refused (audit 2.4.3);
    local edits that an update would overwrite are shown in the draft
    (audit 3.4).
    """
    if ask is None:
        ask = input
    if scope == "global":
        root = harness.global_dir()
    else:
        root = harness.project_dir(pathlib.Path.cwd())
    path = state.state_path()
    recorded_entries = state.load(path)
    rows = []  # (kind, line, skill, existing, edits)
    for skill in skills:
        skill_md = root / skill.name / "SKILL.md"
        where = f"({harness.name}, {scope}) -> {skill_md}"
        name = colorize(skill.name, NAME_COLOR)
        version = colorize(skill.version, VERSION_COLOR)
        recorded = _find_recorded(recorded_entries, skill.name, harness.name, scope)
        if recorded is not None and recorded.get("id", skill.id) != skill.id:
            raise UsageError(f"{skill.name!r} is already installed from "
                             f"{recorded['id']!r} for {harness.name} in "
                             f"{scope} scope; uninstall it first, the name "
                             "cannot hold two ids (audit item 2.4.3)")
        suffix = required_suffix(graph, skill)
        existing = installed_version(skill_md) if skill_md.is_file() else None
        if graph is not None and graph.required.get(skill.id):
            decision = dependencies.decide(skill, graph.required[skill.id],
                                           existing, harness.name, scope)
            if decision.kind == "kept":  # SPEC item 16.4.4
                rows.append(("kept", decision.message, skill, existing, []))
                continue
        if existing is None:
            rows.append(("install", f"would install {name} {version} {where}{suffix}",
                         skill, None, []))
            continue
        if existing == skill.version:  # SPEC items 6.2, 6.13
            rows.append(("uptodate",
                         (f"{name} {version} is already up to date "
                          f"({harness.name}, {scope}){suffix}"), skill, existing, []))
            continue
        installed_colored = colorize(existing, CATEGORY_COLOR)
        rows.append(("update",
                     (f"would update {name} {installed_colored} -> "
                      f"{version} {where}{suffix}"), skill, existing,
                     local_edits(skill_md.parent, recorded)))
    for _kind, line, _skill, _existing, edits in rows:
        print(line)
        if edits:
            print(f"  local edits will be overwritten: {', '.join(edits)}")
    for kind, _line, skill, _existing, _edits in rows:  # adopt an untracked copy
        if kind == "uptodate" and _find_recorded(
                recorded_entries, skill.name, harness.name, scope) is None:
            skill_md = root / skill.name / "SKILL.md"
            state.record_one(skill, harness.name, scope, skill_md,
                             files=state.tree_files(skill_md.parent),
                             commit=skill.commit, path=path)
    actions = [row for row in rows if row[0] not in ("uptodate", "kept")]
    if not actions:  # SPEC item 6.13
        print("nothing to install")
        return 0
    if not confirm("install", len(actions), force or assume_yes, ask):
        print("aborted")
        return 0
    for kind, _line, skill, existing, _edits in actions:
        skill_md = copy_skill(skill, root, force, ask, assume_yes,
                              transform=harness.transform)
        state.record_one(skill, harness.name, scope, skill_md,
                         files=state.tree_files(skill_md.parent),
                         commit=skill.commit, path=path)
        if kind == "update":  # SPEC item 6.4, the 7.2 line shape
            print(f"updated {skill.name} {existing} -> {skill.version} "
                  f"({harness.name}, {scope})")
        else:
            print(f"installed {skill.name} {skill.version} "
                  f"({harness.name}, {scope}) -> {skill_md}")
    written = {skill.id for _kind, _line, skill, _existing, _edits in actions}
    for other, requirement in dependencies.now_unsatisfied(  # SPEC item 16.11
            state.load(path), written, harness.name, scope):
        print(f"warning: {other} requires {requirement}", file=sys.stderr)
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


def prompt_skip_or_overwrite(context: str, force: bool, ask,
                             assume_yes: bool = False) -> bool:
    """[s]kip or [o]verwrite; only an explicit overwrite wipes (SPEC items 6.18, 6.18.1).

    force and end of stdin both keep the file: no unattended run
    ever wipes a protected file. assume_yes (--yes) refuses instead of
    choosing, so an unattended run fails loudly (audit item 4.4.5).
    """
    if force:
        return False
    if assume_yes:
        raise UsageError(f"{context}; --yes will not choose unattended. "
                         "Rerun without --yes, or with -f to keep the local copy")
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
    with state.locked(path):
        entries = state.load(path)
        recorded = _find_recorded(entries, name, harness.name, scope)
        protected = tuple(recorded.get("protected") or ()) if recorded else ()
        removed_id = (recorded or {}).get("id") or f"builtin.{name}"
        for other, requirement in dependencies.dependents(  # SPEC item 16.7
                removed_id, name, entries, harness.name, scope):
            print(f"warning: {other} requires {requirement}", file=sys.stderr)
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


def is_windows() -> bool:
    """True on Windows, where the hook is a PowerShell block (SPEC 13.8)."""
    return os.name == "nt"


def register_script_path() -> pathlib.Path | None:
    """This interpreter's register-python-argcomplete (SPEC items 13.3, 13.12)."""
    name = "register-python-argcomplete" + (".exe" if is_windows() else "")
    beside = pathlib.Path(sys.executable).parent / name
    # No resolve(): a venv python is a symlink into the system install;
    # resolving it would look beside the wrong python.
    if beside.is_file():
        return beside
    found = shutil.which(name)
    return pathlib.Path(found) if found else None


def build_hook_block(register_path: pathlib.Path) -> str:
    """The managed hook block for one register path (SPEC item 13.2)."""
    line = f"eval \"$('{register_path}' phronesis)\""
    return f"{INIT_MARKER_BEGIN}\n{line}\n{INIT_MARKER_END}\n"


def build_powershell_hook_block(register_path: pathlib.Path) -> str:
    """The managed PowerShell hook block (SPEC item 13.11)."""
    line = (f"& '{register_path}' --shell powershell phronesis"
            " | Out-String | Invoke-Expression")
    return f"{INIT_MARKER_BEGIN}\n{line}\n{INIT_MARKER_END}\n"


def _powershell_output(command: str) -> str | None:
    """Run one command in PowerShell with no profile; None when it fails."""
    for shell in ("pwsh", "powershell"):  # SPEC item 13.13
        try:
            done = subprocess.run(
                [shell, "-NoProfile", "-Command", command],
                check=False, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            continue
        if done.returncode == 0 and done.stdout.strip():
            return done.stdout.strip().splitlines()[-1].strip()
    return None


def powershell_profile() -> pathlib.Path | None:
    """The CurrentUserCurrentHost profile path, as PowerShell reports it."""
    answer = _powershell_output("$PROFILE")
    return pathlib.Path(answer) if answer else None


def execution_policy() -> str | None:
    """The CurrentUser execution policy, or None when it cannot be read."""
    return _powershell_output("Get-ExecutionPolicy")


def _init_windows(profile: pathlib.Path | None, dry_run: bool) -> int:
    """Register the PowerShell hook in the profile (SPEC items 13.11 to 13.16)."""
    register = register_script_path()
    if register is None:  # SPEC item 13.12
        print(f"phronesis: register-python-argcomplete.exe not found next to "
              f"python ({sys.executable}) nor on PATH; reinstall phronesis "
              f"(argcomplete is a declared dependency)", file=sys.stderr)
        return EXIT_NO_REGISTER
    if profile is None:
        profile = powershell_profile()  # SPEC item 13.13
    if profile is None:
        print("phronesis: could not ask PowerShell for $PROFILE (neither "
              "pwsh nor powershell answered); pass --profile <path>",
              file=sys.stderr)
        return EXIT_NO_REGISTER
    existing = profile.read_text(encoding="utf-8") if profile.exists() else ""
    if INIT_MARKER_BEGIN in existing:  # SPEC item 13.15 (13.5)
        print(f"already enabled: {INIT_MARKER_BEGIN} found in {profile}")
        return 0
    block = build_powershell_hook_block(register)
    if dry_run:  # SPEC item 13.15 (13.7)
        print(block, end="")
        print(f"dry run: would append the block to {profile}")
        return 0
    content = existing
    if content and not content.endswith("\n"):
        content += "\n"  # never glue the marker onto a line
    if content.strip():
        content += "\n"  # blank line before the block (SPEC item 13.4)
    profile.parent.mkdir(parents=True, exist_ok=True)  # SPEC item 13.13
    profile.write_text(content + block, encoding="utf-8")
    print(f"registered tab completion for phronesis in {profile}")
    print("activate it now with: . $PROFILE   (or open a new PowerShell window)")
    if execution_policy() == "Restricted":  # SPEC item 13.14
        print("phronesis: the execution policy is Restricted, so the profile "
              "will not load; to allow it run: Set-ExecutionPolicy -Scope "
              "CurrentUser RemoteSigned")
    return 0


def init_shell_completion(bashrc: pathlib.Path | None, dry_run: bool,
                          profile: pathlib.Path | None = None) -> int:
    """Register the argcomplete hook in the shell (SPEC section 13)."""
    if is_windows():  # SPEC item 13.8
        if bashrc is not None:  # SPEC item 13.16
            print("phronesis: --bashrc is for bash/zsh; on Windows use "
                  "--profile", file=sys.stderr)
            return 2
        return _init_windows(profile, dry_run)
    if profile is not None:  # SPEC item 13.16
        print("phronesis: --profile is for Windows; on this system use "
              "--bashrc", file=sys.stderr)
        return 2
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


def resolve_tracked(feeds: list[sources.Feed], entry: dict) -> sources.Entry | None:
    """The feed entry a tracked installation came from: by id, then by name (audit 2.4.2)."""
    row = sources.migrated_row(entry)  # retired ids and sources, in memory (7.3.4)
    origin = row.get("source", "builtin")  # legacy rows are builtin
    if row.get("id"):
        found = sources.resolve(feeds, row["id"], source=origin)
        if found is not None:
            return found
    return sources.resolve(feeds, row["name"], source=origin)


@dataclasses.dataclass
class PlanRow:
    """One line of an update draft: an entry to update, reinstall, or add (SPEC item 7.1)."""

    kind: str  # update, reinstall, or install (a new dependency)
    entry: dict
    skill: registry.Skill
    root: pathlib.Path
    required_by: list[str] = dataclasses.field(default_factory=list)


def _plan_dependencies(rows: list[PlanRow], all_entries: list[dict],
                       feeds: list[sources.Feed], offline: bool,
                       notes: list[str]) -> tuple[list[PlanRow], list[dependencies.Graph]]:
    """Add the dependencies of each group's new versions, before their dependents (SPEC items 16.8.1, 16.8.2)."""
    groups: dict[tuple[str, str], list[PlanRow]] = {}
    for row in rows:
        groups.setdefault((row.entry["harness"], row.entry["scope"]), []).append(row)
    planned: list[PlanRow] = []
    graphs: list[dependencies.Graph] = []
    for (harness_name, scope), group in groups.items():
        graph = plan_graph([row.skill for row in group], feeds, False, offline,
                           refresh=not offline)
        graphs.append(graph)
        by_id = {row.skill.id: row for row in group}
        root = group[0].root
        live = {row.entry["name"]: row.skill.dependencies for row in group}
        drafts: dict[str, PlanRow | None] = {}  # None: stays as installed
        version_of: dict[str, str | None] = {}  # the id's version after the plan
        for skill in graph.order:
            suffix = required_suffix(graph, skill)
            names = graph.required_by(skill.id)
            if skill.id in by_id:
                by_id[skill.id].required_by = names
                drafts[skill.id] = by_id[skill.id]
                version_of[skill.id] = skill.version
                continue
            skill_md = root / skill.name / "SKILL.md"
            existing = installed_version(skill_md) if skill_md.is_file() else None
            decision = dependencies.decide(skill, graph.required[skill.id],
                                           existing, harness_name, scope)
            if decision.kind in ("kept", "uptodate"):  # SPEC items 16.4.2, 16.4.4
                if decision.kind == "kept":
                    notes.append(decision.message)
                else:
                    notes.append(f"{skill.name} {existing} is already up to date "
                                 f"({harness_name}, {scope}){suffix}")
                drafts[skill.id] = None
                version_of[skill.id] = existing
                continue
            recorded = _find_recorded(all_entries, skill.name, harness_name, scope)
            entry = dict(recorded) if recorded else {
                "name": skill.name, "harness": harness_name, "scope": scope}
            entry["path"] = str(skill_md)
            entry["version"] = existing
            drafts[skill.id] = PlanRow(decision.kind, entry, skill, root, names)
            version_of[skill.id] = skill.version
            live[skill.name] = skill.dependencies
        # SPEC item 16.8.2: hold back a version that would break another
        # installed skill's recorded requirement, and whatever a hold-back
        # leaves unsatisfied, until the plan is stable.
        changed = True
        while changed:
            changed = False
            for skill_id, row in drafts.items():
                if row is None:
                    continue
                hit = dependencies.breaking(
                    skill_id, row.skill.version, row.skill.name,
                    all_entries, harness_name, scope, live)
                if hit is not None:
                    notes.append(f"held back {row.skill.name} {row.skill.version} "
                                 f"({harness_name}, {scope}): "
                                 f"{hit[0]} requires {hit[1]}")
                else:
                    broken = dependencies.unmet(row.skill, version_of)
                    if broken is None:
                        continue
                    notes.append(f"held back {row.skill.name} {row.skill.version} "
                                 f"({harness_name}, {scope}): requires {broken}")
                live.pop(row.skill.name, None)  # the installed version's requirements apply
                drafts[skill_id] = None
                version_of[skill_id] = row.entry.get("version")
                changed = True
        for skill in graph.order:
            row = drafts.get(skill.id)
            if row is not None:
                planned.append(row)
    return planned, graphs


def _fetch_for_update(entry: dict, feeds, offline: bool,
                      bar: progress.Progress, updates: list) -> None:
    """Fetch the live copy of one tracked skill into `updates`, or say why not."""
    resolved = resolve_tracked(feeds, entry)
    if resolved is None:
        bar.clear()
        print(f"phronesis: skill {entry['name']!r} is in no registered "
              f"source anymore; kept as is", file=sys.stderr)
        return
    if entry.get("id") and resolved.id != entry["id"]:
        bar.clear()
        print(f"phronesis: {entry['name']!r} moved from id "
              f"{entry['id']!r} to {resolved.id!r} in its source",
              file=sys.stderr)
    try:
        skill, temp = sources.fetch(resolved, feeds, refresh=not offline,
                                    offline=offline, progress=bar)
    except sources.SourcesError as error:
        bar.clear()
        print(f"phronesis: {error}", file=sys.stderr)
        return
    # path is <skills root>/<name>/SKILL.md: the root is two levels up
    root = pathlib.Path(entry["path"]).parent.parent
    updates.append((entry, skill, root, temp))


def update_all(force: bool, ask=None, name: str | None = None, *,
               offline: bool = False, assume_yes: bool = False,
               no_deps: bool = False,
               bar: progress.Progress = NO_PROGRESS) -> int:
    """Draft, confirm, then update installed skills (SPEC section 7).

    With a skill word the update covers only the entries named after
    it; a word with no tracked entry exits 2. Each updated skill is
    recorded as soon as it lands, so an interruption keeps the rest.
    Unless `no_deps`, new or unsatisfied dependencies are planned first
    and an entry that would break another skill's requirement is held
    back (SPEC section 16).
    """
    if ask is None:
        ask = input
    path = state.state_path()
    all_entries = state.load(path)
    entries = all_entries
    if name is not None:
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
    feeds = sources.load_feeds(refresh=not offline, offline=offline,  # 14.5
                               progress=bar)
    updates = []  # (state entry, fetched skill, root, temp dir or None)
    graphs: list[dependencies.Graph] = []
    try:
        bar.start("fetching skills", len(entries))
        try:
            for entry in entries:
                _fetch_for_update(entry, feeds, offline, bar, updates)
                bar.advance(entry["name"])
        finally:
            bar.finish()
        up_to_date = [entry for entry, skill, _root, _temp in updates
                      if entry["version"] == skill.version
                      and pathlib.Path(entry["path"]).is_file()]  # 7.9
        updates = [row for row in updates if row[0] not in up_to_date]
        rows = [PlanRow("update" if pathlib.Path(entry["path"]).is_file()
                        else "reinstall", entry, skill, root)
                for entry, skill, root, _temp in updates]
        notes: list[str] = []
        if not no_deps:
            live = {row.entry["name"]: row.skill.dependencies for row in rows}
            allowed = []
            for row in rows:  # SPEC item 16.8.2
                hit = dependencies.breaking(
                    row.skill.id, row.skill.version, row.entry["name"],
                    all_entries, row.entry["harness"], row.entry["scope"], live)
                if hit is None:
                    allowed.append(row)
                else:
                    notes.append(
                        f"held back {row.skill.name} {row.skill.version} "
                        f"({row.entry['harness']}, {row.entry['scope']}): "
                        f"{hit[0]} requires {hit[1]}")
            rows, graphs = _plan_dependencies(allowed, all_entries, feeds,
                                              offline, notes)
        for entry in up_to_date:
            print(f"{entry['name']} {entry['version']} is already up to date "
                  f"({entry['harness']}, {entry['scope']})")
        for note in notes:
            print(note)
        if not rows:
            print("nothing to update")
            return 0
        for row in rows:
            name_text = colorize(row.skill.name, NAME_COLOR)
            new = colorize(row.skill.version, VERSION_COLOR)
            where = f"({row.entry['harness']}, {row.entry['scope']})"
            suffix = (f" (required by {', '.join(row.required_by)})"
                      if row.required_by else "")
            if row.kind == "install":
                print(f"would install {name_text} {new} {where} -> "
                      f"{row.entry['path']}{suffix}")
            elif row.kind == "update":
                old = colorize(row.entry["version"], CATEGORY_COLOR)
                edits = local_edits(pathlib.Path(row.entry["path"]).parent,
                                    row.entry)
                print(f"would update {name_text} {old} -> {new} {where}{suffix}")
                if edits:
                    print(f"  local edits will be overwritten: {', '.join(edits)}")
            else:
                print(f"would reinstall {name_text} {new} {where}{suffix}")
        if not confirm("update", len(rows), force or assume_yes, ask):
            print("aborted")
            return 0
        written: dict[tuple[str, str], set[str]] = {}
        for row in rows:
            entry, skill = row.entry, row.skill
            target = harnesses.HARNESS_REGISTRY.get(entry["harness"])
            skill_md = copy_skill(skill, row.root, force, ask, assume_yes,
                                  transform=target.transform if target else None)
            state.record_one(skill, entry["harness"], entry["scope"], skill_md,
                             files=state.tree_files(skill_md.parent),
                             commit=skill.commit, path=path)
            written.setdefault((entry["harness"], entry["scope"]),
                               set()).add(skill.id)
            if row.kind == "install":
                print(f"installed {skill.name} {skill.version} "
                      f"({entry['harness']}, {entry['scope']}) -> {skill_md}")
            else:
                print(f"updated {skill.name} {entry['version']} -> {skill.version} "
                      f"({entry['harness']}, {entry['scope']})")
        for (harness_name, scope), ids in written.items():
            for other, requirement in dependencies.now_unsatisfied(  # SPEC item 16.11
                    state.load(path), ids, harness_name, scope):
                print(f"warning: {other} requires {requirement}", file=sys.stderr)
    finally:
        for graph in graphs:
            graph.cleanup()
        for _entry, _skill, _root, temp in updates:
            if temp is not None:
                temp.cleanup()
    return 0


def outdated_skills(offline: bool, as_json: bool, word: str | None = None,
                    bar: progress.Progress = NO_PROGRESS) -> int:
    """Each installation against its origin, without installing (audit 4.4.2).

    A word (name or id) limits the rows to that skill; one that matches
    no installation exits 2 before anything is fetched (SPEC item 15.9.1.2).
    """
    entries = state.load(state.state_path())
    if word is not None:
        tracked = [entry for entry in entries
                   if word in (entry["name"], entry.get("id"))]
        if not tracked:
            names = sorted({entry["name"] for entry in entries}
                           | {entry["id"] for entry in entries if entry.get("id")})
            matches = _close_matches(word, names)
            hint = (f"; did you mean: {', '.join(matches)}"
                    if matches else "")
            raise UsageError(f"no tracked installation named {word!r}{hint}")
        entries = tracked
    if not entries:
        print("nothing installed")
        return 0
    feeds = sources.load_feeds(refresh=not offline, offline=offline,
                               progress=bar)
    rows = []
    bar.start("fetching skills", len(entries))
    try:
        for entry in entries:
            rows.append(_outdated_row(entry, feeds, offline, bar))
            bar.advance(entry["name"])
    finally:
        bar.finish()
    if as_json:
        print(json.dumps(rows, indent=2))
        return 0
    for row in rows:
        print(f"{row['status']:10} {row['name']} {row['installed']} -> "
              f"{row['latest'] or '-'} ({row['harness']}, {row['scope']})")
    return 0


def _outdated_row(entry: dict, feeds, offline: bool,
                  bar: progress.Progress) -> dict:
    """One installation against its origin."""
    row = {"name": entry["name"], "id": entry.get("id", entry["name"]),
           "harness": entry["harness"], "scope": entry["scope"],
           "installed": entry["version"], "latest": None}
    resolved = resolve_tracked(feeds, entry)
    if resolved is None:
        row["status"] = "no source"
        return row
    try:
        skill, temp = sources.fetch(resolved, feeds, refresh=not offline,
                                    offline=offline, progress=bar)
    except sources.SourcesError as error:
        row["status"] = f"error: {error}"
        return row
    try:
        row["latest"] = skill.version
    finally:
        if temp is not None:
            temp.cleanup()
    row["status"] = "current" if skill.version == entry["version"] else "outdated"
    return row


def verify_installed(as_json: bool) -> int:
    """Check each tracked install against the hashes recorded at install (audit 3.1.3)."""
    entries = state.load(state.state_path())
    rows = []
    for entry in entries:
        skill_md = pathlib.Path(entry["path"])
        if not skill_md.is_file():
            status, detail = "missing", []
        elif "files" not in entry:
            status, detail = "unverified", []  # a schema 1 entry: run update
        else:
            detail = local_edits(skill_md.parent, entry)
            status = "modified" if detail else "ok"
        rows.append({"name": entry["name"], "id": entry.get("id", entry["name"]),
                     "version": entry["version"], "harness": entry["harness"],
                     "scope": entry["scope"], "path": entry["path"],
                     "status": status, "changed": detail})
    if as_json:
        print(json.dumps(rows, indent=2))
    elif not rows:
        print("nothing installed")
    for row in rows if not as_json else []:
        print(f"{row['status']:10} {row['name']} {row['version']} "
              f"({row['harness']}, {row['scope']}) -> {row['path']}")
        for relative in row["changed"]:
            print(f"  changed {relative}")
    problems = [row for row in rows if row["status"] in ("missing", "modified")]
    return EXIT_PROBLEMS if problems else 0


def export_lock(file: str) -> int:
    """Write the installed set to a lock file, or stdout with '-' (audit 3.1.5)."""
    rows = []
    for entry in state.load(state.state_path()):
        row = {key: entry[key] for key in ("name", "id", "version", "source",
                                           "harness", "scope", "content_sha256",
                                           "resolved_commit") if key in entry}
        rows.append(row)
    text = json.dumps({"kind": "phronesis-lock", "schema": state.SCHEMA,
                       "skills": rows}, indent=2) + "\n"
    if file == "-":
        print(text, end="")
    else:
        state.atomic_write(pathlib.Path(file), text)
        print(f"exported {len(rows)} installation(s) -> {file}")
    return 0


def import_lock(file: str, force: bool, ask=None, assume_yes: bool = False,
                offline: bool = False,
                bar: progress.Progress = NO_PROGRESS) -> int:
    """Install the set a lock file records, refusing any commit that moved (audit 4.4.4)."""
    path = pathlib.Path(file)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as error:
        raise UsageError(f"cannot read the lock file {file!r}: {error}") from error
    if not isinstance(data, dict) or data.get("kind") != "phronesis-lock" \
            or not isinstance(data.get("skills"), list):
        raise UsageError(f"{file!r} is not a phronesis lock file")
    feeds = sources.load_feeds(refresh=not offline, offline=offline,
                               progress=bar)
    bar.start("fetching skills", len(data["skills"]))
    try:
        status = _import_rows(data["skills"], file, feeds, force, ask,
                              assume_yes, offline, bar)
    finally:
        bar.finish()
    imported = {(sources.migrated_row(raw).get("id"),
                 raw.get("harness", harnesses.FALLBACK_HARNESS),
                 raw.get("scope", "global")) for raw in data["skills"]}
    recorded = state.load(state.state_path())
    keys = {(e.get("name"), e.get("harness"), e.get("scope")) for e in recorded
            if (e.get("id"), e.get("harness"), e.get("scope")) in imported}
    for other, requirement in dependencies.unsatisfied(recorded, keys):  # SPEC item 16.9
        print(f"warning: {other} requires {requirement}", file=sys.stderr)
    return status


def _import_rows(rows: list, file: str, feeds, force: bool, ask,
                 assume_yes: bool, offline: bool, bar: progress.Progress) -> int:
    """Install each lock row, refusing any commit that moved; the worst status."""
    status = 0
    for raw in rows:
        if not isinstance(raw, dict) or not isinstance(raw.get("id"), str):
            raise UsageError(f"{file!r}: every row needs an 'id'")
        row = sources.migrated_row(raw)  # a lock file from before the move (14.12.3)
        entry = sources.resolve(feeds, row["id"], source=row.get("source"))
        if entry is None:
            raise UsageError(f"{row['id']!r} is in no registered source "
                             f"{row.get('source')!r}; add the source first")
        skill, temp = sources.fetch(entry, feeds, offline=offline, progress=bar)
        bar.advance(entry.name)
        bar.clear()  # the install prints and may prompt
        try:
            pinned = row.get("resolved_commit")
            if pinned is not None and skill.commit != pinned:
                raise UsageError(f"{row['id']!r} resolves to commit "
                                 f"{skill.commit}, the lock file pins {pinned}")
            harness = harnesses.lookup(row.get("harness", harnesses.FALLBACK_HARNESS))
            status = max(status, install_skills([skill], harness,
                                                row.get("scope", "global"),
                                                force, ask, assume_yes))
        finally:
            if temp is not None:
                temp.cleanup()
    return status


def with_cached_dependencies(entries) -> list[sources.Entry]:
    """Entries with `dependencies` read from the disk cache, never the network (SPEC item 3.3.7)."""
    return [entry if entry.dependencies is not None
            else dataclasses.replace(entry, dependencies=sources.cached_dependencies(entry))
            for entry in entries]


def also_installs(entry: sources.Entry, feeds: list[sources.Feed]) -> list[str]:
    """Every id an install of the entry would add, from what is known offline (SPEC item 3.6)."""
    def lookup(skill_id: str):
        found = sources.resolve(feeds, skill_id)
        if found is None:
            return None
        return found.id, sources.cached_dependencies(found)

    own = sources.cached_dependencies(entry)
    return [skill_id for skill_id in dependencies.closure(own or (), lookup)
            if skill_id != entry.id]


def installed_lines(entry: sources.Entry) -> list[str]:
    """The `installed:` lines of `show` (SPEC item 3.6.1)."""
    lines = []
    for row in state.load(state.state_path()):
        if row["id"] != entry.id if "id" in row else row["name"] != entry.name:
            continue
        update = " - update available" if entry.version not in ("-", row["version"]) else ""
        lines.append(f"installed: {row['version']} ({row['harness']}, "
                     f"{row['scope']}){update}")
    return lines or ["installed: no"]


def show_skills(skills, *, requires_line: bool = False) -> None:
    """The version line and table for skills (SPEC items 3.3.1 to 3.3.7).

    `requires_line` (the `show` verb) keeps the wrapped `requires:` line
    of full requirement strings under the row (SPEC items 3.3.6, 3.6).
    """
    print(format_list(f"Phronesis Version: {version()}", list(skills),
                      requires_line=requires_line))


def search_skills(pattern: str | None, offline: bool = False,
                  as_json: bool = False,
                  bar: progress.Progress = NO_PROGRESS) -> int:
    """Regex search over every registered source (SPEC item 3.4)."""
    matcher = None
    if pattern:
        try:
            matcher = re.compile(pattern, re.IGNORECASE)
        except re.error as error:
            raise UsageError(f"invalid regex {pattern!r}: {error}") from error
    matches = []
    for entry in sorted(with_cached_dependencies(feed_entries(offline, bar)),
                        key=lambda e: e.name):
        if matcher is None or matcher.search(
                f"{entry.name} {entry.id} {entry.description} {entry.category}"):
            matches.append(entry)
    if as_json:
        print(json.dumps([entry_row(entry) for entry in matches], indent=2))
        return 0
    if not matches:
        print("no match")
        return 0
    show_skills(matches)
    return 0


def entry_row(entry: sources.Entry) -> dict:
    """One catalog entry as a JSON-ready row."""
    return {"name": entry.name, "id": entry.id, "version": entry.version,
            "category": entry.category, "description": entry.description,
            "source": entry.source,
            "dependencies": None if entry.dependencies is None
            else list(entry.dependencies)}


@dataclasses.dataclass
class InstalledRow:
    """One installation row for `phronesis list` (SPEC items 3.9, 6.16)."""

    name: str
    id: str
    version: str
    category: str
    source: str
    skill_dir: pathlib.Path
    harness: str = ""
    dependencies: tuple[str, ...] | str | None = ()  # None: unknown, "?": unparseable (3.3.7)
    installs: list[tuple[str, str, pathlib.Path]] = dataclasses.field(
        default_factory=list)  # (harness, version, path), set by grouped_rows

    def install_lines(self, width: int) -> list[str]:
        """One line per install, harness and version inline, cut to the width."""
        return [DESCRIPTION_INDENT + fit_install_line(
                    f"{harness} {version} {path}", width)
                for harness, version, path in self.installs]


def merged(values) -> str:
    """The one value all installs share, else 'mixed' (list shows one row per skill)."""
    unique = sorted(set(values))
    return unique[0] if len(unique) == 1 else "mixed"


def merged_dependencies(values):
    """The shared dependencies of one skill's installs: an unknown wins, else the ordered union."""
    values = list(values)
    for unknown in (None, "?"):
        if unknown in values:
            return unknown
    union: list[str] = []
    for value in values:
        union.extend(text for text in value if text not in union)
    return tuple(union)


def merged_id(members) -> str:
    """The one id all installs share, else the bare name (SPEC item 6.17.1).

    Installs of one name can disagree (a tracked `builtin.memory` and an
    untracked `memory`); the row must still say which skill it is, and
    `mixed` would not.
    """
    ids = {member.id for member in members}
    return ids.pop() if len(ids) == 1 else members[0].name


def grouped_rows(rows: list[InstalledRow]) -> list[InstalledRow]:
    """One row per skill name; each install's harness and version go on its own line."""
    groups: dict[str, list[InstalledRow]] = {}
    for row in rows:
        groups.setdefault(row.name, []).append(row)
    result = []
    for name, members in groups.items():
        result.append(InstalledRow(
            name=name,
            id=merged_id(members),
            version=merged(m.version for m in members),
            category=merged(m.category for m in members),
            source=merged(m.source for m in members),
            skill_dir=members[0].skill_dir,
            dependencies=merged_dependencies(m.dependencies for m in members),
            installs=[(m.harness or "-", m.version, m.skill_dir) for m in members]))
    return result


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
    return InstalledRow(harness=entry.get("harness", ""), name=entry["name"],
                        id=entry.get("id") or (catalog_entry.id
                                               if catalog_entry is not None
                                               else entry["name"]),
                        version=entry["version"],
                        category=category,
                        source=entry.get("source", "builtin")
                        if catalog_entry is not None else "unknown",
                        dependencies=tuple(entry.get("dependencies") or ()),
                        skill_dir=skill_dir)


def lenient_dependencies(data: dict) -> tuple[str, ...] | str:
    """The dependencies of a leniently read front matter, or "?" (SPEC item 3.3.7)."""
    try:
        return dependencies.validate(data.get("dependencies"), str(data.get("name")))
    except dependencies.InvalidDependency:
        return "?"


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
                rows.append(InstalledRow(harness=harness.name, name=item.name,
                                         id=item.name,
                                         version=str(data.get("version")
                                                     or "unknown"),
                                         category=str(data.get("category")
                                                      or "-"),
                                         dependencies=lenient_dependencies(data),
                                         source="untracked", skill_dir=item))
    return rows


def row_dependencies(row: InstalledRow) -> list[str] | None:
    """The JSON `dependencies` of a list row: a list, or null when unknown (SPEC item 15.12)."""
    return list(row.dependencies) if isinstance(row.dependencies, tuple) else None


def list_installed(offline: bool = False, as_json: bool = False,
                   bar: progress.Progress = NO_PROGRESS) -> int:
    """Every installation, tracked or not (SPEC items 6.16 to 6.17)."""
    loaded_feeds = sources.load_feeds(offline=offline, progress=bar)
    feed_by_name = {(feed.name, item.name): item
                    for feed in loaded_feeds for item in feed.entries}
    rows = [tracked_row(entry, feed_by_name)
            for entry in state.load(state.state_path())]
    rows.extend(untracked_rows())
    rows.sort(key=lambda row: (row.name, str(row.skill_dir)))
    if as_json:
        print(json.dumps([{"name": row.name, "id": row.id, "version": row.version,
                           "category": row.category, "source": row.source,
                           "dependencies": row_dependencies(row),
                           "path": str(row.skill_dir)} for row in rows], indent=2))
        return 0
    if not rows:
        print("nothing installed")
        return 0
    print(format_list(f"Phronesis Version: {version()}", grouped_rows(rows)))
    return 0


# --- source verbs (SPEC section 14)


def editor_command(path: pathlib.Path) -> list[str]:
    """The editor plus the file path: $VISUAL, $EDITOR, else vi (SPEC item 14.8)."""
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR") \
        or FALLBACK_EDITOR
    return [*shlex.split(editor), str(path)]


def _is_placeholder(path: pathlib.Path) -> bool:
    """True when the sources file is the empty placeholder of SPEC item 14.8."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("sources") == []


def edit_source_file() -> int:
    """Create or bootstrap the sources file, then open it (SPEC item 14.8)."""
    path = sources.sources_path()
    if not path.is_file() or _is_placeholder(path):
        # a missing file, or the 0.9.x "{"sources": []}" placeholder:
        # both materialize the default (SPEC items 14.1, 14.8)
        state.atomic_write(path, json.dumps({"sources": sources.DEFAULT_SOURCES},
                                            indent=2) + "\n")
        names = ", ".join(row["name"] for row in sources.DEFAULT_SOURCES)
        print(f"bootstrapped {path} with the default sources ({names});")
        print(f"a source row: {SOURCES_SHAPE}")
    command = editor_command(path)
    try:
        completed = subprocess.run(command, check=False)
    except OSError as error:  # an editor that cannot launch exits 2 (14.8)
        raise UsageError(f"editor {command[0]!r} cannot launch: {error}") \
            from error
    return completed.returncode


def source_list(as_json: bool) -> int:
    """Each registered source with its ref and cache age (audit 2.1)."""
    rows = []
    for row in sources.registered():
        age = sources.cache_age(row["ref"])
        rows.append({"name": row["name"], "ref": row["ref"],
                     "cache_age_seconds": None if age is None else int(age)})
    if as_json:
        print(json.dumps(rows, indent=2))
        return 0
    for row in rows:
        age = "-" if row["cache_age_seconds"] is None \
            else f"cached {row['cache_age_seconds']}s ago"
        print(f"{row['name']} {row['ref']} ({age})")
    return 0


def source_update(bar: progress.Progress = NO_PROGRESS) -> int:
    """Re-read every registered feed from its origin (audit 2.1.5)."""
    registered_count = len(sources.registered())
    feeds = sources.load_feeds(refresh=True, progress=bar)
    print(f"refreshed {len(feeds)} of {registered_count} source(s)")
    return 0


def show_usage() -> None:
    """The apt-style usage block for the bare call (SPEC item 3.10)."""
    print(f"phronesis {version()} ({len(feed_entries())} skills)")
    print("Usage: phronesis [options] <verb> [<args>]")
    print()
    print("phronesis is a package manager for agent skills: SKILL.md "
          "instruction")
    print("packages bundled in this install and installed into agent "
          "harnesses")
    print("such as Vibe or Claude Code; a per-machine state file drives updates.")
    print()
    print("Most used verbs:")
    for name, summary in USAGE_VERBS:
        print(f"  {name} - {summary}")
    print()
    print("See 'phronesis <verb> --help' about a verb's arguments.")
    print("Tab completion: run 'phronesis --init' once.")


def dispatch(parsed: argparse.Namespace) -> int:
    """Handle the parsed arguments (SPEC items 3.1, 3.8, sections 6, 7, 13)."""
    if parsed.update:  # SPEC item 3.12
        if (parsed.verb is not None or parsed.version or parsed.init
                or parsed.bashrc is not None or parsed.profile is not None):
            raise UsageError(UPDATE_USAGE)
        return self_update.run(parsed.dry_run)
    if parsed.version:
        print(f"phronesis {version()}")
        return 0
    if parsed.dry_run and not parsed.init:  # SPEC item 3.12.6
        raise UsageError("usage: phronesis --init [--bashrc <path> | "
                         "--profile <path>] [--dry-run] | " + UPDATE_USAGE[7:])
    if ((parsed.bashrc is not None or parsed.profile is not None)
            and not parsed.init):
        raise UsageError("usage: phronesis --init [--bashrc <path> | "
                         "--profile <path>] [--dry-run]")
    if parsed.init:  # SPEC item 13.9
        return init_shell_completion(parsed.bashrc, parsed.dry_run,
                                     parsed.profile)
    verb = parsed.verb
    if verb is None:  # the apt-style usage block (SPEC item 3.10)
        show_usage()
        return 0
    if verb in MIGRATING_VERBS:
        _migrate_installed()  # SPEC item 14.12.2
    offline = bool(getattr(parsed, "offline", False))
    as_json = bool(getattr(parsed, "json", False))
    bar = make_progress(bool(getattr(parsed, "no_progress", False)), as_json)
    if verb == "catalog":  # SPEC item 3.1.1
        entries = with_cached_dependencies(feed_entries(offline, bar))
        if as_json:
            print(json.dumps([entry_row(entry) for entry in entries], indent=2))
        else:
            show_skills(entries)
        return 0
    if verb == "search":
        return search_skills(parsed.pattern, offline, as_json, bar)
    if verb == "show":
        feeds = sources.load_feeds(offline=offline, progress=bar)
        entry = resolve_entry(parsed.skill, feeds)
        show_skills(with_cached_dependencies([entry]), requires_line=True)
        print()
        print("\n".join(installed_lines(entry)))  # SPEC item 3.6.1
        added = also_installs(entry, feeds)
        if added:  # SPEC item 3.6
            print(f"also installs: {', '.join(added)} (skip with --no-deps)")
        print(f"install: phronesis install {entry.id}")
        return 0
    if verb == "install":
        feeds = sources.load_feeds(offline=offline, progress=bar)
        entry = resolve_entry(parsed.skill, feeds, parsed.source)
        targets = harnesses.targets(parsed.harness) if parsed.harness \
            else harnesses.default_targets()
        scope = "project" if parsed.project else "global"
        bar.start("fetching skills", 1)
        try:
            skill, temp = sources.fetch(entry, feeds, offline=offline,
                                        progress=bar)
            bar.advance(entry.name)
        finally:
            bar.finish()
        graph = None
        try:
            graph = plan_graph([skill], feeds, parsed.no_deps, offline)
            status = 0
            for harness in targets:
                status = max(status, install_skills(graph.order, harness, scope,
                                                    parsed.force,
                                                    assume_yes=parsed.yes,
                                                    graph=graph))
            return status
        finally:
            if graph is not None:
                graph.cleanup()
            if temp is not None:
                temp.cleanup()
    if verb == "uninstall":
        harness = harnesses.lookup(parsed.harness or harnesses.default_name())
        scope = "project" if parsed.project else "global"
        return uninstall_skill(parsed.skill, harness, scope)
    if verb == "update":
        return update_all(parsed.force, name=parsed.skill, offline=offline,
                          assume_yes=parsed.yes, no_deps=parsed.no_deps,
                          bar=bar)
    if verb == "list":
        return list_installed(offline, as_json, bar)
    if verb == "verify":
        return verify_installed(as_json)
    if verb == "outdated":
        return outdated_skills(offline, as_json, parsed.skill, bar)
    if verb == "export":
        return export_lock(parsed.file)
    if verb == "import":
        return import_lock(parsed.file, parsed.force, assume_yes=parsed.yes,
                           offline=offline, bar=bar)
    if verb == "source":  # SPEC item 3.1.2
        if parsed.source_verb == "edit":  # SPEC item 14.8: the shipped piece
            return edit_source_file()
        if parsed.source_verb == "add":  # SPEC item 14.6
            name = sources.add_source(parsed.ref)
            print(f"added source {name} -> {parsed.ref}")
            return 0
        if parsed.source_verb == "list":
            return source_list(as_json)
        if parsed.source_verb == "update":
            return source_update(bar)
        if parsed.source_verb == "remove":
            sources.remove_source(parsed.name)
            print(f"removed source {parsed.name}; installed skills stay")
            return 0
        raise UsageError("a `source` sub-command is required: add, list, "
                         "update, remove, or edit")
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
            sources.SourcesError, dependencies.DependencyError) as error:
        print(f"phronesis: {error}", file=sys.stderr)
        return 2
