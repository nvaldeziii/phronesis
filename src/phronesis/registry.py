"""The bundled skill registry: front matter parsing and the SKILLS scan.

SPEC section 4. A malformed bundled skill raises at import so tests and
CI catch it immediately (SPEC item 4.4).
"""
from __future__ import annotations

import dataclasses
import importlib.resources
import pathlib
import re

import yaml

FRONTMATTER_KEYS = ("name", "version", "description", "category")
VERSION = re.compile(r"^\d+\.\d+\.\d+$")
CATEGORY = re.compile(r"^[a-z][a-z0-9-]*$")


class RegistryError(Exception):
    """A bundled skill violates the front matter contract (SPEC item 4.3)."""


@dataclasses.dataclass(frozen=True)
class Skill:
    """One bundled skill: front matter and its source directory (SPEC item 4.5)."""

    name: str
    version: str
    description: str
    category: str
    source_dir: pathlib.Path
    source: str = "builtin"
    group: str = "builtin"
    protected: tuple[str, ...] = ()  # feed-tagged patterns (SPEC item 6.8)

    @property
    def skill_md(self) -> pathlib.Path:
        """Path of the bundled SKILL.md."""
        return self.source_dir / "SKILL.md"

    @property
    def id(self) -> str:
        """The unique id `<group>.<name>` (SPEC item 3.3.3).

        The group is a namespace, NOT the source (the winget
        `mozilla.firefox` pattern); bundled skills use `builtin`, a
        coincidence with the source name.
        """
        return f"{self.group}.{self.name}"


def parse_frontmatter(text: str, origin: str = "skill") -> dict:
    """The YAML front matter of a SKILL.md; RegistryError when malformed (SPEC item 4.2)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise RegistryError(f"{origin}: no '---' fenced YAML header")
    try:
        end = lines[1:].index("---") + 1
    except ValueError as error:
        raise RegistryError(f"{origin}: unterminated front matter") from error
    try:
        data = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError as error:
        raise RegistryError(f"{origin}: invalid YAML: {error}") from error
    if not isinstance(data, dict):
        raise RegistryError(f"{origin}: front matter is not a mapping")
    for key in FRONTMATTER_KEYS:
        if not data.get(key):
            raise RegistryError(f"{origin}: missing key {key!r}")
    if not VERSION.match(str(data["version"])):
        raise RegistryError(f"{origin}: version {data['version']!r} is not x.y.z")
    if not CATEGORY.match(str(data["category"])):
        raise RegistryError(f"{origin}: category {data['category']!r} is not kebab")
    return data


def lenient_frontmatter(text: str) -> dict | None:
    """A --- fenced YAML mapping, with nothing validated (SPEC item 4.8)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    try:
        end = lines[1:].index("---") + 1
    except ValueError:
        return None
    try:
        data = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else None


def skills_root():
    """The skills root: the packaged phronesis._skills, else the checkout skill/ (SPEC item 2.2)."""
    try:
        return importlib.resources.files("phronesis._skills")
    except ModuleNotFoundError:
        from phronesis import REPO_ROOT
        return REPO_ROOT / "skill"


def load_skills() -> dict[str, Skill]:
    """Every bundled skill keyed by name (SPEC items 4.4, 4.5)."""
    root = skills_root()
    skills: dict[str, Skill] = {}
    for entry in root.iterdir():
        if not entry.is_dir():
            continue
        skill_md = entry / "SKILL.md"
        if not skill_md.is_file():
            continue
        text = skill_md.read_text(encoding="utf-8")
        data = parse_frontmatter(text, origin=entry.name)
        if data["name"] != entry.name:
            raise RegistryError(f"{entry.name}: name {data['name']!r} != directory")
        skill = Skill(name=str(data["name"]), version=str(data["version"]),
                      description=str(data["description"]), category=str(data["category"]),
                      source_dir=pathlib.Path(entry))
        if skill.name in skills:
            raise RegistryError(f"{skill.name}: duplicate skill name")
        skills[skill.name] = skill
    return skills


SKILLS = load_skills()

CATEGORIES: dict[str, list[str]] = {}
for _skill in SKILLS.values():
    CATEGORIES.setdefault(_skill.category, []).append(_skill.name)


def skills_in_category(category: str) -> dict[str, Skill]:
    """The skills with the category (SPEC item 3.1)."""
    return {name: skill for name, skill in SKILLS.items() if skill.category == category}
