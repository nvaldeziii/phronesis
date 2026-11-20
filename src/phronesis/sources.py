"""Source feeds: registration, reading, and skill fetching (SPEC 14).

One pipeline for every verb: sources.json names the registered
feeds (missing or empty means the builtin default), each feed
lists skills with ids and an install spec, and catalog entries
resolve through it - builtin included (SPEC item 14.1).
"""
from __future__ import annotations

import dataclasses
import fnmatch
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
import zipfile

from phronesis import registry
from phronesis import state

BUILTIN_REF = "builtin://"
PHRONESIS_FEED = "phronesis_feed.json"  # the conventional feed name (14.2)
GIT_DIR_NAME = ".git"
ROLLER_TAGS = ("latest", "stable")      # default ref order (14.2.2.3)
DEFAULT_SOURCES = [{"name": "builtin", "ref": BUILTIN_REF}]
SOURCES_NAME = "sources.json"
INSTALL_TYPES = ("local", "archive", "git")
SHA256_HEX = set("0123456789abcdef")
DOWNLOAD_TIMEOUT = 20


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


def registered(environ: dict[str, str] | None = None) -> list[dict]:
    """The registered sources; missing or empty means the default (14.1)."""
    path = sources_path(environ)
    if not path.is_file():
        return [dict(row) for row in DEFAULT_SOURCES]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise SourcesError(f"{path}: {error}") from error
    rows = data.get("sources") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise SourcesError(f"{path}: expected a JSON object with a "
                           "'sources' list")
    if not rows:  # empty behaves as missing (SPEC item 14.1)
        return [dict(row) for row in DEFAULT_SOURCES]
    for row in rows:
        if (not isinstance(row, dict)
                or not isinstance(row.get("name"), str)
                or not isinstance(row.get("ref"), str)
                or not row["name"] or not row["ref"]):
            raise SourcesError(f"{path}: every source needs a 'name' and "
                               f"a 'ref'; got {row!r}")
    return rows


def _warn(message: str) -> None:
    print(f"phronesis: {message}", file=sys.stderr)


def cache_dir(environ: dict[str, str] | None = None) -> pathlib.Path:
    """The fetch cache under the config home (SPEC 14.3)."""
    return state.config_home(environ) / "phronesis" / "cache"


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


def _repo_ref_dir(environ: dict[str, str] | None, ref: str) -> pathlib.Path:
    """A repository ref freshly cloned into the cache (14.1.2, 14.3)."""
    digest = hashlib.sha256(ref.encode("utf-8")).hexdigest()[:16]
    clone = cache_dir(environ) / "git" / digest
    shutil.rmtree(clone, ignore_errors=True)
    clone.parent.mkdir(parents=True, exist_ok=True)
    try:
        run = subprocess.run(["git", "clone", "--quiet", ref, str(clone)],
                             capture_output=True, text=True, check=False)
    except OSError as error:
        raise SourcesError(f"git cannot launch: {error}") from error
    if run.returncode != 0:
        raise SourcesError(f"git clone of {ref!r} failed: {run.stderr.strip()}")
    return clone


def feed_text(ref: str, environ: dict[str, str] | None = None) \
        -> tuple[str, pathlib.Path]:
    """The feed document text for a ref, and its path-resolving base."""
    if ref == BUILTIN_REF:
        path = _builtin_feed_path()
        return path.read_text(encoding="utf-8"), path.parent
    if ref.endswith(".git"):  # a bare repository ref (14.1.2)
        clone = _repo_ref_dir(environ, ref)
        text, base = _feed_from_directory(clone)
        return text, base
    if ref.startswith("https://"):
        directory = cache_dir(environ)
        directory.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(ref.encode("utf-8")).hexdigest()[:16]
        target = directory / f"{digest}.json"
        urllib.request.urlretrieve(ref, target)  # noqa: S310 - https only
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
        if not isinstance(url, str) or not (url.startswith("https://")
                                            or url.startswith("file://")):
            return False, (f"{source}: archive install of {data['name']!r} "
                           "needs an https or file url")
        if not isinstance(sha, str) or len(sha) != 64 \
                or not set(sha) <= SHA256_HEX:
            return False, (f"{source}: archive install of {data['name']!r} "
                           "needs a 64-hex sha256 (SPEC item 14.2.2.2)")
    if kind == "git":
        url = install.get("url")
        if not isinstance(url, str) or not url:
            return False, f"{source}: git install of {data['name']!r} needs a url"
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
        -> tuple[str, pathlib.Path | None]:
    """The live version of a local entry, '-' when not readable (14.3)."""
    kind = entry["install"]["type"]
    if kind != "local" or base_dir is None:
        return "-", None
    skill_dir = (base_dir / entry["install"]["path"]).resolve()
    skill_md = skill_dir / "SKILL.md"
    try:
        data = registry.parse_frontmatter(skill_md.read_text(encoding="utf-8"),
                                          origin=str(skill_md))
    except (registry.RegistryError, OSError) as error:
        _warn(f"{entry['id']}: unreadable local skill: {error}")
        return "-", skill_dir
    if str(data["name"]) != entry["name"]:
        _warn(f"{entry['id']}: SKILL.md name {data['name']!r} does not "
              f"match the feed entry (SPEC item 14.2.3)")
        return "-", skill_dir
    return str(data["version"]), skill_dir


