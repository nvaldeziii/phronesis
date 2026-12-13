"""Table rendering for the skills list (SPEC items 3.3.1 to 3.3.7).

Pure functions: no I/O, so the tests drive them with fixed widths.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import textwrap

from phronesis import dependencies

VERSION_COLUMN_MIN_WIDTH = 7
DESCRIPTION_INDENT = " " * 8
MIN_WRAP_WIDTH = 40
FALLBACK_WRAP_WIDTH = 80
MIN_REQUIRES_COLUMN = 8
ELLIPSIS = "..."

NAME_COLOR = "\033[32m"
VERSION_COLOR = "\033[33m"
CATEGORY_COLOR = "\033[94m"
DIM_COLOR = "\033[2m"
GRAY_COLOR = "\033[90m"
RESET = "\033[0m"
REQUIRES_LABEL = "requires:"
REQUIRES_HEADER = "requires"
REQUIRES_INDENT = " " * (len(DESCRIPTION_INDENT) + len(REQUIRES_LABEL) + 1)
REQUIRED_ID = re.compile(r"(?<![\w.<>=!~-])[a-z0-9][a-z0-9-]*\.[a-z0-9][a-z0-9-]*(?=[<>=!~,\s]|$)")


def colors_enabled(stream=None) -> bool:
    """NO_COLOR unset/empty and (FORCE_COLOR or a terminal): SPEC item 3.3.5."""
    stream = sys.stdout if stream is None else stream
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return stream.isatty()


def wrap_width() -> int:
    """The terminal width, at least MIN, FALLBACK when unknowable (SPEC item 3.3.4)."""
    return max(MIN_WRAP_WIDTH, shutil.get_terminal_size().columns or FALLBACK_WRAP_WIDTH)


def colorize(text: str, color: str) -> str:
    """One colored string when enabled; plain text otherwise (SPEC item 6.14)."""
    if color and colors_enabled():
        return f"{color}{text}{RESET}"
    return text


def cell(text: str, width: int, color: str = "") -> str:
    """One left-aligned table cell, colored when enabled (SPEC items 3.3.2, 3.3.5)."""
    padded = f"{text:<{width}}"
    if color and colors_enabled():
        return f"{color}{padded}{RESET}"
    return padded


def column(items: list[str], minimum: int = 1) -> int:
    """Widest cell with the header included, floored at minimum (SPEC item 3.3.2)."""
    return max([minimum, *(len(item) for item in items)])


def fit_install_line(line: str, width: int) -> str:
    """One install line cut to the width: its path loses the front, keeping the end.

    The line reads "<harness> <version> <path>"; the path is the last token.
    A path that still does not fit keeps its last segments after "...".
    """
    room = width - len(DESCRIPTION_INDENT)
    if len(line) <= room:
        return line
    head, _, path = line.rpartition(" ")
    keep = room - len(head) - 1 - len(ELLIPSIS)
    if not head or keep <= 0:
        return line[:room]
    tail = path[-keep:]
    if "/" in tail:  # start the kept part at a path separator, as in .../.claude/...
        tail = tail[tail.index("/"):]
    return f"{head} {ELLIPSIS}{tail}"


def gray_lines(lines: list[str]) -> list[str]:
    """Detail lines gray after their indent, so the rows stand out (SPEC item 3.3.5)."""
    out = []
    for line in lines:
        text = line.lstrip(" ")
        out.append(line[:len(line) - len(text)] + colorize(text, GRAY_COLOR))
    return out


def wrapped_description(description: str, width: int) -> list[str]:
    """Description wrapped to width, indented 8 (SPEC item 3.3.4)."""
    wrapper = textwrap.TextWrapper(width=max(width, MIN_WRAP_WIDTH),
                                   break_long_words=False, break_on_hyphens=False,
                                   initial_indent=DESCRIPTION_INDENT,
                                   subsequent_indent=DESCRIPTION_INDENT)
    return wrapper.wrap(description)


def requires_lines(dependencies, width: int) -> list[str]:
    """The `requires:` line of a table row, wrapped (SPEC items 3.3.6, 3.3.7).

    A tuple lists its requirements (nothing when empty), None shows `-`
    (not known until fetched), and "?" shows `?` (an unparseable key).
    """
    if dependencies is None:
        listing = "-"
    elif dependencies == "?":
        listing = "?"
    elif dependencies:
        listing = ", ".join(dependencies)
    else:
        return []
    wrapper = textwrap.TextWrapper(width=max(width, MIN_WRAP_WIDTH),
                                   break_long_words=False, break_on_hyphens=False,
                                   initial_indent=DESCRIPTION_INDENT,
                                   subsequent_indent=REQUIRES_INDENT)
    lines = wrapper.wrap(f"{REQUIRES_LABEL} {listing}")
    if colors_enabled():
        lines[0] = lines[0].replace(
            REQUIRES_LABEL, f"{DIM_COLOR}{REQUIRES_LABEL}{RESET}", 1)
        lines = [REQUIRED_ID.sub(lambda m: f"{NAME_COLOR}{m.group(0)}{RESET}", line)
                 for line in lines]
    return lines


def dependency_names(deps) -> str:
    """The `requires` column cell: the names, no version pins (SPEC item 3.3.6).

    A tuple lists its names (nothing when empty), None shows `-`
    (not known until fetched), and "?" shows `?` (an unparseable key).
    """
    if deps is None:
        return "-"
    if deps == "?":
        return "?"
    names: list[str] = []
    for text in deps:
        try:
            requirement = dependencies.parse(text)
        except dependencies.InvalidRequirement:
            name = str(text).strip()
        else:
            name = requirement.id.partition(".")[2] or requirement.id
        if name and name not in names:
            names.append(name)
    return ", ".join(names)


def requires_cell_lines(text: str, width: int) -> list[str]:
    """The requires cell, wrapped to the column width; a lone long name is cut."""
    if len(text) <= width:
        return [text]
    wrapper = textwrap.TextWrapper(width=width, break_long_words=False,
                                   break_on_hyphens=False)
    parts = wrapper.wrap(text)
    return [part if len(part) <= width
            else part[:width - len(ELLIPSIS)] + ELLIPSIS for part in parts]


def source_cell(skill) -> str:
    """The source of a row, shown only when it is not the id's group (SPEC item 6.17)."""
    group = skill.id.partition(".")[0] if "." in skill.id else ""
    return skill.source if skill.source != group else ""


