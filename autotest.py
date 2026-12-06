"""Run every phronesis check: sanity, the daedalus linter, frontmatter, and pytest.

Single entry point for local runs and CI. The lint checks (Python syntax
and style, shell scripts, markdown) are the daedalus linter's ``all``
run over the whole repository (SPEC 9.7).

Usage:
    .venv/bin/python autotest.py               # every check
    .venv/bin/python autotest.py frontmatter   # only the named checks
"""
import argparse
import concurrent.futures
import fnmatch
import json
import logging
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

import yaml
from daedalus.linter import api as linter_api
from daedalus.linter.base import LinterError
from daedalus.linter.report import format_all

from phronesis import dependencies

logger = logging.getLogger(__name__)

REPO_ROOT = pathlib.Path(__file__).resolve().parent
SKILL_ROOT = REPO_ROOT / "skill"
SKIP_DIRS = frozenset({
    ".git", ".venv", "venv", ".cache", ".pytest_cache", ".ruff_cache",
    "__pycache__", "htmlcov", "node_modules", "build", "dist",
})
CRLF_SUFFIXES = (".bat",)
VERSION = re.compile(r"^\d+\.\d+\.\d+$")
CATEGORY = re.compile(r"^[a-z][a-z0-9-]*$")
README_ROW = re.compile(r"^\| \[(?P<name>[^\]]+)\]\([^)]*\) \| (?P<version>[^ |]+) \|")
SAMPLE_ROW = re.compile(r"^\s*(?P<name>[\w-]+)\s+builtin\.(?P=name)\s+"
                        r"(?P<version>\d+\.\d+\.\d+)\b")
PRIVATE_KEY = re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----")
FRONTMATTER_KEYS = ("name", "version", "description", "category")
MAX_FILE_SIZE = 2_000_000
MIN_COVERAGE_PERCENT = 90
# per-module floors: the modules that run rmtree and write user state (audit 5.2.5)
MODULE_COVERAGE_FLOOR = {"cli.py": 90, "sources.py": 90}


def iter_files(root: pathlib.Path, suffixes: tuple[str, ...]) -> list[pathlib.Path]:
    """List files under root with a suffix, skipping SKIP_DIRS."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in SKIP_DIRS]
        found.extend(pathlib.Path(dirpath, name) for name in filenames
                     if pathlib.Path(name).suffix in suffixes)
    return sorted(found)


def run_linter(root: pathlib.Path = REPO_ROOT) -> int:
    """Lint the whole repository with the daedalus linter, every check (SPEC 9.7).

    Runs ``daedalus.linter.api.run("all")`` in process; the settings come
    from ``daedalus-lint.json`` at the root. The report is printed the
    way ``daedalus linter all`` prints it.

    Args:
        root: repository root to lint.

    Returns:
        The number of checks with an error violation, or 1 when the
        linter itself fails (a broken settings file, a tool error).
    """
    try:
        result = linter_api.run("all", [root])
    except LinterError as error:
        logger.error(" [FAIL] linter: %s", error)
        return 1
    print(format_all(result))
    return len(result.failing)


def parse_frontmatter(path: pathlib.Path) -> dict | None:
    """Return the YAML front matter of a markdown file, or None."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    try:
        end = lines[1:].index("---") + 1
        data = yaml.safe_load("\n".join(lines[1:end]))
    except ValueError:
        return None
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else None


def check_frontmatter(path: pathlib.Path) -> int:
    """Check skill/<name>/SKILL.md front matter keys, name, and version."""
    errors = 0
    data = parse_frontmatter(path)
    if data is None:
        logger.error(" [FAIL] frontmatter %s: no '---' fenced YAML header", path)
        return 1
    for key in FRONTMATTER_KEYS:
        if not data.get(key):
            logger.error(" [FAIL] frontmatter %s: missing key '%s'", path, key)
            errors += 1
    if data.get("name") != path.parent.name:
        logger.error(" [FAIL] frontmatter %s: name '%s' != directory '%s'",
                     path, data.get("name"), path.parent.name)
        errors += 1
    if not VERSION.match(str(data.get("version", ""))):
        logger.error(" [FAIL] frontmatter %s: version '%s' is not x.y.z",
                     path, data.get("version"))
        errors += 1
    if not CATEGORY.match(str(data.get("category", ""))):
        logger.error(" [FAIL] frontmatter %s: category '%s' is not kebab",
                     path, data.get("category"))
        errors += 1
    return errors


def check_skills_dir() -> int:
    """Every skill/<name>/ directory must contain SKILL.md and MEMORIES.md."""
    errors = 0
    for entry in sorted(SKILL_ROOT.iterdir()) if SKILL_ROOT.is_dir() else []:
        if entry.is_dir():
            for required in ("SKILL.md", "MEMORIES.md"):
                if not (entry / required).is_file():
                    logger.error(" [FAIL] skill '%s' has no %s", entry.name, required)
                    errors += 1
    return errors


