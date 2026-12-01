"""phronesis --update: upgrade phronesis with the tool that installed it.

Spec: SPEC item 3.12. Plan: skills plan section 14, the same design as
daedalus SPEC item 3.15. Detection is pure: it takes
the install facts as arguments, so tests fake them. ``current_plan`` is
the one place that reads the real facts.
"""
from __future__ import annotations

import codecs
import dataclasses
import importlib.metadata
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from collections.abc import Callable

from phronesis import REPO_ROOT
from phronesis import version as cli_version

DISTRIBUTION = "phronesis"
HINT = "installed skills are not updated; run 'phronesis update'"
EXIT_OK = 0
EXIT_USAGE = 2
EXIT_NO_TOOL = 3
EXIT_FAILED = 4
CERT_ERROR_MARK = "invalid peer certificate"
LOCKED_MARKS = ("Failed to install entrypoint", "os error 32")
LOCKED_NOTE = ("note: uv could not replace the running phronesis.exe; the package "
               "is updated and the current launcher keeps working")
SYSTEM_CERTS = "--system-certs"
CERT_WARNING = ("warning: uv could not verify a TLS certificate; retrying "
                "with --system-certs (the Windows certificate store)")


@dataclasses.dataclass(frozen=True)
class Plan:
    """What --update does for this install.

    Attributes:
        method: checkout, uv, pipx, or other.
        command: argv to run, or None when nothing runs.
        message: the line printed for checkout and other installs.
        exit_code: exit status when command is None.
    """

    method: str
    command: list[str] | None
    message: str = ""
    exit_code: int = EXIT_OK


def _under(prefix, base) -> bool:
    """True when prefix is inside base (both resolved)."""
    return pathlib.Path(prefix).resolve().is_relative_to(pathlib.Path(base).resolve())


def _checkout_path(direct_url: dict) -> str:
    """The checkout path named by a file:// URL, else the running checkout."""
    url = direct_url.get("url", "")
    if url.startswith("file:"):
        return urllib.request.url2pathname(urllib.parse.urlsplit(url).path)
    return str(REPO_ROOT)


def detect(prefix, direct_url: dict | None, uv_tool_dir, pipx_venvs) -> Plan:
    """Choose the update method (SPEC item 3.12.1).

    Args:
        prefix: sys.prefix of the running phronesis.
        direct_url: parsed direct_url.json of phronesis, or None.
        uv_tool_dir: output of ``uv tool dir``, or None.
        pipx_venvs: PIPX_LOCAL_VENVS, or None.

    Returns:
        The Plan to run or report.
    """
    direct_url = direct_url or {}
    url = direct_url.get("url", "")
    if direct_url.get("dir_info", {}).get("editable") or url.startswith("file:"):
        return Plan("checkout", None,
                    f"phronesis runs from a checkout at {_checkout_path(direct_url)}; "
                    "update it with git pull")
    if uv_tool_dir is not None and _under(prefix, uv_tool_dir):
        return Plan("uv", ["uv", "tool", "upgrade", DISTRIBUTION])
    if pipx_venvs is not None and _under(prefix, pipx_venvs):
        if "vcs_info" in direct_url:
            return Plan("pipx", ["pipx", "install", "--force", url])
        return Plan("pipx", ["pipx", "upgrade", DISTRIBUTION])
    return Plan("other", None,
                "phronesis was not installed by uv or pipx; upgrade it with "
                f"pip install --upgrade {DISTRIBUTION}", EXIT_NO_TOOL)


def read_direct_url() -> dict | None:
    """The parsed direct_url.json of phronesis, or None."""
    try:
        text = importlib.metadata.distribution(DISTRIBUTION).read_text("direct_url.json")
    except importlib.metadata.PackageNotFoundError:
        return None
    return json.loads(text) if text else None


def _ask_path(argv: list[str]) -> pathlib.Path | None:
    """Run a tool that prints one path; None when it is missing or fails."""
    try:
        done = subprocess.run(argv, capture_output=True, text=True, check=False)
    except OSError:
        return None
    text = done.stdout.strip()
    return pathlib.Path(text) if done.returncode == 0 and text else None


def current_plan() -> Plan:
    """Detect from the real install: sys.prefix, direct_url.json, uv, pipx."""
    return detect(sys.prefix, read_direct_url(),
                  _ask_path(["uv", "tool", "dir"]),
                  _ask_path(["pipx", "environment", "--value", "PIPX_LOCAL_VENVS"]))


