"""phronesis package init: version fallback and repository root.

SPEC items 3.9, 10.4.
"""
from __future__ import annotations

import importlib.metadata
import pathlib
import tomllib

PACKAGE = "phronesis"
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def version() -> str:
    """Installed metadata, else version from checkout pyproject.toml (SPEC item 3.9)."""
    try:
        return importlib.metadata.version(PACKAGE)
    except importlib.metadata.PackageNotFoundError:
        pyproject = REPO_ROOT / "pyproject.toml"
        if pyproject.is_file():
            project = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project", {})
            checkout_version = project.get("version")
            if isinstance(checkout_version, str) and checkout_version:
                return checkout_version
        return "unknown"
