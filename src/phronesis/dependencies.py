"""Skill dependencies: requirement parsing, version matching, and planning.

SPEC section 16. Pure logic with injected resolvers, so it needs neither
the sources module nor the state file (registry imports it for the
front matter check, so it must not import them back). Versions are
compared as integer tuples; there is no `packaging` dependency.
"""
from __future__ import annotations

import dataclasses
import re

ID = re.compile(r"^[a-z0-9][a-z0-9-]*\.[a-z0-9][a-z0-9-]*$")
SPEC = re.compile(r"^(==|!=|>=|<=|~=|>|<)\s*(\d+)\.(\d+)\.(\d+)$")
OPERATOR_START = "<>=!~"

Version = tuple[int, int, int]


class InvalidRequirement(ValueError):
    """A requirement string that does not parse (SPEC item 16.2)."""


class InvalidDependency(ValueError):
    """A front matter `dependencies` value that breaks SPEC item 16.2."""


class DependencyError(Exception):
    """A plan refused: cycle, missing, or unsatisfiable (SPEC items 16.3 to 16.5)."""


def version_tuple(text: str) -> Version | None:
    """x.y.z as a tuple of ints; None when the text is not x.y.z."""
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(text))
    return tuple(int(part) for part in match.groups()) if match else None


def _holds(op: str, have: Version, want: Version) -> bool:
    if op == "~=":
        return want <= have < (want[0], want[1] + 1, 0)
    return {"==": have == want, "!=": have != want, ">=": have >= want,
            "<=": have <= want, ">": have > want, "<": have < want}[op]


@dataclasses.dataclass(frozen=True)
class Requirement:
    """An id and zero or more version specifiers (SPEC item 16.1)."""

    id: str
    specs: tuple[tuple[str, Version], ...] = ()

    def satisfied_by(self, version: str) -> bool:
        """Every specifier holds; no specifier accepts any version (16.1.4)."""
        if not self.specs:
            return True
        have = version_tuple(version)
        return have is not None and all(_holds(op, have, want)
                                        for op, want in self.specs)

    def __str__(self) -> str:
        return self.id + ",".join(op + ".".join(map(str, want))
                                  for op, want in self.specs)


def parse(text: str) -> Requirement:
    """A Requirement from `<id>[<op><x.y.z>[,...]]`; InvalidRequirement otherwise."""
    if not isinstance(text, str):
        raise InvalidRequirement("not a string")
    text = text.strip()
    cut = next((i for i, char in enumerate(text) if char in OPERATOR_START),
               len(text))
    skill_id, rest = text[:cut].strip(), text[cut:].strip()
    if not ID.match(skill_id):
        raise InvalidRequirement("the id must be <group>.<name>, lowercase "
                                 "letters, digits, and hyphens")
    specs = []
    if rest:
        for part in rest.split(","):
            match = SPEC.match(part.strip())
            if match is None:
                raise InvalidRequirement(f"bad version specifier {part.strip()!r}; "
                                         "use <op>x.y.z with ==, !=, >=, <=, >, <, ~=")
            specs.append((match.group(1), tuple(int(n) for n in match.groups()[1:])))
    return Requirement(skill_id, tuple(specs))


def validate(value: object, name: str) -> tuple[str, ...]:
    """The front matter `dependencies` as stripped strings (SPEC items 4.9, 16.2).

    Raises InvalidDependency with the SPEC item 16.2 wording.
    """
    if value is None:
        return ()

    def fail(text: object, reason: str):
        raise InvalidDependency(f"{name}: invalid dependency {str(text)!r} ({reason})")

    if not isinstance(value, list):
        fail(value, "dependencies must be a list of strings")
    seen: dict[str, str] = {}
    for item in value:
        if not isinstance(item, str):
            fail(item, "not a string")
        try:
            requirement = parse(item)
        except InvalidRequirement as error:
            fail(item, str(error))
        if requirement.id in seen:
            fail(item, f"{requirement.id} is already listed as {seen[requirement.id]!r}")
        seen[requirement.id] = item
    return tuple(item.strip() for item in value)