def parse_version_line(text: str) -> str:
    """The version from a 'phronesis X' line."""
    return text.strip().split()[-1]


def fresh_version() -> str:
    """Version as a new process reads it, after the upgrade replaced the code."""
    done = subprocess.run([sys.executable, "-m", "phronesis", "--version"],
                          capture_output=True, text=True, check=False)
    return parse_version_line(done.stdout)


def stream_output(command: list[str]) -> tuple[int, str]:
    """Run command, echo its output as it comes, and return (code, output)."""
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    kept = []
    with subprocess.Popen(command, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as proc:
        for chunk in iter(lambda: proc.stdout.read1(4096), b""):
            text = decoder.decode(chunk)
            sys.stdout.write(text)
            sys.stdout.flush()
            kept.append(text)
        tail = decoder.decode(b"", final=True)
        sys.stdout.write(tail)
        kept.append(tail)
        return proc.wait(), "".join(kept)


def should_retry_with_system_certs(command: list[str], returncode: int,
                                   output: str) -> bool:
    """A uv command failed on an unverified TLS certificate (item 3.12.8)."""
    return (returncode != 0 and command[:1] == ["uv"]
            and SYSTEM_CERTS not in command and CERT_ERROR_MARK in output)


def run_windows_command(command: list[str], stream) -> tuple[int, list[str], str]:
    """Run command, retrying once with --system-certs on a TLS error (3.12.8).

    Returns:
        (exit code, command, and output of the last run).
    """
    returncode, output = stream(command)
    if should_retry_with_system_certs(command, returncode, output):
        print(CERT_WARNING)
        command = [*command, SYSTEM_CERTS]
        print(f"running: {shlex.join(command)}")
        returncode, output = stream(command)
    return returncode, command, output


def launcher_was_locked(output: str) -> bool:
    """uv upgraded the package but could not copy over phronesis.exe (3.12.7)."""
    return all(mark in output for mark in LOCKED_MARKS)


def report(returncode: int, shown: str, old: str,
           fresh_version_of: Callable[[], str], locked: bool = False) -> int:
    """Print the outcome of the upgrade command (items 3.12.3, 3.12.5, 3.12.7)."""
    new = None
    if returncode != 0 and locked:
        new = fresh_version_of()
        if new != old:
            print(LOCKED_NOTE)
            returncode = 0
    if returncode != 0:
        print(f"upgrade failed with exit {returncode}; run it by hand: {shown}")
        return EXIT_FAILED
    new = fresh_version_of() if new is None else new
    if new == old:
        print(f"phronesis {new} is already up to date")
    else:
        print(f"phronesis updated {old} -> {new}")
    print(HINT)
    return EXIT_OK


def run(dry_run: bool, *, plan: Plan | None = None,
        which=shutil.which, call=subprocess.run,
        version_of: Callable[[], str] | None = None,
        fresh_version_of: Callable[[], str] = fresh_version,
        windows: bool | None = None, stream=stream_output) -> int:
    """Run phronesis --update (SPEC item 3.12).

    Args:
        dry_run: print the method and command, run nothing.
        plan: the detected plan; detected from the install when None.
        which: shutil.which stand-in.
        call: subprocess.run stand-in.
        version_of: the running version; cli_version when None.
        fresh_version_of: the version a new process reads.
        windows: stream the output for items 3.12.7 and 3.12.8;
            os.name == "nt" when None.
        stream: stream_output stand-in (Windows: echo and keep output).

    Returns:
        The exit code (0, 3, or 4).
    """
    plan = plan or current_plan()
    if plan.command is None:
        print(plan.message)
        return plan.exit_code
    tool = plan.command[0]
    if which(tool) is None:
        print(f"{tool} is needed to update phronesis but is not on PATH")
        return EXIT_NO_TOOL
    shown = shlex.join(plan.command)
    if dry_run:
        print(f"method: {plan.method}")
        print(f"would run: {shown}")
        return EXIT_OK
    old = (version_of or cli_version)()
    print(f"phronesis {old}")
    on_windows = os.name == "nt" if windows is None else windows
    print(f"running: {shown}")
    locked = False
    if on_windows:
        returncode, ran, output = run_windows_command(plan.command, stream)
        shown = shlex.join(ran)
        locked = launcher_was_locked(output)
    else:
        returncode = call(plan.command, check=False).returncode
    return report(returncode, shown, old, fresh_version_of, locked)