def load_feeds(environ: dict[str, str] | None = None) -> list[Feed]:
    """Every readable registered feed; broken ones warn and skip (14.3)."""
    feeds = []
    for row in registered(environ):
        try:
            text, base_dir = feed_text(row["ref"], environ)
            name, raw_entries = parse_feed(text, source_hint=row["ref"])
        except (SourcesError, OSError, urllib.error.URLError) as error:
            _warn(f"source {row['name']!r} ({row['ref']!r}): {error}; "
                  "source skipped")
            continue
        entries = []
        for raw in raw_entries:
            version, local_dir = _live_version(raw, base_dir)
            parsed = _parsed_files(raw["files"])
            entries.append(Entry(name=raw["name"], id=raw["id"],
                                 description=raw["description"],
                                 category=raw["category"], source=name,
                                 version=version,
                                 install=raw["install"],
                                 files=parsed[0], protected=parsed[1],
                                 local_dir=local_dir))
        feeds.append(Feed(name=name, ref=row["ref"], base_dir=base_dir,
                          entries=entries))
    return feeds


def catalog(feeds: list[Feed]) -> list[Entry]:
    """All entries, name collisions resolved by registration order (14.4)."""
    out, seen = [], set()
    for feed in feeds:
        for entry in feed.entries:
            if entry.name in seen:
                continue
            seen.add(entry.name)
            out.append(entry)
    return out


def resolve(feeds: list[Feed], word: str, source: str | None = None) \
        -> Entry | None:
    """The entry for an install word: a unique id, or a name with 14.4
    winner semantics inside --source (SPEC items 3.11.1, 3.11.2)."""
    if source is not None:
        entries = [entry for feed in feeds if feed.name == source
                   for entry in feed.entries]
    else:
        entries = [entry for feed in feeds for entry in feed.entries]
    for entry in entries:  # a unique id first, wherever it lives
        if entry.id == word:
            return entry
    names = entries if source is not None else catalog(feeds)
    for entry in names:
        if entry.name == word:
            return entry
    return None


def _validate_fetched(skill_dir: pathlib.Path, entry: Entry) -> dict:
    """The strict front matter of a fetched skill (SPEC item 14.2.3)."""
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        raise SourcesError(f"{entry.id}: fetched {skill_dir} has no SKILL.md")
    try:
        data = registry.parse_frontmatter(
            skill_md.read_text(encoding="utf-8"), origin=str(skill_md))
    except registry.RegistryError as error:
        raise SourcesError(f"{entry.id}: refusing the fetched skill: "
                           f"{error}") from error
    if str(data["name"]) != entry.name:
        raise SourcesError(f"{entry.id}: fetched SKILL.md name "
                           f"{data['name']!r} does not match the entry "
                           "name (SPEC item 14.2.3)")
    return data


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


def _fetch_archive(entry: Entry, environ) -> pathlib.Path:
    """Download, verify, and extract an archive entry (14.2.2.2)."""
    install = entry.install
    url = install["url"]
    expected = install["sha256"]
    directory = cache_dir(environ)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "fetched.archive"
    try:
        urllib.request.urlretrieve(url, target)  # noqa: S310 - https enforced
    except (urllib.error.URLError, OSError) as error:
        raise SourcesError(f"{entry.id}: download failed: {error}") from error
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if digest != expected:
        target.unlink(missing_ok=True)
        raise SourcesError(f"{entry.id}: sha256 mismatch for {url}: "
                           f"expected {expected}, got {digest}")
    extract_root = pathlib.Path(tempfile.mkdtemp(prefix="phronesis-"))
    try:
        if url.endswith(".zip"):
            _extract_zip_safe(target, extract_root)
        elif url.endswith((".tar", ".tar.gz", ".tgz")):
            with tarfile.open(target) as tar:
                tar.extractall(extract_root, filter="data")
        else:
            raise SourcesError(f"{entry.id}: {url} is not a .zip or .tar "
                               "archive (SPEC item 14.2.2.2)")
    except SourcesError:
        shutil.rmtree(extract_root, ignore_errors=True)
        raise
    skill_dir = extract_root
    subdir = install.get("subdir")
    if subdir:
        skill_dir = extract_root / subdir
    if not skill_dir.is_dir():
        shutil.rmtree(extract_root, ignore_errors=True)
        raise SourcesError(f"{entry.id}: archive holds no {subdir!r} "
                           "directory (SPEC item 14.2.2.2)")
    return skill_dir