def check_not_self(skill_id: str, name: str, texts: tuple[str, ...]) -> None:
    """A skill must not name its own id (SPEC item 16.2.3)."""
    for text in texts:
        if parse(text).id == skill_id:
            raise InvalidDependency(f"{name}: invalid dependency {text!r} "
                                    "(a skill cannot require itself)")


def parsed_or_none(texts) -> list[Requirement]:
    """Parse recorded strings, skipping any that no longer parse."""
    found = []
    for text in texts or ():
        try:
            found.append(parse(text))
        except InvalidRequirement:
            continue
    return found


def _by_name(requirement: Requirement) -> tuple[str, str]:
    return requirement.id.partition(".")[2], requirement.id


@dataclasses.dataclass
class Graph:
    """The planned skills in draft order, with who requires each (SPEC item 16.5)."""

    order: list = dataclasses.field(default_factory=list)  # Skills, deps first
    required: dict = dataclasses.field(default_factory=dict)  # id -> [(name, Requirement)]
    temps: list = dataclasses.field(default_factory=list)

    def required_by(self, skill_id: str) -> list[str]:
        """The distinct dependents of an id, in discovery order (SPEC item 16.5.5)."""
        names: list[str] = []
        for name, _requirement in self.required.get(skill_id, []):
            if name not in names:
                names.append(name)
        return names

    def cleanup(self) -> None:
        """Remove the fetched copies of the dependencies."""
        for temp in self.temps:
            temp.cleanup()
        self.temps.clear()


def build(roots, resolve, fetch) -> Graph:
    """Walk the dependencies of the root skills, depth first (SPEC items 16.3, 16.5).

    `resolve(id)` returns a catalog entry or None; `fetch(entry)` returns
    (Skill, temp dir or None). The roots are already fetched. On any
    DependencyError the fetched copies are cleaned up before it propagates.
    """
    graph = Graph()
    known = {root.id: root for root in roots}
    done: set[str] = set()
    stack: list[str] = []

    def visit(skill) -> None:
        if skill.id in done:
            return
        stack.append(skill.id)
        for requirement in sorted(parsed_or_none(skill.dependencies), key=_by_name):
            if requirement.id in stack:
                chain = stack[stack.index(requirement.id):] + [requirement.id]
                raise DependencyError("dependency cycle: " + " -> ".join(chain))
            dep = known.get(requirement.id)
            if dep is None:
                entry = resolve(requirement.id)
                if entry is None:
                    raise DependencyError(
                        f"{skill.name}: requires {requirement}, which no "
                        "registered source offers")
                dep = known.get(entry.id)
                if dep is None:
                    dep, temp = fetch(entry)
                    known[dep.id] = dep
                    if temp is not None:
                        graph.temps.append(temp)
            graph.required.setdefault(dep.id, []).append((skill.name, requirement))
            visit(dep)
        stack.pop()
        done.add(skill.id)
        graph.order.append(skill)

    try:
        for root in roots:
            visit(root)
    except BaseException:
        graph.cleanup()
        raise
    return graph


@dataclasses.dataclass(frozen=True)
class Decision:
    """What to do with one dependency in one harness and scope (SPEC item 16.4)."""

    kind: str  # install, update, uptodate, or kept
    message: str = ""  # the kept line, for kind == kept


def decide(skill, requirements: list, installed: str | None,
           harness: str, scope: str) -> Decision:
    """SPEC items 16.4.1 to 16.4.6 for the combined requirements on skill."""
    live = skill.version

    def failing(version: str):
        return next(((name, req) for name, req in requirements
                     if not req.satisfied_by(version)), None)

    live_bad = failing(live)
    if installed is None:
        if live_bad is None:
            return Decision("install")
    else:
        installed_bad = failing(installed)
        if installed_bad is None:
            if live == installed:
                return Decision("uptodate")
            if live_bad is None:
                return Decision("update")
            return Decision("kept", f"{skill.name} {installed} is kept "
                            f"({harness}, {scope}): {live} does not satisfy "
                            f"{live_bad[1]}")
        if live_bad is None:
            return Decision("update")
    name, requirement = live_bad
    raise DependencyError(f"{name}: requires {requirement}, but "
                          f"{skill.source} offers {live}")


