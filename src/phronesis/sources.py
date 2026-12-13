"""Source feeds: registration, reading, caching, and skill fetching (SPEC 14).

One pipeline for every verb: sources.json names the registered
feeds (missing or empty means the builtin default), each feed
lists skills with ids and an install spec, and catalog entries
resolve through it - builtin included (SPEC item 14.1).

Remote feeds and fetched artifacts are cached under the config home
(SPEC item 14.3). Read-only verbs use a cache younger than FEED_TTL
seconds; `source update` and `update` refresh from the origins; and
`--offline` never touches the network (audit item 2.1).
"""
from __future__ import annotations

import contextlib
import dataclasses
import fnmatch
import hashlib
import json
import os
import pathlib
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

from phronesis import dependencies, registry, state
from phronesis import progress as progress_module

BUILTIN_REF = "builtin://"
PHRONESIS_FEED = "phronesis_feed.json"  # the conventional feed name (14.2)
GIT_DIR_NAME = ".git"
ROLLER_TAGS = ("latest", "stable")      # default ref order (14.2.2.3)
PHRONESIS_NAME = "phronesis"      # the default phronesis-skills source (SPEC 14.1.3)
PHRONESIS_SKILLS_REF = "https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git"
# Missing or empty sources.json: builtin plus phronesis-skills (SPEC 14.1.1, 14.1.3).
DEFAULT_SOURCES = [{"name": "builtin", "ref": BUILTIN_REF},
                   {"name": PHRONESIS_NAME, "ref": PHRONESIS_SKILLS_REF}]
# Names that belong to one ref only (SPEC item 14.6).
RESERVED_NAMES = {"builtin": BUILTIN_REF, PHRONESIS_NAME: PHRONESIS_SKILLS_REF}
SOURCES_NAME = "sources.json"
INSTALL_TYPES = ("local", "archive", "git")
SHA256_HEX = set("0123456789abcdef")
DOWNLOAD_TIMEOUT = 20                    # seconds per network read (audit 2.6.3)
MAX_DOWNLOAD_BYTES = 200 * 1024 * 1024   # a byte cap per download (audit 2.6.2)
MAX_ARCHIVE_MEMBERS = 10_000             # file-count cap per archive (audit 2.6.2)
MAX_EXTRACTED_BYTES = 500 * 1024 * 1024  # extracted-size cap per archive (2.6.2)
FEED_TTL_SECONDS = 24 * 60 * 60          # cache age before a feed is re-read (2.1)
LOCAL_GIT_ENV = "PHRONESIS_ALLOW_LOCAL_GIT"  # opt in to file:// and path git URLs (3.2.4)
GIT_PROTOCOLS = ("-c", "protocol.allow=never", "-c", "protocol.https.allow=always")


# Retired sources and moved ids (SPEC item 14.12). Each entry stays for at
# least two minor releases; removing one is a CHANGELOG entry.
RETIRED_REFS: dict[str, str] = {}
RETIRED_SOURCES: dict[str, str] = {}
MOVED_IDS: dict[str, str] = {
    "builtin.code-architect": "phronesis.code-architect",
    "builtin.code-developer": "phronesis.code-developer",
    "builtin.fiona": "phronesis.fiona",
}

# Checkouts made or read in this process, so one run clones a URL and
# ref once (SPEC item 15.16): (url, ref, roller) -> (clone dir, commit).
RUN_CHECKOUTS: dict[tuple[str, str | None, bool],
                    tuple[pathlib.Path, str]] = {}

# The progress line to erase before a warning (SPEC item 3.13.4); set
# while load_feeds or fetch runs with one.
NO_PROGRESS = progress_module.disabled()
_active_progress: progress_module.Progress = NO_PROGRESS


class SourcesError(Exception):
    """A broken source registration, feed, or fetched skill (SPEC 14)."""


@dataclasses.dataclass(frozen=True)
class Entry:
    """One feed entry: the catalog row plus its install spec (14.2)."""

    name: str
    id: str
    description: str
    category: str
    source: str
    version: str           # live version, '-' when not locally readable
    install: dict
    files: tuple[str, ...]  # the whitelist patterns (SPEC item 14.2.1)
    protected: tuple[str, ...]  # the protected patterns (SPEC items 14.2.1, 6.8)
    local_dir: pathlib.Path | None  # the skill dir for local installs
    dependencies: tuple[str, ...] | None = None  # None: not known (SPEC item 3.3.7)


@dataclasses.dataclass
class Feed:
    """One parsed feed document (SPEC item 14.2)."""

    name: str
    ref: str
    base_dir: pathlib.Path | None  # local install paths resolve against it
    entries: list[Entry]


def sources_path(environ: dict[str, str] | None = None) -> pathlib.Path:
    """The registered-sources file under the config dir (SPEC 14.1, 8.1)."""
    return state.config_home(environ) / "phronesis" / SOURCES_NAME


