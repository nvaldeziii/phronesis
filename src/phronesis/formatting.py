"""Table rendering for the skills list (SPEC items 3.3.1 to 3.3.5).

Pure functions: no I/O, so the tests drive them with fixed widths.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import textwrap

VERSION_COLUMN_MIN_WIDTH = 7
DESCRIPTION_INDENT = " " * 8
MIN_WRAP_WIDTH = 40
FALLBACK_WRAP_WIDTH = 80
ELLIPSIS = "..."

NAME_COLOR = "\033[32m"
VERSION_COLOR = "\033[33m"
CATEGORY_COLOR = "\033[94m"
DIM_COLOR = "\033[2m"
RESET = "\033[0m"
REQUIRES_LABEL = "requires:"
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


def format_list(version_line: str, skills: list) -> str:
    """Version line, then the table with wrapped descriptions (SPEC item 3.3)."""
    lines = [version_line]
    if not skills:
        return lines[0]
    lines.append("")
    entries = sorted(skills, key=lambda skill: skill.name)
    name_width = column(["skill", *[s.name for s in entries]])
    id_width = column(["id", *[s.id for s in entries]])
    version_width = column(["version", *[s.version for s in entries]], VERSION_COLUMN_MIN_WIDTH)
    category_width = column(["category", *[s.category for s in entries]])
    source_width = column(["source", *[s.source for s in entries]])
    lines.append(f"{'skill':<{name_width}}  {'id':<{id_width}}"
                 f"  {'version':<{version_width}}"
                 f"  {'category':<{category_width}}"
                 f"  {'source':<{source_width}}")
    lines.append(f"{'-' * name_width}  {'-' * id_width}"
                 f"  {'-' * version_width}"
                 f"  {'-' * category_width}  {'-' * source_width}")
    width = wrap_width()
    for skill in entries:
        lines.append("  ".join([
            cell(skill.name, name_width, NAME_COLOR),
            cell(skill.id, id_width),
            cell(skill.version, version_width, VERSION_COLOR),
            cell(skill.category, category_width, CATEGORY_COLOR),
            cell(skill.source, source_width),
        ]))
        if hasattr(skill, "install_lines"):  # list rows: one line per install
            lines.extend(skill.install_lines(width))
        else:
            lines.extend(wrapped_description(skill.description, width))
        lines.extend(requires_lines(getattr(skill, "dependencies", ()), width))
    return "\n".join(lines)
