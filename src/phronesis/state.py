"""The installed-skills state file: load, save, record, lock, and hash (SPEC section 8).

One JSON file per machine records every skill the CLI installed, so
`phronesis update` knows what to update (SPEC item 7.1). Writes are
atomic (write to a temp file, then os.replace) and guarded by an
advisory lock, so two runs cannot lose entries (audit items 2.3, 2.2.3).

Schema 2 adds, per entry: `content_sha256` (a digest of the whole
installed tree), `files` (relative path -> sha256, for drift checks),
and `resolved_commit` for git installs (audit items 3.1, 3.4).
"""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import json
import os
import pathlib
import tempfile

STATE_NAME = "installed.json"
LOCK_NAME = "installed.lock"
SCHEMA = 2


if os.name == "nt":  # pragma: no cover - exercised on Windows only
    import msvcrt
else:
    import fcntl


class StateError(Exception):
    """The state file exists but is not valid JSON or not a mapping (SPEC items 8.1, 8.2)."""


def config_home(environ: dict[str, str] | None = None) -> pathlib.Path:
    """The config directory: PHRONESIS_CONFIG, else APPDATA / XDG_CONFIG_HOME / ~/.config."""
    env = os.environ if environ is None else environ
    override = env.get("PHRONESIS_CONFIG")
    if override:
        return pathlib.Path(override)
    if os.name == "nt":
        appdata = env.get("APPDATA")
        if appdata:
            return pathlib.Path(appdata)
    elif env.get("XDG_CONFIG_HOME"):
        return pathlib.Path(env["XDG_CONFIG_HOME"])
    home = pathlib.Path.home()
    return home / "AppData/Roaming" if os.name == "nt" else home / ".config"


def state_path(environ: dict[str, str] | None = None) -> pathlib.Path:
    """Full path of installed.json inside the config directory (SPEC item 8.1)."""
    return config_home(environ) / "phronesis" / STATE_NAME


def atomic_write(path: pathlib.Path, text: str) -> None:
    """Write text to path through a unique temp file and os.replace (audit 2.3.4)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temp_name)
        raise


@contextlib.contextmanager
def locked(path: pathlib.Path):
    """An exclusive lock on a sibling lock file, held for the block (audit 2.3.4).

    POSIX uses flock; Windows uses msvcrt.locking. The lock file lives
    next to the state file so every process that touches the state
    contends for the same lock.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_file = path.with_name(LOCK_NAME)
    with open(lock_file, "a+b") as stream:
        if os.name == "nt":  # pragma: no cover - exercised on Windows only
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def load(path: pathlib.Path) -> list[dict]:
    """The skills list from the state file; missing file means nothing installed.

    Schema 1 files (no 'schema' key) load unchanged: their entries simply
    lack the new hash fields, and `update` treats them as unverified.
    """
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise StateError(f"{path}: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("skills"), list):
        raise StateError(f"{path}: expected a JSON object with a 'skills' list")
    schema = data.get("schema", 1)
    if not isinstance(schema, int) or schema > SCHEMA:
        raise StateError(f"{path}: schema {schema!r} is newer than this "
                         f"phronesis understands ({SCHEMA})")
    return data["skills"]


def save(entries: list[dict], path: pathlib.Path) -> None:
    """Write the skills list atomically, parents created (SPEC item 8.2)."""
    text = json.dumps({"schema": SCHEMA, "skills": entries}, indent=2) + "\n"
    atomic_write(path, text)


def migrate(path: pathlib.Path, moved_ids: dict[str, str],
            retired_sources: dict[str, str]) -> list[str]:
    """Rewrite rows that carry a retired id or source (SPEC item 14.12.2).

    The tables come from the caller, so this module keeps no knowledge of
    sources. Returns one note per migrated row; with none, nothing is
    written. Everything but id and source stays as it was.
    """
    if not path.is_file():
        return []
    with locked(path):
        entries = load(path)
        notes = []
        for entry in entries:
            before = (entry.get("id"), entry.get("source"))
            if entry.get("id") in moved_ids:
                old_prefix = entry["id"].partition(".")[0]
                entry["id"] = moved_ids[entry["id"]]
                new_prefix = entry["id"].partition(".")[0]
                if new_prefix != old_prefix and entry.get("source") == old_prefix:
                    entry["source"] = new_prefix  # SPEC item 14.12.4
            if entry.get("source") in retired_sources:
                entry["source"] = retired_sources[entry["source"]]
            if (entry.get("id"), entry.get("source")) == before:
                continue
            where = f"{entry.get('name')} ({entry.get('harness')}, {entry.get('scope')})"
            if before[0] != entry.get("id"):
                notes.append(f"{where} moved from {before[0]} to {entry.get('id')}")
            else:
                notes.append(f"{where} moved from source {before[1]} to {entry.get('source')}")
        if notes:
            save(entries, path)
    return notes


def record_one(skill, harness: str, scope: str, target: pathlib.Path, *,
               files: dict[str, str] | None = None,
               commit: str | None = None, path: pathlib.Path) -> None:
    """Load, record one installation, and save, all under the lock (audit 2.2.5)."""
    with locked(path):
        entries = load(path)
        entries = record(entries, skill, harness, scope, target,
                         files=files, commit=commit)
        save(entries, path)


def tree_files(root: pathlib.Path) -> dict[str, str]:
    """Relative posix path -> sha256 for every regular file under root."""
    hashes: dict[str, str] = {}
    for directory, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in names:
            path = pathlib.Path(directory, name)
            if path.is_symlink() or not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            hashes[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return dict(sorted(hashes.items()))


def tree_digest(files: dict[str, str]) -> str:
    """One sha256 over the sorted (path, file digest) pairs of a tree."""
    digest = hashlib.sha256()
    for relative, file_hash in sorted(files.items()):
        digest.update(f"{relative}\0{file_hash}\n".encode())
    return digest.hexdigest()


def record(entries: list[dict], skill, harness: str, scope: str,
           target: pathlib.Path, *, files: dict[str, str] | None = None,
           commit: str | None = None) -> list[dict]:
    """Add or refresh the (name, harness, scope) entry in entries (SPEC item 8.3).

    `files` is the installed tree's per-file hashes; the entry records
    their digest as content_sha256. `commit` pins a git install.
    """
    entry = {
        "name": skill.name,
        "id": skill.id,
        "version": skill.version,
        "harness": harness,
        "scope": scope,
        "path": str(target),
        "source": skill.source,  # the feed the skill came from (SPEC 14.5)
        "protected": list(skill.protected),  # SPEC items 8.2, 6.9
        "dependencies": list(getattr(skill, "dependencies", ())),  # SPEC item 8.2
        "installed": datetime.date.today().isoformat(),
    }
    if files is not None:
        entry["files"] = dict(sorted(files.items()))
        entry["content_sha256"] = tree_digest(files)
    if commit is not None:
        entry["resolved_commit"] = commit
    kept = [e for e in entries
            if (e.get("name"), e.get("harness"), e.get("scope")) != (skill.name, harness, scope)]
    return sorted([*kept, entry], key=lambda e: (e["name"], e["harness"], e["scope"]))


def refresh_version(entries: list[dict], entry: dict, version: str,
                    protected: tuple[str, ...] | None = None) -> None:
    """Set the version (and, given them, the protected patterns) in place."""
    for e in entries:
        if e is entry:
            e["version"] = version
            if protected is not None:
                e["protected"] = list(protected)
