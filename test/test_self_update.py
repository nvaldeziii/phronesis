"""phronesis --update: detection, the upgrade run, the Windows run and retry, usage.

Spec: SPEC item 3.12. Plan: skills plan section 14. Nothing here runs uv or
pipx; every external fact is passed in or faked.
"""
import pathlib
import sys

import pytest

from phronesis import REPO_ROOT, cli, self_update

UV_DIR = pathlib.Path("/home/u/.local/share/uv/tools")
PIPX_DIR = pathlib.Path("/home/u/.local/pipx/venvs")
UV_PREFIX = UV_DIR / "phronesis"
PIPX_PREFIX = PIPX_DIR / "phronesis"
OTHER_PREFIX = pathlib.Path("/usr")
GIT_URL = "git+https://gitea.example.com/nvaldez/phronesis.git"
UV_CMD = ["uv", "tool", "upgrade", "phronesis"]
ENTRYPOINT_LOCKED = (
    "Updated phronesis v0.38.0 -> v0.39.0\n"
    "error: Failed to upgrade phronesis\n"
    "  cause: Failed to install entrypoint\n"
    "  cause: failed to copy file from C:\\uv\\Scripts\\phronesis.exe to "
    "C:\\Users\\u\\.local\\bin\\phronesis.exe: The process cannot access the "
    "file because it is being used by another process. (os error 32)\n")
CERT_ERROR = ("error: Failed to upgrade phronesis\n"
              "  cause: invalid peer certificate: UnknownIssuer\n"
              "hint: Consider enabling use of system TLS certificates with "
              "the `--system-certs` command-line flag\n")


def plan_for(prefix, direct_url=None, uv_dir=UV_DIR, pipx_dir=PIPX_DIR):
    """Detect with the given facts."""
    return self_update.detect(prefix=prefix, direct_url=direct_url,
                              uv_tool_dir=uv_dir, pipx_venvs=pipx_dir)


def test_editable_checkout_runs_nothing():
    """dir_info.editable is a checkout: a git pull message, no command, exit 0."""
    plan = plan_for(OTHER_PREFIX, {"url": "file:///src/phronesis",
                                   "dir_info": {"editable": True}})
    assert plan.command is None
    assert plan.exit_code == 0
    assert "runs from a checkout at" in plan.message
    assert "update it with git pull" in plan.message


def test_file_url_is_a_checkout():
    """A file:// direct URL is a checkout even without dir_info."""
    plan = plan_for(UV_PREFIX, {"url": "file:///src/phronesis"})
    assert plan.method == "checkout"
    assert plan.command is None


def test_uv_tool_install_upgrades_with_uv():
    """sys.prefix under the uv tool dir runs uv tool upgrade."""
    plan = plan_for(UV_PREFIX, None)
    assert plan.method == "uv"
    assert plan.command == UV_CMD


def test_pipx_pypi_install_upgrades_with_pipx():
    """A PyPI install under pipx runs pipx upgrade."""
    plan = plan_for(PIPX_PREFIX, None)
    assert plan.method == "pipx"
    assert plan.command == ["pipx", "upgrade", "phronesis"]


def test_pipx_git_install_reinstalls_from_url():
    """A Git install under pipx re-runs pipx install --force on the URL."""
    plan = plan_for(PIPX_PREFIX, {"url": GIT_URL, "vcs_info": {"vcs": "git"}})
    assert plan.method == "pipx"
    assert plan.command == ["pipx", "install", "--force", GIT_URL]


def test_other_install_prints_the_command_and_exits_3():
    """pip or a system package: nothing runs, the user gets the command, exit 3."""
    plan = plan_for(OTHER_PREFIX, None)
    assert plan.method == "other"
    assert plan.command is None
    assert plan.exit_code == 3
    assert "pip install --upgrade phronesis" in plan.message


def test_prefix_must_be_under_the_tool_dir():
    """A uv tool dir that does not hold sys.prefix is not a uv install."""
    plan = plan_for(OTHER_PREFIX, None, uv_dir=UV_DIR)
    assert plan.method == "other"


def test_unknown_tool_dirs_fall_through():
    """No uv or pipx answer (None) means the other branch."""
    plan = plan_for(UV_PREFIX, None, uv_dir=None, pipx_dir=None)
    assert plan.method == "other"


def fake_version(values):
    """A version_of that returns the given values in order."""
    queue = list(values)
    return lambda *_args, **_kwargs: queue.pop(0)


def recording_call(returncode=0):
    """A subprocess.run stand-in that records argv and returns returncode."""
    calls = []

    def call(argv, **kwargs):
        calls.append((list(argv), kwargs))

        class Done:
            pass

        done = Done()
        done.returncode = returncode
        return done

    return call, calls