def _rows_from_file(path: pathlib.Path) -> list[dict] | None:
    """The validated rows of sources.json, or None when missing or empty (14.1)."""
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise SourcesError(f"{path}: {error}") from error
    rows = data.get("sources") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise SourcesError(f"{path}: expected a JSON object with a "
                           "'sources' list")
    for row in rows:
        if (not isinstance(row, dict)
                or not isinstance(row.get("name"), str)
                or not isinstance(row.get("ref"), str)
                or not row["name"] or not row["ref"]):
            raise SourcesError(f"{path}: every source needs a 'name' and "
                               f"a 'ref'; got {row!r}")
    return rows or None


def _apply_retired(rows: list[dict]) -> list[dict]:
    """Rows with each retired ref replaced by the phronesis row (SPEC item 14.12.1).

    The replacement takes the retired row's position. A file that already
    holds a phronesis row or that ref gets no second one: the retired row
    is dropped instead.
    """
    new_row = {"name": PHRONESIS_NAME, "ref": PHRONESIS_SKILLS_REF}
    has_new = any(row["ref"] == PHRONESIS_SKILLS_REF or row["name"] == PHRONESIS_NAME
                  for row in rows if row["ref"] not in RETIRED_REFS)
    out, placed = [], False
    for row in rows:
        if row["ref"] not in RETIRED_REFS:
            out.append(row)
        elif not has_new and not placed:
            out.append(dict(new_row))
            placed = True
    return out


def _persist_retired(path: pathlib.Path, rows: list[dict]) -> list[dict]:
    """Write the migrated rows back under the lock and say so once (SPEC 14.12.1)."""
    retired_names = [row["name"] for row in rows if row["ref"] in RETIRED_REFS]
    migrated = _apply_retired(rows)
    try:
        with state.locked(path):
            current = _rows_from_file(path) or rows
            migrated = _apply_retired(current)
            if migrated == current:  # another run already migrated the file
                return migrated
            state.atomic_write(path, json.dumps({"sources": migrated},
                                                indent=2) + "\n")
    except OSError as error:
        _warn(f"sources.json could not be updated ({error}); the retired "
              "source is used for this run only")
        return migrated
    _warn(f"source {', '.join(repr(name) for name in retired_names)} is now the "
          f"default '{PHRONESIS_NAME}' source; sources.json updated")
    return migrated


def registered(environ: dict[str, str] | None = None, *,
               persist: bool = True) -> list[dict]:
    """The registered sources; missing or empty means the default (14.1).

    A retired row is replaced by the phronesis row (SPEC item 14.12.1).
    persist=False leaves the file alone; callers that already hold the
    lock use it and write the migrated rows themselves.
    """
    path = sources_path(environ)
    rows = _rows_from_file(path)
    if rows is None:
        return [dict(row) for row in DEFAULT_SOURCES]
    if not any(row["ref"] in RETIRED_REFS for row in rows):
        return rows
    if not persist:
        return _apply_retired(rows)
    return _persist_retired(path, rows)


def reserved_name_problem(name: str, ref: str) -> str | None:
    """Why a feed name cannot be served from ref, or None (SPEC item 14.6)."""
    if name in RESERVED_NAMES and ref != RESERVED_NAMES[name]:
        return f"source name '{name}' is reserved for {RESERVED_NAMES[name]}"
    return None


@contextlib.contextmanager
def _showing(bar: progress_module.Progress):
    """Warnings erase this progress line while the block runs."""
    global _active_progress
    previous = _active_progress
    _active_progress = bar
    try:
        yield
    finally:
        _active_progress = previous


def _warn(message: str) -> None:
    _active_progress.clear()
    print(f"phronesis: {message}", file=sys.stderr)


def cache_dir(environ: dict[str, str] | None = None) -> pathlib.Path:
    """The fetch cache under the config home (SPEC 14.3)."""
    return state.config_home(environ) / "phronesis" / "cache"


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _fresh(path: pathlib.Path) -> bool:
    """True when path exists and is younger than the feed TTL (audit 2.1.4)."""
    return path.is_file() and time.time() - path.stat().st_mtime < FEED_TTL_SECONDS