def _extract_zip_safe(archive: pathlib.Path, root: pathlib.Path) -> None:
    """A zip extraction refusing absolute, .., and symlink members."""
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            name = info.filename
            if name.startswith("/") or ".." in pathlib.PurePosixPath(name).parts:
                raise SourcesError(f"archive member {name!r} escapes the "
                                   "extraction root (SPEC item 14.2.2.2)")
            mode = info.external_attr >> 16
            if mode & 0o170000 == 0o120000:  # a symlink member
                raise SourcesError(f"archive member {name!r} is a symlink "
                                   "(SPEC item 14.2.2.2)")
        zf.extractall(root)


def _git_run(clone_dir: pathlib.Path | None, arguments: list[str],
             what: str) -> subprocess.CompletedProcess:
    command = ["git", *(["-C", str(clone_dir)] if clone_dir else []), *arguments]
    try:
        run = subprocess.run(command, capture_output=True, text=True,
                             check=False)
    except OSError as error:
        raise SourcesError(f"{what}: git cannot launch: {error}") from error
    if run.returncode != 0:
        raise SourcesError(f"{what}: {run.stderr.strip()}")
    return run


def _roller_ref(clone_dir: pathlib.Path) -> str | None:
    """The repository's newest pin when the entry carries no ref (14.2.2.3)."""
    for tag in ROLLER_TAGS:
        run = subprocess.run(["git", "-C", str(clone_dir), "tag", "-l", tag],
                             capture_output=True, text=True, check=False)
        if run.stdout.strip() == tag:
            return tag
    return None  # stay on the repository's default branch


def _fetch_git(entry: Entry) -> pathlib.Path:
    """Clone an entry's repository and check out its ref (14.2.2.3).

    Without an explicit ref the resolution order is the roller
    tags (latest, then stable), else the default branch.
    """
    clone_dir = pathlib.Path(tempfile.mkdtemp(prefix="phronesis-git-")) / "repo"
    try:
        _git_run(None, ["clone", "--quiet", entry.install["url"], str(clone_dir)],
                 f"{entry.id}: git clone of {entry.install['url']}")
        ref = entry.install.get("ref") or _roller_ref(clone_dir)
        if ref is not None:
            _git_run(clone_dir, ["checkout", "--quiet", "--detach", ref],
                     f"{entry.id}: git ref {ref!r}")
    except SourcesError:
        shutil.rmtree(clone_dir.parent, ignore_errors=True)
        raise
    return clone_dir


def fetch(entry: Entry, feeds: list[Feed], environ=None) \
        -> tuple[registry.Skill, tempfile.TemporaryDirectory | None]:
    """Materialize the entry and read its live version (14.2.3, 14.3).

    Returns the Skill for the install plan and the temp directory
    holding a fetched copy (None for local entries); the caller
    keeps the directory alive for the copy and cleans up after.
    """
    temp = None
    try:
        if entry.install["type"] == "local":
            if entry.local_dir is None \
                    or not (entry.local_dir / "SKILL.md").is_file():
                raise SourcesError(f"{entry.id}: local skill directory "
                                   f"missing (SPEC item 14.2.2.1)")
            raw_dir = entry.local_dir
        elif entry.install["type"] == "archive":
            raw_dir = _fetch_archive(entry, environ)
        else:
            raw_dir = _fetch_git(entry)
        temp = tempfile.TemporaryDirectory(prefix="phronesis-keep-")
        temp_root = pathlib.Path(temp.name)
        shutil.rmtree(temp_root / "skill", ignore_errors=True)
        skill_dir = _materialize(raw_dir, temp_root / "skill", entry)
        if raw_dir.parent.name.startswith("phronesis-"):
            shutil.rmtree(raw_dir.parent, ignore_errors=True)
        data = _validate_fetched(skill_dir, entry)
        skill = registry.Skill(name=str(data["name"]),
                               version=str(data["version"]),
                               description=str(data["description"]),
                               category=str(data["category"]),
                               source_dir=skill_dir,
                               source=entry.source,
                               group=entry.id.partition(".")[0],
                               protected=entry.protected)
    except BaseException:
        if temp is not None:
            temp.cleanup()
        raise
    return skill, temp


def add_source(ref: str, environ: dict[str, str] | None = None) -> str:
    """Validate a feed and register it; returns its name (SPEC 14.6)."""
    try:
        text, _base = feed_text(ref, environ)
    except (SourcesError, OSError, urllib.error.URLError) as error:
        raise SourcesError(f"cannot read the feed {ref!r}: {error}") \
            from error
    name, _entries = parse_feed(text, source_hint=ref)
    rows = registered(environ)
    if any(row["name"] == name for row in rows):
        raise SourcesError(f"source {name!r} is already registered")
    rows.append({"name": name, "ref": ref})
    path = sources_path(environ)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"sources": rows}, indent=2) + "\n",
                    encoding="utf-8")
    return name