def check_line_ending(path: pathlib.Path) -> int:
    """Text files must be LF, CRLF_SUFFIXES files CRLF; binary files are skipped."""
    data = path.read_bytes()
    if b"\0" in data:
        return 0
    if path.suffix.lower() in CRLF_SUFFIXES:
        if b"\n" not in data.replace(b"\r\n", b""):
            return 0
        logger.error(" [FAIL] %s needs CRLF line endings (cmd.exe)", path)
        return 1
    if b"\r" not in data:
        return 0
    logger.error(" [FAIL] CRLF line endings: %s", path)
    return 1


def check_private_key(path: pathlib.Path) -> int:
    """Return 1 when the file contains a PEM or OpenSSH private key."""
    if PRIVATE_KEY.search(path.read_bytes()) is None:
        return 0
    logger.error(" [FAIL] private key must not be committed: %s", path)
    return 1


def check_file_size(path: pathlib.Path) -> int:
    """Return 1 when the file is larger than MAX_FILE_SIZE bytes."""
    size = path.stat().st_size
    if size <= MAX_FILE_SIZE:
        return 0
    logger.error(" [FAIL] %s is %d bytes (limit %d)", path, size, MAX_FILE_SIZE)
    return 1


def run_sanity() -> int:
    """Line endings, private keys, and file size on every repo file."""
    checks = (check_line_ending, check_private_key, check_file_size)
    all_files = iter_files(REPO_ROOT, ("",))
    return sum(check(path) for path in all_files for check in checks)


def run_frontmatter() -> int:
    """Front matter and SKILL.md presence checks on every skill."""
    if not SKILL_ROOT.is_dir():
        return 0
    skills = sorted(SKILL_ROOT.glob("*/SKILL.md"))
    return check_skills_dir() + sum(check_frontmatter(path) for path in skills)


def dependency_problems(front: dict, name: str, feed_rows: dict) -> list[str]:
    """Bundled `dependencies` that do not parse, are not bundled, or are not met (SPEC 16.10)."""
    try:
        texts = dependencies.validate(front.get("dependencies"), name)
        dependencies.check_not_self(f"builtin.{name}", name, texts)
    except dependencies.InvalidDependency as error:
        return [str(error)]
    problems = []
    for text in texts:
        requirement = dependencies.parse(text)
        group, _, other = requirement.id.partition(".")
        other_md = SKILL_ROOT / other / "SKILL.md"
        if group != "builtin" or other not in feed_rows or not other_md.is_file():
            problems.append(f"dependency {text!r} is not in the builtin feed")
            continue
        version = str((parse_frontmatter(other_md) or {}).get("version"))
        if not requirement.satisfied_by(version):
            problems.append(f"dependency {text!r} is not met by the bundled {version}")
    return problems


def doc_version_problems(versions: dict[str, str], readme: str, spec: str) -> list[str]:
    """Doc rows whose version differs from the skill's front matter (SPEC 9.3.1).

    Checks the README bundled-skills table and the sample table rows of the
    README and SPEC that name a bundled skill; other rows are ignored.
    """
    problems = []
    for label, text in (("README", readme), ("SPEC", spec)):
        for line in text.splitlines():
            match = SAMPLE_ROW.match(line)
            if label == "README":
                match = match or README_ROW.match(line)
            if match and versions.get(match["name"], match["version"]) != match["version"]:
                problems.append(f"{label} shows {match['name']} {match['version']}, "
                                f"the SKILL.md says {versions[match['name']]}")
    return problems