def always_on_path(_name):
    """shutil.which stand-in: every tool is found."""
    return f"/usr/bin/{_name}"


def test_dry_run_prints_method_and_command_and_runs_nothing(capsys):
    """--dry-run prints what would run and never calls the runner."""
    call, calls = recording_call()
    code = self_update.run(True, plan=plan_for(UV_PREFIX, None),
                           which=always_on_path, call=call)
    assert code == 0
    assert calls == []
    out = capsys.readouterr().out
    assert "method: uv" in out
    assert "would run: uv tool upgrade phronesis" in out


def test_missing_upgrade_tool_exits_3(capsys):
    """uv not on PATH: say which tool is needed, run nothing, exit 3."""
    call, calls = recording_call()
    code = self_update.run(False, plan=plan_for(UV_PREFIX, None),
                           which=lambda _name: None, call=call)
    assert code == 3
    assert calls == []
    assert "uv is needed" in capsys.readouterr().out


def test_update_prints_old_and_new_versions(capsys):
    """Old version, the command, then the new version from a fresh process."""
    call, calls = recording_call(0)
    code = self_update.run(False, plan=plan_for(UV_PREFIX, None),
                           which=always_on_path, call=call,
                           version_of=fake_version(["0.37.1"]),
                           fresh_version_of=lambda: "0.38.0", windows=False)
    assert code == 0
    assert calls[0][0] == UV_CMD
    out = capsys.readouterr().out
    assert "phronesis 0.37.1" in out
    assert "phronesis updated 0.37.1 -> 0.38.0" in out
    assert "installed skills are not updated; run 'phronesis update'" in out


def test_update_already_current(capsys):
    """Same version before and after: the up-to-date line."""
    call, _calls = recording_call(0)
    code = self_update.run(False, plan=plan_for(UV_PREFIX, None),
                           which=always_on_path, call=call,
                           version_of=fake_version(["0.38.0"]),
                           fresh_version_of=lambda: "0.38.0", windows=False)
    assert code == 0
    assert "phronesis 0.38.0 is already up to date" in capsys.readouterr().out


def test_failed_upgrade_exits_4_with_manual_command(capsys):
    """The upgrade command fails: its exit code and the manual command, exit 4."""
    call, _calls = recording_call(7)
    code = self_update.run(False, plan=plan_for(UV_PREFIX, None),
                           which=always_on_path, call=call,
                           version_of=fake_version(["0.37.1"]),
                           fresh_version_of=lambda: "0.38.0", windows=False)
    assert code == 4
    out = capsys.readouterr().out
    assert "exit 7" in out
    assert "uv tool upgrade phronesis" in out


def test_checkout_run_prints_message_and_exits_0(capsys):
    """A checkout never runs a command from --update."""
    call, calls = recording_call()
    plan = plan_for(OTHER_PREFIX, {"url": "file:///src/phronesis",
                                   "dir_info": {"editable": True}})
    assert self_update.run(False, plan=plan, which=always_on_path, call=call) == 0
    assert calls == []
    assert "git pull" in capsys.readouterr().out


def win_stream(results):
    """A stream(argv) stand-in returning (code, output) pairs in order."""
    seen = []
    queue = list(results)

    def stream(argv):
        seen.append(list(argv))
        return queue.pop(0)

    return stream, seen


def win_run(results, versions=("0.38.0", "0.39.0"), plan=None):
    """run() on Windows with streamed results; returns (code, argvs run)."""
    stream, seen = win_stream(results)
    call, calls = recording_call()
    code = self_update.run(False, plan=plan or plan_for(UV_PREFIX, None),
                           which=always_on_path, call=call,
                           version_of=fake_version([versions[0]]),
                           fresh_version_of=lambda: versions[1],
                           windows=True, stream=stream)
    assert calls == []  # Windows always streams
    return code, seen


def test_windows_runs_in_the_foreground(capsys):
    """Item 3.12.7: the command runs here and the versions are printed."""
    code, seen = win_run([(0, "")])
    assert code == 0
    assert seen == [UV_CMD]
    out = capsys.readouterr().out
    assert "running: uv tool upgrade phronesis" in out
    assert "phronesis updated 0.38.0 -> 0.39.0" in out
    assert "in use" not in out and "press Enter" not in out


def test_windows_locked_launcher_after_upgrade_is_success(capsys):
    """Item 3.12.7: only the launcher copy failed and the version moved."""
    code, _seen = win_run([(2, ENTRYPOINT_LOCKED)])
    assert code == 0
    out = capsys.readouterr().out
    assert ("note: uv could not replace the running phronesis.exe; the package "
            "is updated and the current launcher keeps working") in out
    assert "phronesis updated 0.38.0 -> 0.39.0" in out
    assert "upgrade failed" not in out