def _touch(path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(time.strftime("%Y-%m-%dT%H:%M:%S%z\n"), encoding="utf-8")


def cache_age(ref: str, environ: dict[str, str] | None = None) -> float | None:
    """Seconds since a remote feed or repo ref was cached; None when not cached or local."""
    if ref == BUILTIN_REF:
        return None
    if ref.startswith("https://"):
        target = cache_dir(environ) / "feeds" / f"{_digest(ref)}.json"
    elif ref.endswith(".git"):
        target = cache_dir(environ) / "git" / _digest(f"{ref}\0\0False") / "fetched"
    else:
        return None
    return time.time() - target.stat().st_mtime if target.is_file() else None


def _builtin_feed_path() -> pathlib.Path:
    """The packaged builtin feed, from the checkout when unpackaged."""
    root = registry.skills_root()
    try:
        return pathlib.Path(root) / "builtin.json"
    except TypeError:  # an installed split package is a MultiplexedPath
        for entry in root.iterdir():
            if entry.name == "builtin.json":
                return pathlib.Path(entry)
    raise SourcesError("the packaged builtin feed is missing")


def _feed_from_directory(directory: pathlib.Path) -> tuple[str, pathlib.Path]:
    """The conventional phronesis_feed.json at a directory's root (14.1.2)."""
    feed = directory / PHRONESIS_FEED
    if not feed.is_file():
        raise SourcesError(f"{directory} holds no {PHRONESIS_FEED}")
    return feed.read_text(encoding="utf-8"), directory


def _download(url: str, target: pathlib.Path) -> None:
    """Stream url to target through a unique temp file (audit 2.3.3, 2.6).

    A read timeout and a byte cap bound the download; the temp file is
    renamed into place only when the whole body arrived.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(dir=target.parent, prefix=".download-")
    try:
        with os.fdopen(handle, "wb") as out, \
                urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT) as response:
            total = 0
            while chunk := response.read(64 * 1024):
                total += len(chunk)
                if total > MAX_DOWNLOAD_BYTES:
                    raise SourcesError(f"{url}: download exceeds "
                                       f"{MAX_DOWNLOAD_BYTES} bytes")
                out.write(chunk)
        os.replace(temp_name, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temp_name)
        raise


def _sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


# --- git: one checkout helper for repo refs and git entries (audit 3.2)


def check_git_url(url: object) -> str | None:
    """None when the git URL is allowed, else why it is refused (audit 3.2.4).

    https:// is always allowed. file:// and local paths need the
    PHRONESIS_ALLOW_LOCAL_GIT=1 opt-in. ssh, git@, http, and any URL
    starting with '-' are refused.
    """
    if not isinstance(url, str) or not url:
        return "the git url is empty"
    if url.startswith("-"):
        return f"the git url {url!r} starts with '-'"
    if url.startswith("https://"):
        return None
    local = url.startswith("file://") or "://" not in url
    if local and os.environ.get(LOCAL_GIT_ENV) == "1":
        return None
    if local:
        return (f"the git url {url!r} is local; set {LOCAL_GIT_ENV}=1 "
                "to allow it (SPEC item 14.2.2.3)")
    return f"the git url {url!r} is not https:// (SPEC item 14.2.2.3)"


def _git(arguments: list[str], what: str, cwd: pathlib.Path | None = None,
         url: str | None = None) -> str:
    """Run git with no prompts and only the allowed transports; stdout text."""
    protocols = list(GIT_PROTOCOLS)
    if url is not None and not url.startswith("https://"):
        protocols += ["-c", "protocol.file.allow=always"]
    command = ["git", *protocols]
    if cwd is not None:
        command += ["-C", str(cwd)]
    command += arguments
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    try:
        run = subprocess.run(command, capture_output=True, text=True,
                             check=False, env=env)
    except OSError as error:
        raise SourcesError(f"{what}: git cannot launch: {error}") from error
    if run.returncode != 0:
        raise SourcesError(f"{what}: {run.stderr.strip()}")
    return run.stdout


def _roller_ref(clone_dir: pathlib.Path) -> str | None:
    """The repository's newest pin when the entry carries no ref (14.2.2.3)."""
    tags = _git(["tag", "-l"], "listing tags", cwd=clone_dir).split()
    for tag in ROLLER_TAGS:
        if tag in tags:
            return tag
    return None  # stay on the repository's default branch


def _git_clone_cached(url: str, ref: str | None, roller: bool,
                      environ, refresh: bool, offline: bool,
                      what: str) -> tuple[pathlib.Path, str]:
    """A checkout of url at ref in the cache, and its commit (audit 2.1).

    A checkout younger than FEED_TTL serves reads unless refresh is set.
    `--filter=blob:none` skips file contents until a checkout needs them.
    Returns (clone directory, resolved commit).
    """
    problem = check_git_url(url)
    if problem is not None:
        raise SourcesError(f"{what}: {problem}")
    if ref is not None and ref.startswith("-"):
        raise SourcesError(f"{what}: the git ref {ref!r} starts with '-'")
    base = cache_dir(environ) / "git" / _digest(f"{url}\0{ref or ''}\0{roller}")
    clone = base / "repo"
    stamp = base / "fetched"
    key = (url, ref, roller)
    if key in RUN_CHECKOUTS and RUN_CHECKOUTS[key][0].is_dir():
        return RUN_CHECKOUTS[key]  # already cloned or read in this run
    if clone.is_dir() and (offline or (not refresh and _fresh(stamp))):
        commit = _git(["rev-parse", "HEAD"], what, cwd=clone).strip()
        RUN_CHECKOUTS[key] = (clone, commit)
        return clone, commit
    if offline:
        raise SourcesError(f"{what}: not cached and --offline is set")
    shutil.rmtree(base, ignore_errors=True)
    base.mkdir(parents=True, exist_ok=True)
    try:
        _git(["clone", "--quiet", "--filter=blob:none", "--", url, str(clone)],
             f"{what}: git clone of {url}", url=url)
        chosen = ref or (_roller_ref(clone) if roller else None)
        if chosen is not None:
            _git(["checkout", "--quiet", "--detach", chosen],
                 f"{what}: git ref {chosen!r}", cwd=clone)
        commit = _git(["rev-parse", "HEAD"], what, cwd=clone).strip()
    except SourcesError:
        shutil.rmtree(base, ignore_errors=True)
        raise
    _touch(stamp)
    RUN_CHECKOUTS[key] = (clone, commit)
    return clone, commit


def feed_text(ref: str, environ: dict[str, str] | None = None, *,
              refresh: bool = False, offline: bool = False) \
        -> tuple[str, pathlib.Path]:
    """The feed document text for a ref, and its path-resolving base.

    Remote feeds are cached (SPEC 14.3): refresh forces a re-read,
    offline reads only the cache.
    """
    if ref == BUILTIN_REF:
        path = _builtin_feed_path()
        return path.read_text(encoding="utf-8"), path.parent
    if ref.endswith(".git"):  # a bare repository ref (14.1.2)
        clone, _commit = _git_clone_cached(ref, None, False, environ, refresh,
                                           offline, what=ref)
        return _feed_from_directory(clone)
    if ref.startswith("https://"):
        target = cache_dir(environ) / "feeds" / f"{_digest(ref)}.json"
        if not offline and (refresh or not _fresh(target)):
            try:
                _download(ref, target)
            except (urllib.error.URLError, OSError) as error:
                if not target.is_file():
                    raise SourcesError(f"download failed: {error}") from error
                _warn(f"{ref}: refresh failed ({error}); using the cached feed")
        elif offline and not target.is_file():
            raise SourcesError(f"{ref}: not cached and --offline is set")
        return target.read_text(encoding="utf-8"), target.parent
    path = pathlib.Path(ref).expanduser()
    if path.is_dir():  # a directory ref resolves the conventional feed
        return _feed_from_directory(path)
    if not path.is_file():
        raise SourcesError(f"feed {ref!r} does not exist")
    return path.read_text(encoding="utf-8"), path.parent


def _parsed_files(raw: object) -> tuple[tuple[str, ...],
                                        tuple[str, ...]] | None:
    """(whitelist patterns, protected patterns) of a files list (14.2.1).

    None when the list is invalid; a protected pattern matching
    SKILL.md is invalid - protecting the skill body would freeze it.
    """
    if not isinstance(raw, list) or not raw:
        return None
    patterns, protected = [], []
    for element in raw:
        if isinstance(element, str) and element:
            patterns.append(element)
            continue
        if (isinstance(element, dict)
                and isinstance(element.get("pattern"), str)
                and element["pattern"]):
            patterns.append(element["pattern"])
            if element.get("protected") is True:
                if fnmatch.fnmatch("SKILL.md", element["pattern"]):
                    return None
                protected.append(element["pattern"])
            continue
        return None
    return tuple(patterns), tuple(protected)


def _valid_subdir(value: object) -> bool:
    """True for a safe relative skill folder: forward slashes, no '..' (SPEC 14.2.2.3.1.1)."""
    if not isinstance(value, str) or not value or value.startswith(("/", "-")):
        return False
    if "\\" in value:
        return False
    parts = value.split("/")
    return ".." not in parts and ":" not in parts[0]


def _valid_entry(data: object, source: str) -> tuple[bool, str]:
    """Feed-level validity of one entry (SPEC item 14.2.1)."""
    if not isinstance(data, dict):
        return False, f"{source}: feed entry {data!r} is not an object"
    for key in ("id", "name", "description", "category"):
        if not isinstance(data.get(key), str) or not data[key]:
            return False, f"{source}: entry needs a non-empty {key!r}"
    if "version" in data:
        return False, (f"{source}: entry {data['name']!r} carries a "
                       "version key - the live SKILL.md is the only "
                       "version source (SPEC item 14.2.1)")
    group, _, name = data["id"].partition(".")
    if not group or not name or name != data["name"]:
        return False, (f"{source}: id {data['id']!r} must be "
                       f"<group>.<name> with the name {data['name']!r}")
    if group != source:
        return False, (f"{source}: id {data['id']!r} must use the source "
                       f"name as its group: <{source}>.{data['name']!r}")
    if _parsed_files(data.get("files")) is None:
        return False, (f"{source}: entry {data.get('name', '?')!r} needs a "
                       "non-empty 'files' list of glob patterns - each "
                       "element a pattern string or an object with a "
                       "'pattern' and an optional 'protected', and no "
                       "protected pattern matching SKILL.md (SPEC item "
                       "14.2.1)")
    install = data.get("install")
    if not isinstance(install, dict) or install.get("type") not in INSTALL_TYPES:
        return False, (f"{source}: entry {data['name']!r} needs an install "
                       "type of local, archive, or git (SPEC item 14.2.2)")
    kind = install["type"]
    if kind == "local" and not isinstance(install.get("path"), str):
        return False, f"{source}: local install of {data['name']!r} needs a path"
    if kind == "archive":
        url = install.get("url")
        sha = install.get("sha256")
        if not isinstance(url, str) or not url.startswith(("https://", "file://")):
            return False, (f"{source}: archive install of {data['name']!r} "
                           "needs an https or file url")
        if not isinstance(sha, str) or len(sha) != 64 \
                or not set(sha) <= SHA256_HEX:
            return False, (f"{source}: archive install of {data['name']!r} "
                           "needs a 64-hex sha256 (SPEC item 14.2.2.2)")
        if "subdir" in install and not _valid_subdir(install["subdir"]):
            return False, (f"{source}: archive install of {data['name']!r} "
                           f"has an invalid subdir {install['subdir']!r} "
                           "(SPEC item 14.2.2.3.1.1)")
    if kind == "git":
        problem = check_git_url(install.get("url"))
        if problem is not None:
            return False, f"{source}: git install of {data['name']!r}: {problem}"
        ref = install.get("ref")
        if ref is not None and (not isinstance(ref, str) or ref.startswith("-")):
            return False, (f"{source}: git install of {data['name']!r} has "
                           f"an invalid ref {ref!r}")
        if "subdir" in install and not _valid_subdir(install["subdir"]):
            return False, (f"{source}: git install of {data['name']!r} has "
                           f"an invalid subdir {install['subdir']!r} "
                           "(SPEC item 14.2.2.3.1.1)")
    return True, ""


def parse_feed(text: str, source_hint: str = "<feed>") -> tuple[str, list[dict]]:
    """Feed-level parse: the declared source name and valid entries (14.2).

    Invalid entries are skipped with a stderr warning; a broken feed
    document raises SourcesError, which callers turn into a warning
    and skip (or an error, for `source add`).
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise SourcesError(f"{source_hint}: invalid JSON: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("skills"), list):
        raise SourcesError(f"{source_hint}: a feed is a JSON object with "
                           "a 'skills' list (SPEC item 14.2)")
    name = data.get("source")
    if not isinstance(name, str) or not name:
        raise SourcesError(f"{source_hint}: a feed declares its own name "
                           "in the 'source' key (SPEC item 14.6)")
    valid, seen_ids, seen_names = [], set(), set()
    for raw in data["skills"]:
        ok, reason = _valid_entry(raw, name)
        if not ok:
            _warn(f"{reason}; entry skipped")
            continue
        if raw["id"] in seen_ids:
            _warn(f"{name}: duplicate id {raw['id']!r}; entry skipped")
            continue
        if raw["name"] in seen_names:
            _warn(f"{name}: duplicate name {raw['name']!r}; entry skipped")
            continue
        seen_ids.add(raw["id"])
        seen_names.add(raw["name"])
        valid.append(raw)
    return name, valid


def _live_version(entry: dict, base_dir: pathlib.Path | None) \
        -> tuple[str, pathlib.Path | None, tuple[str, ...] | None]:
    """The live version of a local entry, '-' when not readable (14.3).

    The third value is the skill's `dependencies` (SPEC item 3.3.7), None
    when they cannot be read.
    """
    kind = entry["install"]["type"]
    if kind != "local" or base_dir is None:
        return "-", None, None
    skill_dir = (base_dir / entry["install"]["path"]).resolve()
    skill_md = skill_dir / "SKILL.md"
    try:
        data = registry.parse_frontmatter(skill_md.read_text(encoding="utf-8"),
                                          origin=str(skill_md))
    except (registry.RegistryError, OSError) as error:
        _warn(f"{entry['id']}: unreadable local skill: {error}")
        return "-", skill_dir, None
    if str(data["name"]) != entry["name"]:
        _warn(f"{entry['id']}: SKILL.md name {data['name']!r} does not "
              f"match the feed entry (SPEC item 14.2.3)")
        return "-", skill_dir, None
    return str(data["version"]), skill_dir, tuple(data["dependencies"])


def cached_dependencies(entry: Entry, environ=None) -> tuple[str, ...] | None:
    """The dependencies of an entry from what is on disk, never the network (SPEC item 3.3.7).

    Local entries carry them already. A git entry reads its cached
    checkout, an archive entry its cached archive; None when not cached
    or unreadable.
    """
    if entry.install["type"] == "local":
        return entry.dependencies
    scratch = None
    try:
        if entry.install["type"] == "archive":
            archive = cache_dir(environ) / "archives" / f"{entry.install['sha256']}.archive"
            if not archive.is_file():
                return None
            raw_dir, scratch = _fetch_archive(entry, environ, False, True)
        else:
            raw_dir, _commit = _git_clone_cached(
                entry.install["url"], entry.install.get("ref"), True, environ,
                False, True, what=entry.id)
            if entry.install.get("subdir"):
                raw_dir = _subdir_root(raw_dir, entry.install["subdir"], entry.id)
        data = registry.parse_frontmatter(
            (raw_dir / "SKILL.md").read_text(encoding="utf-8"), origin=entry.id)
        return tuple(data["dependencies"])
    except (SourcesError, registry.RegistryError, OSError):
        return None
    finally:
        if scratch is not None:
            shutil.rmtree(scratch, ignore_errors=True)


def load_feeds(environ: dict[str, str] | None = None, *,
               refresh: bool = False, offline: bool = False,
               progress: progress_module.Progress = NO_PROGRESS
               ) -> list[Feed]:
    """Every readable registered feed; broken ones warn and skip (14.3).

    `progress` shows the `reading sources` phase (SPEC item 3.13).
    """
    rows = registered(environ)
    progress.start("reading sources", len(rows))
    try:
        with _showing(progress):
            return _load_rows(rows, environ, refresh, offline, progress)
    finally:
        progress.finish()


def _load_rows(rows: list[dict], environ, refresh: bool, offline: bool,
               progress: progress_module.Progress) -> list[Feed]:
    feeds = []
    for row in rows:
        feed = _load_row(row, environ, refresh, offline)
        if feed is not None:
            feeds.append(feed)
        progress.advance(row["name"])
    return feeds


def _load_row(row: dict, environ, refresh: bool, offline: bool) -> Feed | None:
    """One registered source as a Feed, or None after a warning."""
    try:
        text, base_dir = feed_text(row["ref"], environ, refresh=refresh,
                                   offline=offline)
        name, raw_entries = parse_feed(text, source_hint=row["ref"])
    except (SourcesError, OSError, urllib.error.URLError) as error:
        _warn(f"source {row['name']!r} ({row['ref']!r}): {error}; "
              "source skipped")
        return None
    problem = reserved_name_problem(name, row["ref"])
    if problem is not None:
        _warn(f"{problem}; source skipped")
        return None
    entries = []
    for raw in raw_entries:
        version, local_dir, deps = _live_version(raw, base_dir)
        parsed = _parsed_files(raw["files"])
        entries.append(Entry(name=raw["name"], id=raw["id"],
                             description=raw["description"],
                             category=raw["category"], source=name,
                             version=version,
                             install=raw["install"],
                             files=parsed[0], protected=parsed[1],
                             local_dir=local_dir, dependencies=deps))
    return Feed(name=name, ref=row["ref"], base_dir=base_dir, entries=entries)


def catalog(feeds: list[Feed]) -> list[Entry]:
    """Every entry of every feed; collisions stay visible (audit 3.3).

    A bare name shared by two sources is ambiguous at install time
    (see resolve), so the listing shows both rows instead of hiding one.
    """
    return [entry for feed in feeds for entry in feed.entries]


class AmbiguousError(SourcesError):
    """A bare name matches entries in more than one source (audit 3.3.3)."""


def resolve(feeds: list[Feed], word: str, source: str | None = None) \
        -> Entry | None:
    """The entry for an install word (SPEC items 3.11.1, 3.11.2, 14.12.3, audit 3.3).

    A word that matches nothing and is a moved id (MOVED_IDS) is retried
    as its new id, with a note on stderr.
    """
    entry = _resolve_word(feeds, word, source)
    if entry is None and word in MOVED_IDS:
        entry = _resolve_word(feeds, MOVED_IDS[word], source)
        if entry is not None:
            _warn(f"id {word!r} moved to {MOVED_IDS[word]!r}")
    return entry


def _resolve_word(feeds: list[Feed], word: str, source: str | None = None) \
        -> Entry | None:
    """The unmoved lookup behind resolve(): id first, then name (SPEC 3.11.1)."""
    if source is not None:
        entries = [entry for feed in feeds if feed.name == source
                   for entry in feed.entries]
        for entry in entries:
            if entry.id == word:
                return entry
        for entry in entries:
            if entry.name == word:
                return entry
        return None
    everything = catalog(feeds)
    by_id = [entry for entry in everything if entry.id == word]
    if len(by_id) > 1:
        raise AmbiguousError(_candidates_message(word, by_id))
    if by_id:
        return by_id[0]
    by_name = [entry for entry in everything if entry.name == word]
    if len(by_name) > 1:
        raise AmbiguousError(_candidates_message(word, by_name))
    return by_name[0] if by_name else None


def migrated_row(row: dict) -> dict:
    """A tracked row or lock row with its retired id and source mapped (SPEC 14.12)."""
    out = dict(row)
    if out.get("id") in MOVED_IDS:
        old_prefix = out["id"].partition(".")[0]
        out["id"] = MOVED_IDS[out["id"]]
        new_prefix = out["id"].partition(".")[0]
        if new_prefix != old_prefix and out.get("source") == old_prefix:
            out["source"] = new_prefix  # the id moved to another source (14.12.4)
    if out.get("source") in RETIRED_SOURCES:
        out["source"] = RETIRED_SOURCES[out["source"]]
    return out


def _candidates_message(word: str, entries: list[Entry]) -> str:
    listing = ", ".join(f"{entry.id} (source {entry.source})" for entry in entries)
    return (f"{word!r} is ambiguous; it matches {listing}; "
            "name the id or pass --source")


def _validate_fetched(skill_dir: pathlib.Path, entry: Entry) -> dict:
    """The strict front matter of a fetched skill (SPEC item 14.2.3)."""
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        raise SourcesError(f"{entry.id}: fetched {skill_dir} has no SKILL.md")
    try:
        data = registry.parse_frontmatter(
            skill_md.read_text(encoding="utf-8"), origin=str(skill_md))
    except registry.DependencyFrontmatterError as error:
        raise SourcesError(str(error)) from error  # SPEC item 16.2
    except registry.RegistryError as error:
        raise SourcesError(f"{entry.id}: refusing the fetched skill: "
                           f"{error}") from error
    if str(data["name"]) != entry.name:
        raise SourcesError(f"{entry.id}: fetched SKILL.md name "
                           f"{data['name']!r} does not match the entry "
                           "name (SPEC item 14.2.3)")
    return data


def _subdir_root(clone: pathlib.Path, subdir: str, entry_id: str) -> pathlib.Path:
    """The skill root of a git checkout: clone/subdir, inside it (SPEC 14.2.2.3.1.2)."""
    root = clone / subdir
    if (root.is_symlink() or not root.is_dir()
            or not root.resolve().is_relative_to(clone.resolve())):
        raise SourcesError(f"{entry_id}: repository holds no {subdir!r} "
                           "directory (SPEC item 14.2.2.3.1)")
    return root


def _materialize(raw_dir: pathlib.Path, target: pathlib.Path,
                 entry: Entry) -> pathlib.Path:
    """Copy only the whitelisted files of a fetched tree (SPEC 14.2.1)."""
    for root, dirs, names in os.walk(raw_dir):
        dirs[:] = [d for d in dirs
                   if GIT_DIR_NAME not in
                   (pathlib.PurePosixPath(root) / d).parts]
        for name in names:
            source = pathlib.Path(root) / name
            if source.is_symlink():
                _warn(f"{entry.id}: fetched {source.name!r} is a symlink "
                      "and is skipped")
                continue
            relative = source.relative_to(raw_dir).as_posix()
            if not any(fnmatch.fnmatch(relative, pattern)
                       for pattern in entry.files):
                continue
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
    if not (target / "SKILL.md").is_file():
        raise SourcesError(f"{entry.id}: the 'files' patterns of the entry "
                           "exclude SKILL.md, so the skill cannot install "
                           "(SPEC item 14.2.1)")
    return target


def _fetch_archive(entry: Entry, environ, refresh: bool, offline: bool) \
        -> tuple[pathlib.Path, pathlib.Path]:
    """Download (or reuse), verify, and extract an archive entry (14.2.2.2).

    The cache is keyed by the verified sha256, so a cached copy is safe
    to reuse offline. Returns (skill directory, extraction root to delete).
    """
    install = entry.install
    url = install["url"]
    expected = install["sha256"]
    archive = cache_dir(environ) / "archives" / f"{expected}.archive"
    if not archive.is_file() or refresh:
        if offline:
            raise SourcesError(f"{entry.id}: not cached and --offline is set")
        temp = archive.with_name(f"{archive.name}.{secrets.token_hex(4)}.part")
        try:
            _download(url, temp)
        except (urllib.error.URLError, OSError) as error:
            raise SourcesError(f"{entry.id}: download failed: {error}") from error
        digest = _sha256_file(temp)
        if digest != expected:
            temp.unlink(missing_ok=True)
            raise SourcesError(f"{entry.id}: sha256 mismatch for {url}: "
                               f"expected {expected}, got {digest}")
        os.replace(temp, archive)
    extract_root = pathlib.Path(tempfile.mkdtemp(prefix="phronesis-"))
    try:
        if url.endswith(".zip"):
            _extract_zip_safe(archive, extract_root)
        elif url.endswith((".tar", ".tar.gz", ".tgz")):
            _extract_tar_safe(archive, extract_root)
        else:
            raise SourcesError(f"{entry.id}: {url} is not a .zip or .tar "
                               "archive (SPEC item 14.2.2.2)")
        skill_dir = extract_root
        subdir = install.get("subdir")
        if subdir:
            skill_dir = extract_root / subdir
        if not skill_dir.is_dir():
            raise SourcesError(f"{entry.id}: archive holds no {subdir!r} "
                               "directory (SPEC item 14.2.2.2)")
    except SourcesError:
        shutil.rmtree(extract_root, ignore_errors=True)
        raise
    return skill_dir, extract_root


def _check_archive_size(members: int, total: int, url: str) -> None:
    if members > MAX_ARCHIVE_MEMBERS:
        raise SourcesError(f"{url}: {members} members exceed the "
                           f"{MAX_ARCHIVE_MEMBERS} cap (audit 2.6.2)")
    if total > MAX_EXTRACTED_BYTES:
        raise SourcesError(f"{url}: {total} extracted bytes exceed the "
                           f"{MAX_EXTRACTED_BYTES} cap (audit 2.6.2)")


def _extract_tar_safe(archive: pathlib.Path, root: pathlib.Path) -> None:
    """A tar extraction under the data filter and the size caps."""
    if not hasattr(tarfile, "data_filter"):
        raise SourcesError("tar extraction needs Python 3.11.4 or newer "
                           "(the data filter, audit item 4.3.2)")
    with tarfile.open(archive) as tar:
        members = tar.getmembers()
        _check_archive_size(len(members),
                            sum(max(m.size, 0) for m in members), str(archive))
        tar.extractall(root, filter="data")


def _extract_zip_safe(archive: pathlib.Path, root: pathlib.Path) -> None:
    """A zip extraction refusing absolute, .., and symlink members, under the caps."""
    with zipfile.ZipFile(archive) as zf:
        infos = zf.infolist()
        _check_archive_size(len(infos), sum(i.file_size for i in infos), str(archive))
        for info in infos:
            name = info.filename
            if name.startswith("/") or ".." in pathlib.PurePosixPath(name).parts:
                raise SourcesError(f"archive member {name!r} escapes the "
                                   "extraction root (SPEC item 14.2.2.2)")
            mode = info.external_attr >> 16
            if mode & 0o170000 == 0o120000:  # a symlink member
                raise SourcesError(f"archive member {name!r} is a symlink "
                                   "(SPEC item 14.2.2.2)")
        zf.extractall(root)


def fetch(entry: Entry, feeds: list[Feed], environ=None, *,
          refresh: bool = False, offline: bool = False,
          progress: progress_module.Progress = NO_PROGRESS) \
        -> tuple[registry.Skill, tempfile.TemporaryDirectory | None]:
    """Materialize the entry and read its live version (14.2.3, 14.3).

    Returns the Skill for the install plan and the temp directory
    holding a fetched copy (None for local entries); the caller
    keeps the directory alive for the copy and cleans up after.
    refresh re-reads the origin; offline uses only the cache.
    Warnings erase `progress` first (SPEC item 3.13.4).
    """
    with _showing(progress):
        return _fetch(entry, feeds, environ, refresh, offline)


def _fetch(entry: Entry, feeds: list[Feed], environ, refresh: bool,
           offline: bool) \
        -> tuple[registry.Skill, tempfile.TemporaryDirectory | None]:
    temp = None
    scratch = None  # extraction root to delete once materialized
    commit = None
    try:
        if entry.install["type"] == "local":
            if entry.local_dir is None \
                    or not (entry.local_dir / "SKILL.md").is_file():
                raise SourcesError(f"{entry.id}: local skill directory "
                                   f"missing (SPEC item 14.2.2.1)")
            raw_dir = entry.local_dir
        elif entry.install["type"] == "archive":
            raw_dir, scratch = _fetch_archive(entry, environ, refresh, offline)
        else:
            if not entry.install.get("ref"):  # a moving tag or branch (audit 3.1.6)
                _warn(f"{entry.id}: git install has no ref pinned; it follows "
                      "the repository's newest tag or default branch")
            raw_dir, commit = _git_clone_cached(
                entry.install["url"], entry.install.get("ref"), True, environ,
                refresh, offline, what=entry.id)
            if entry.install.get("subdir"):
                raw_dir = _subdir_root(raw_dir, entry.install["subdir"], entry.id)
        temp = tempfile.TemporaryDirectory(prefix="phronesis-keep-")
        temp_root = pathlib.Path(temp.name)
        shutil.rmtree(temp_root / "skill", ignore_errors=True)
        skill_dir = _materialize(raw_dir, temp_root / "skill", entry)
        data = _validate_fetched(skill_dir, entry)
        skill = registry.Skill(name=str(data["name"]),
                               version=str(data["version"]),
                               description=str(data["description"]),
                               category=str(data["category"]),
                               source_dir=skill_dir,
                               source=entry.source,
                               group=entry.id.partition(".")[0],
                               protected=entry.protected,
                               commit=commit,
                               dependencies=tuple(data["dependencies"]))
        try:
            dependencies.check_not_self(skill.id, skill.name, skill.dependencies)
        except dependencies.InvalidDependency as error:
            raise SourcesError(str(error)) from error
    except BaseException:
        if temp is not None:
            temp.cleanup()
        raise
    finally:
        if scratch is not None:
            shutil.rmtree(scratch, ignore_errors=True)
    return skill, temp


def add_source(ref: str, environ: dict[str, str] | None = None) -> str:
    """Validate a feed and register it under the lock; returns its name (SPEC 14.6)."""
    try:
        text, _base = feed_text(ref, environ, refresh=True)
    except (SourcesError, OSError, urllib.error.URLError) as error:
        raise SourcesError(f"cannot read the feed {ref!r}: {error}") \
            from error
    name, _entries = parse_feed(text, source_hint=ref)
    problem = reserved_name_problem(name, ref)
    if problem is not None:
        raise SourcesError(problem)
    path = sources_path(environ)
    with state.locked(path):
        rows = registered(environ, persist=False)
        if any(row["name"] == name for row in rows):
            raise SourcesError(f"source {name!r} is already registered")
        rows.append({"name": name, "ref": ref})
        state.atomic_write(path, json.dumps({"sources": rows}, indent=2) + "\n")
    return name


def remove_source(name: str, environ: dict[str, str] | None = None) -> None:
    """Unregister a source by name under the lock (audit item 4.4.1).

    Installed skills from the source stay installed; `update` then
    reports them as no longer in any registered source.
    """
    path = sources_path(environ)
    with state.locked(path):
        rows = registered(environ, persist=False)
        kept = [row for row in rows if row["name"] != name]
        if len(kept) == len(rows):
            raise SourcesError(f"no registered source named {name!r}")
        state.atomic_write(path, json.dumps({"sources": kept}, indent=2) + "\n")