def id_cell(skill_id: str, width: int) -> str:
    """The id cell: the group plain, the skill-name part green (SPEC item 3.3.5)."""
    if not colors_enabled():
        return f"{skill_id:<{width}}"
    group, dot, name = skill_id.partition(".")
    if not dot or not name:  # a bare id is all name
        return colorize(f"{skill_id:<{width}}", NAME_COLOR)
    return f"{group}.{NAME_COLOR}{name:<{width - len(group) - 1}}{RESET}"


def format_list(version_line: str, skills: list, *,
                requires_line: bool = False) -> str:
    """Version line, then the table with wrapped descriptions (SPEC item 3.3).

    The dependencies are a `requires` column of names. `requires_line`
    (the `show` verb) keeps the wrapped `requires:` line of full
    requirement strings under the row instead (SPEC items 3.3.6, 3.6).
    """
    lines = [version_line]
    if not skills:
        return lines[0]
    lines.append("")
    entries = sorted(skills, key=lambda skill: skill.name)
    width = wrap_width()
    id_width = column(["id", *[s.id for s in entries]])
    version_width = column(["version", *[s.version for s in entries]],
                           VERSION_COLUMN_MIN_WIDTH)
    category_width = column(["category", *[s.category for s in entries]])
    sources = [source_cell(skill) for skill in entries]
    show_source = any(sources)
    source_width = column(["source", *sources]) if show_source else 0
    fixed = (id_width + 2 + version_width + 2 + category_width
             + (2 + source_width if show_source else 0))
    headers = [f"{'id':<{id_width}}", f"{'version':<{version_width}}",
               f"{'category':<{category_width}}"]
    rules = ["-" * id_width, "-" * version_width, "-" * category_width]
    if show_source:
        headers.append(f"{'source':<{source_width}}")
        rules.append("-" * source_width)
    cells: list[str | None] = [None] * len(entries)
    requires_width = 0
    if not requires_line:
        cells = [dependency_names(getattr(skill, "dependencies", ()))
                 for skill in entries]
        if any(cells):
            available = width - fixed - 2
            if available >= MIN_REQUIRES_COLUMN:
                requires_width = min(column([REQUIRES_HEADER, *cells],
                                             MIN_REQUIRES_COLUMN), available)
                headers.append(f"{REQUIRES_HEADER:<{requires_width}}")
                rules.append("-" * requires_width)
            else:  # too narrow for a column: the wrapped line instead
                requires_width = 0
                cells = [None] * len(entries)
    lines.append("  ".join(headers).rstrip())
    lines.append("  ".join(rules))
    for skill, cell_text in zip(entries, cells):
        row = [id_cell(skill.id, id_width),
               cell(skill.version, version_width, VERSION_COLOR),
               cell(skill.category, category_width, CATEGORY_COLOR)]
        if show_source:
            row.append(cell(source_cell(skill), source_width))
        tail: list[str] = []
        if requires_width:
            parts = requires_cell_lines(cell_text, requires_width)
            row.append(colorize(parts[0], NAME_COLOR))
            indent = " " * (fixed + 2)
            tail = [indent + colorize(part, NAME_COLOR)
                    for part in parts[1:]]
        lines.append("  ".join(row).rstrip())
        lines.extend(tail)
        if hasattr(skill, "install_lines"):  # list rows: one line per install
            lines.extend(gray_lines(skill.install_lines(width)))
        else:
            lines.extend(gray_lines(wrapped_description(skill.description, width)))
        if requires_line or not requires_width:
            lines.extend(requires_lines(getattr(skill, "dependencies", ()),
                                        width))
    return "\n".join(lines)