def test_windows_locked_launcher_without_new_version_fails(capsys):
    """Item 3.12.7: the same error but no version change is a failure."""
    code, _seen = win_run([(2, ENTRYPOINT_LOCKED)], versions=("0.38.0", "0.38.0"))
    assert code == 4
    out = capsys.readouterr().out
    assert "upgrade failed with exit 2" in out
    assert "note:" not in out


def test_windows_cert_retry_then_locked_launcher_is_success(capsys):
    """Items 3.12.7 and 3.12.8: retry, then the tolerated launcher error."""
    code, seen = win_run([(1, CERT_ERROR), (2, ENTRYPOINT_LOCKED)])
    assert code == 0
    assert seen == [UV_CMD, UV_CMD + ["--system-certs"]]
    out = capsys.readouterr().out
    assert "retrying with --system-certs" in out
    assert "phronesis updated 0.38.0 -> 0.39.0" in out


def test_windows_cert_retry_failure_names_the_retried_command(capsys):
    """Item 3.12.8: a failed retry prints the retried command."""
    code, seen = win_run([(1, CERT_ERROR), (1, CERT_ERROR)])
    assert code == 4
    assert len(seen) == 2
    assert ("run it by hand: uv tool upgrade phronesis --system-certs"
            in capsys.readouterr().out)


def test_windows_other_failure_is_not_retried(capsys):
    """Item 3.12.8: only the certificate error is retried."""
    code, seen = win_run([(1, "error: no such tool\n")])
    assert code == 4
    assert seen == [UV_CMD]


def test_windows_pipx_cert_error_is_not_retried():
    """Item 3.12.8: pipx has no --system-certs; no retry."""
    _code, seen = win_run([(1, CERT_ERROR)], plan=plan_for(PIPX_PREFIX, None))
    assert seen == [["pipx", "upgrade", "phronesis"]]


def test_stream_output_echoes_and_keeps_the_output(capsys):
    """Item 3.12.8: output is shown as it runs and returned."""
    code, text = self_update.stream_output(
        [sys.executable, "-c", "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)"])
    assert code == 3
    assert "out" in text and "err" in text
    shown = capsys.readouterr().out
    assert "out" in shown and "err" in shown


def test_parse_version_line():
    """The fresh process prints 'phronesis X'; X is the version."""
    assert self_update.parse_version_line("phronesis 0.21.0\n") == "0.21.0"


def test_update_hint_names_the_skill_verb(capsys):
    """Item 3.12.3: the last line points at phronesis update for skills."""
    call, _calls = recording_call(0)
    self_update.run(False, plan=plan_for(UV_PREFIX, None), which=always_on_path,
                    call=call, version_of=fake_version(["0.21.0"]),
                    fresh_version_of=lambda: "0.22.0", windows=False)
    assert ("installed skills are not updated; run 'phronesis update'"
            in capsys.readouterr().out)


@pytest.mark.parametrize("extra", [["update"], ["catalog"], ["--version"], ["--init"],
                                   ["--bashrc", "x"], ["--profile", "x"]])
def test_update_with_a_verb_or_other_flag_is_a_usage_error(extra, capsys):
    """Item 3.12.6: --update takes no verb and no other option, exit 2."""
    assert cli.main(["--update", *extra]) == 2
    assert "usage: phronesis --update [--dry-run]" in capsys.readouterr().err


def test_dry_run_alone_is_a_usage_error(capsys):
    """Item 3.12.6: --dry-run needs --init or --update."""
    assert cli.main(["--dry-run"]) == 2
    err = capsys.readouterr().err
    assert "--init" in err and "--update" in err


def test_retired_skill_update_flag_still_exits_2(capsys):
    """Item 3.2: <skill> --update is not the self-update."""
    assert cli.main(["memory", "--update"]) == 2


def test_update_dry_run_through_the_cli(monkeypatch, capsys):
    """phronesis --update --dry-run reaches the runner with the detected plan."""
    monkeypatch.setattr(self_update, "current_plan",
                        lambda: plan_for(UV_PREFIX, None))
    monkeypatch.setattr(self_update.shutil, "which", always_on_path)
    assert cli.main(["--update", "--dry-run"]) == 0
    assert "would run: uv tool upgrade phronesis" in capsys.readouterr().out


def test_update_help_lists_the_flag():
    """The parser knows the flag, so help and completion offer it (item 3.8)."""
    assert "--update" in cli.build_parser().format_help()


def test_repo_root_is_the_checkout():
    """Sanity: the tests run from the phronesis checkout."""
    assert (REPO_ROOT / "pyproject.toml").is_file()