def check_builtin_feed() -> int:
    """The packaged builtin feed matches the bundle exactly (SPEC 14.7)."""
    if not SKILL_ROOT.is_dir():
        return 0
    feed_path = SKILL_ROOT / "builtin.json"
    if not feed_path.is_file():
        logger.error(" [FAIL] builtin_feed %s: missing", feed_path)
        return 1
    try:
        data = json.loads(feed_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        logger.error(" [FAIL] builtin_feed %s: %s", feed_path, error)
        return 1
    entries = data.get("skills") if isinstance(data, dict) else None
    if not isinstance(entries, list) or data.get("source") != "builtin":
        logger.error(" [FAIL] builtin_feed %s: expected source 'builtin' "
                     "with a 'skills' list", feed_path)
        return 1
    by_name = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
            logger.error(" [FAIL] builtin_feed %s: entry %r has no name",
                         feed_path, entry)
            return 1
        if by_name.setdefault(entry["name"], entry) is not entry:
            logger.error(" [FAIL] builtin_feed %s: duplicate entry %r",
                         feed_path, entry["name"])
            return 1
    errors = 0
    versions = {}
    docs = {}
    for label in ("README", "SPEC"):
        doc = SKILL_ROOT.parent / f"{label}.md"
        docs[label] = doc.read_text(encoding="utf-8") if doc.is_file() else ""
    disks = sorted(path.parent for path in SKILL_ROOT.glob("*/SKILL.md"))
    disk_names = {d.name for d in disks}
    for name in sorted(set(by_name) | disk_names):
        entry = by_name.get(name)
        skill_md = SKILL_ROOT / name / "SKILL.md"
        front = parse_frontmatter(skill_md) if skill_md.is_file() else None
        if entry is None:
            logger.error(" [FAIL] builtin_feed: skill %s has no feed row",
                         name)
            errors += 1
            continue
        if front is None:
            logger.error(" [FAIL] builtin_feed: feed row %s has no skill", name)
            errors += 1
            continue
        versions[name] = str(front["version"])
        install = entry.get("install")
        problems = []
        if "version" in entry:
            problems.append("carries a version key (14.2.1)")
        if entry.get("id") != f"builtin.{name}":
            problems.append(f"id {entry.get('id')!r} is not builtin.{name!r}")
        if entry.get("description") != str(front["description"]):
            problems.append("description does not match the SKILL.md")
        if entry.get("category") != str(front["category"]):
            problems.append("category does not match the SKILL.md")
        if not (isinstance(install, dict)
                and install.get("type") == "local"
                and install.get("path") == name):
            problems.append("install is not a local path to the skill")
        files = entry.get("files")
        elements = []
        for element in files if isinstance(files, list) else []:
            if isinstance(element, str):
                elements.append((element, False))
            elif isinstance(element, dict) and isinstance(
                    element.get("pattern"), str):
                elements.append((element["pattern"],
                                 element.get("protected") is True))
        if not any(fnmatch.fnmatch("SKILL.md", pattern) and not protected
                   for pattern, protected in elements):
            problems.append("no unprotected pattern includes SKILL.md "
                            "(SPEC item 14.2.1)")
        if not any(protected
                   and fnmatch.fnmatch("MEMORIES.md", pattern)
                   for pattern, protected in elements):
            problems.append("no protected pattern covers the MEMORIES.md "
                            "template (SPEC items 4.7, 14.2.1)")
        problems.extend(dependency_problems(front, name, by_name))
        for problem in problems:
            logger.error(" [FAIL] builtin_feed %s: %s", name, problem)
            errors += 1
    for problem in doc_version_problems(versions, docs["README"], docs["SPEC"]):
        logger.error(" [FAIL] builtin_feed: %s", problem)
        errors += 1
    return errors


def check_module_coverage(report: pathlib.Path) -> int:
    """Each floored module meets its own coverage floor, from the JSON report."""
    files = json.loads(report.read_text(encoding="utf-8"))["files"]
    errors = 0
    for module, floor in MODULE_COVERAGE_FLOOR.items():
        matches = [data for path, data in files.items()
                   if pathlib.PurePosixPath(path).name == module]
        if not matches:
            logger.error(" [FAIL] coverage: %s not measured", module)
            errors += 1
            continue
        percent = matches[0]["summary"]["percent_covered"]
        if percent < floor:
            logger.error(" [FAIL] coverage: %s at %.1f%%, floor %d%%",
                         module, percent, floor)
            errors += 1
    return errors


def run_pytest() -> int:
    """Run pytest in a subprocess so coverage is not skewed by imports here.

    The total floor and the per-module floors both apply.
    """
    with tempfile.TemporaryDirectory() as scratch:
        report = pathlib.Path(scratch) / "coverage.json"
        cmd = [sys.executable, "-m", "pytest", "--cov-report=term-missing:skip-covered",
               f"--cov-report=json:{report}",
               f"--cov-fail-under={MIN_COVERAGE_PERCENT}", "--cov=phronesis"]
        code = subprocess.run(cmd, cwd=REPO_ROOT, check=False).returncode
        if code != 0:
            return code
        return check_module_coverage(report)


def all_checks() -> dict:
    """The checks by name, in run order."""
    return {
        "sanity": run_sanity,
        "linter": run_linter,
        "frontmatter": run_frontmatter,
        "builtin_feed": check_builtin_feed,
        "pytest": run_pytest,
    }


def timed(check) -> tuple[int, float]:
    """Run a check and return its error count and elapsed seconds."""
    start = time.monotonic()
    return check(), time.monotonic() - start


def main(names: list[str]) -> int:
    """Run the named checks in parallel, print a summary, return 1 on any failure."""
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = {name: executor.submit(timed, all_checks()[name]) for name in names}
        results = {name: future.result() for name, future in futures.items()}
    print("\n########################################")
    print("autotest results")
    print("########################################")
    for name, (errors, elapsed) in results.items():
        print(f"[ {'PASS' if errors == 0 else 'FAIL'} ] {elapsed:6.2f}s {name}")
    return int(any(errors != 0 for errors, _ in results.values()))


def run_from_command_line() -> int:
    """Parse the check names, then run them."""
    table = all_checks()
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("checks", nargs="*", metavar="CHECK",
                        help=f"checks to run (default: all): {', '.join(table)}")
    selected = parser.parse_args().checks or list(table)
    unknown = sorted(set(selected) - set(table))
    if unknown:
        parser.error(f"unknown check(s): {', '.join(unknown)}")
    logging.basicConfig(level=logging.INFO, format="%(levelname)-5s %(message)s")
    return main(selected)


if __name__ == "__main__":
    sys.exit(run_from_command_line())
