"""The installed-skills state file: load, save, and record (SPEC section 8).

One JSON file per machine records every skill the CLI installed, so
`phronesis --update` knows what to update (SPEC item 7.1).
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib

STATE_NAME = "installed.json"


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


def load(path: pathlib.Path) -> list[dict]:
    """The skills list from the state file; missing file means nothing installed."""
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise StateError(f"{path}: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("skills"), list):
        raise StateError(f"{path}: expected a JSON object with a 'skills' list")
    return data["skills"]


def save(entries: list[dict], path: pathlib.Path) -> None:
    """Write the skills list to the state file, parents created (SPEC item 8.2)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"skills": entries}, indent=2) + "\n", encoding="utf-8")


def record(entries: list[dict], skill, harness: str, scope: str, target: pathlib.Path) -> list[dict]:
    """Add or refresh the (name, harness, scope) entry in entries (SPEC item 8.3)."""
    entry = {
        "name": skill.name,
        "version": skill.version,
        "harness": harness,
        "scope": scope,
        "path": str(target),
        "source": skill.source,  # the feed the skill came from (SPEC 14.5)
        "id": skill.id,
        "protected": list(skill.protected),  # SPEC items 8.2, 6.9
        "installed": datetime.date.today().isoformat(),
    }
    kept = [e for e in entries if not (e.get("name"), e.get("harness"), e.get("scope"))
            == (skill.name, harness, scope)]
    return sorted([*kept, entry], key=lambda e: (e["name"], e["harness"], e["scope"]))


def refresh_version(entries: list[dict], entry: dict, version: str,
                    protected: tuple[str, ...] | None = None) -> None:
    """Set the version (and, given them, the protected patterns) in place."""
    for e in entries:
        if e is entry:
            e["version"] = version
            if protected is not None:
                e["protected"] = list(protected)