def breaking(skill_id: str, live: str, own_name: str, entries: list[dict],
             harness: str, scope: str, live_dependencies: dict) -> tuple[str, str] | None:
    """The (other skill, requirement) that a new version would break (SPEC item 16.8.2).

    `live_dependencies` maps a skill name to the dependencies of its new
    version, for entries that are updating in the same plan.
    """
    for entry in entries:
        if (entry.get("harness"), entry.get("scope")) != (harness, scope) \
                or entry.get("name") == own_name:
            continue
        texts = live_dependencies.get(entry.get("name"), entry.get("dependencies"))
        for text in texts or ():
            for requirement in parsed_or_none([text]):
                if requirement.id == skill_id and not requirement.satisfied_by(live):
                    return entry["name"], text
    return None


def dependents(skill_id: str, name: str, entries: list[dict],
               harness: str, scope: str) -> list[tuple[str, str]]:
    """The (other skill, requirement) pairs that name this skill (SPEC item 16.7)."""
    found = []
    for entry in entries:
        if (entry.get("harness"), entry.get("scope")) != (harness, scope) \
                or entry.get("name") == name:
            continue
        for text in entry.get("dependencies") or ():
            if any(req.id == skill_id for req in parsed_or_none([text])):
                found.append((entry["name"], text))
    return found


def unsatisfied(entries: list[dict], names: set[tuple[str, str, str]]) -> list[tuple[str, str]]:
    """The (name, requirement) pairs of the named entries that no entry satisfies (SPEC 16.9)."""
    found = []
    for entry in entries:
        key = (entry.get("name"), entry.get("harness"), entry.get("scope"))
        if key not in names:
            continue
        for text in entry.get("dependencies") or ():
            for requirement in parsed_or_none([text]):
                if not any(other.get("id") == requirement.id
                           and (other.get("harness"), other.get("scope")) == key[1:]
                           and requirement.satisfied_by(str(other.get("version")))
                           for other in entries):
                    found.append((entry["name"], text))
    return found


def unmet(skill, version_of) -> str | None:
    """The first requirement of the skill's version the planned versions do
    not satisfy (SPEC item 16.8.2.2), None when every one holds.

    `version_of` maps an id to the version the plan leaves in place,
    None when the id would not be present; an id the map does not
    carry is not the plan's to settle and is skipped.
    """
    for requirement in parsed_or_none(skill.dependencies):
        if requirement.id not in version_of:
            continue
        have = version_of[requirement.id]
        if have is None or not requirement.satisfied_by(have):
            return str(requirement)
    return None


def now_unsatisfied(entries: list[dict], written: set[str],
                    harness: str, scope: str) -> list[tuple[str, str]]:
    """The (name, requirement) pairs a run just left unsatisfied (SPEC item 16.11).

    A requirement counts when, in this harness and scope, the run wrote
    its holder entry, or wrote the skill it names, and no entry there
    satisfies it.
    """
    found = []
    for entry in entries:
        if (entry.get("harness"), entry.get("scope")) != (harness, scope):
            continue
        holder_written = entry.get("id") in written
        for text in entry.get("dependencies") or ():
            for requirement in parsed_or_none([text]):
                if requirement.id not in written and not holder_written:
                    continue
                satisfied = any(
                    other.get("id") == requirement.id
                    and requirement.satisfied_by(str(other.get("version")))
                    for other in entries
                    if (other.get("harness"), other.get("scope")) == (harness, scope))
                if not satisfied and (entry.get("name"), text) not in found:
                    found.append((entry.get("name"), text))
    return found


def closure(texts, lookup) -> list[str]:
    """Every id an install would add, dependencies first (SPEC items 3.6, 16.5.3).

    `lookup(id)` returns (canonical id, dependency texts) or None when
    unknown; an unknown id is still listed, its own dependencies are not.
    """
    order: list[str] = []
    seen: set[str] = set()

    def visit(dependency_texts) -> None:
        for requirement in sorted(parsed_or_none(dependency_texts), key=_by_name):
            found = lookup(requirement.id)
            skill_id = found[0] if found else requirement.id
            if skill_id in seen:
                continue
            seen.add(skill_id)
            if found:
                visit(found[1] or ())
            order.append(skill_id)

    visit(texts)
    return order
