"""CLI tests: catalog, search, show, install, update, uninstall, list,
source add and source edit, init (SPEC sections 3, 6, 7, 13,
package-manager grammar)."""
import io
import json
import pathlib
import re
import shutil
import sys

import pytest

from phronesis import cli, harnesses, registry, sources, state
from phronesis.formatting import CATEGORY_COLOR, NAME_COLOR, VERSION_COLOR

# the bundled skill's live version, so a skill bump needs no test edits
SPEC_WRITER_VERSION = registry.load_skills()["specification-writer"].version
WIN_REGISTER = "C:/tools/phronesis/Scripts/register-python-argcomplete.exe"
WIN_BEGIN = "# BEGIN phronesis init: argcomplete"


def recorded(name, path=None):
    """The installed.json row of one skill; its dependencies are recorded beside it."""
    return next(e for e in state.load(path or state.state_path()) if e["name"] == name)


@pytest.fixture
def config(tmp_path, monkeypatch):
    """An isolated state file and an isolated vibe home."""
    monkeypatch.setenv("PHRONESIS_CONFIG", str(tmp_path / "cfg"))
    monkeypatch.setenv("COLUMNS", "400")  # wide enough that list paths are whole
    harnesses.HARNESS_REGISTRY["vibe"].home = tmp_path / "home"
    # the claude-code home is empty, so detection falls back to vibe
    harnesses.HARNESS_REGISTRY["claude-code"].home = tmp_path / "claude-home"
    yield tmp_path / "cfg"
    harnesses.HARNESS_REGISTRY["vibe"].home = None
    harnesses.HARNESS_REGISTRY["claude-code"].home = None


def run(capsys, *argv):
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


# --- catalog and grammar (SPEC items 3.1 to 3.3)


def test_bare_call_prints_the_usage_block(config, capsys):
    code, out, _err = run(capsys)
    assert code == 0
    assert out.startswith("phronesis ")
    assert "Usage: phronesis [options] <verb> [<args>]" in out
    assert "Most used verbs:" in out
    for verb in ("catalog", "search", "show", "install", "uninstall",
                 "update", "list", "source"):
        assert f"  {verb} - " in out
    assert "phronesis <verb> --help" in out
    assert "phronesis --init" in out


def test_catalog_lists_every_skill(config, capsys):
    code, out, _err = run(capsys, "catalog")
    assert code == 0
    assert out.startswith("Phronesis Version:")
    assert "specification-writer" in out and SPEC_WRITER_VERSION in out and "documentation" in out
    assert "builtin" in out and "requires" in out  # no source column (SPEC 3.3.2)
    assert "builtin.specification-writer" in out  # the id column (SPEC item 3.3.3)
    assert "memory" in out


def test_version_flag(config, capsys):
    code, out, _ = run(capsys, "--version")
    assert code == 0
    assert out.startswith("phronesis ")


def test_unknown_command_exits_two_with_the_verbs(config, capsys):
    code, _, err = run(capsys, "frobnicate")
    assert code == 2
    assert "search" in err and "install" in err


def test_flat_source_forms_are_retired(config, capsys):
    # SPEC item 3.1.2: not aliases, they exit 2 as unknown commands
    for old in ("edit-source", "add-source"):
        code, _, err = run(capsys, old, "ignored")
        assert code == 2, old
        assert "invalid choice" in err or "unknown" in err


def test_old_flag_forms_exit_two(config, capsys):
    code, _, _ = run(capsys, "specification-writer", "--install")
    assert code == 2
    code, _, _ = run(capsys, "specification-writer", "--update")  # SPEC item 3.2; bare --update is item 3.12
    assert code == 2
    code, _, _err = run(capsys, "--list")
    assert code == 2


# --- search (SPEC item 3.4)


def test_search_without_pattern_lists_all(config, capsys):
    code, out, _ = run(capsys, "search")
    assert code == 0
    assert "specification-writer" in out and "memory" in out and "builtin" in out


def test_search_matches_name_case_insensitive(config, capsys):
    code, out, _ = run(capsys, "search", "SPECIFICATION")
    assert code == 0
    assert "specification-writer" in out
    assert "memory" not in out


def test_search_matches_description_text(config, capsys):
    code, out, _ = run(capsys, "search", "beside its SKILL")
    assert code == 0
    assert "memory" in out


def test_search_matches_the_id_text(config, capsys):
    code, out, _ = run(capsys, "search", "^specification-writer builtin.specification")
    assert code == 0
    assert "specification-writer" in out
    assert "builtin.specification-writer" in out
    assert "memory" not in out


def test_search_regex_over_category(config, capsys):
    code, out, _ = run(capsys, "search", "docu.*ation$")
    assert code == 0
    assert "sectionize-markdown" in out and "specification-writer" in out
    assert "code-architect" not in out


def test_search_no_match(config, capsys):
    code, out, _ = run(capsys, "search", "zzzzz")
    assert code == 0
    assert "no match" in out


def test_search_invalid_regex_exits_two(config, capsys):
    code, _, err = run(capsys, "search", "[")
    assert code == 2
    assert "invalid regex" in err


# --- show (SPEC item 3.6)


def test_show_one_skill_prints_install_hint(config, capsys):
    code, out, _ = run(capsys, "show", "specification-writer")
    assert code == 0
    assert out.count("specification-writer") >= 2
    assert "install: phronesis install builtin.specification-writer" in out


def test_show_unknown_skill_suggests(config, capsys):
    code, _, err = run(capsys, "show", "specification-writr")
    assert code == 2
    assert "specification-writer" in err


def test_show_prints_the_installed_state(config, capsys):
    code, out, _ = run(capsys, "show", "memory")
    assert code == 0 and "installed: no\n" in out  # SPEC item 3.6.1
    run(capsys, "install", "memory", "-f", "--no-deps", "--harness", "vibe")
    code, out, _ = run(capsys, "show", "memory")
    assert "installed: no" not in out
    line = next(row for row in out.splitlines() if row.startswith("installed:"))
    assert line.endswith("(vibe, global)") and "update available" not in line
    assert out.index("installed:") > out.index("memory  ")
    assert out.index("installed:") < out.index("install: phronesis")


def test_show_flags_an_older_install(config, capsys):
    run(capsys, "install", "memory", "-f", "--no-deps", "--harness", "vibe")
    path = state.state_path()
    entries = state.load(path)
    entries[0]["version"] = "0.0.1"
    state.save(entries, path)
    _, out, _ = run(capsys, "show", "memory")
    assert "installed: 0.0.1 (vibe, global) - update available" in out


def test_show_matches_an_entry_without_id_by_name(config, capsys):
    run(capsys, "install", "memory", "-f", "--no-deps", "--harness", "vibe")
    path = state.state_path()
    entries = state.load(path)
    entries.append({**entries[0], "id": "acme.memory", "harness": "claude-code"})
    del entries[0]["id"]
    state.save(entries, path)
    _, out, _ = run(capsys, "show", "memory")
    assert out.count("installed: ") == 1 and "(vibe, global)" in out  # id acme.memory is another skill


# --- install (SPEC section 6)


def test_unknown_skill_suggests(config, capsys):
    code, _, err = run(capsys, "install", "specification-writr")
    assert code == 2
    assert "specification-writer" in err


def test_unknown_harness_exits_two(config, capsys):
    code, _, err = run(capsys, "install", "specification-writer", "--harness", "colossus")
    assert code == 2
    assert "vibe" in err


def test_install_needs_one_skill_word(config, capsys):
    code, _, _err = run(capsys, "install")
    assert code == 2


def test_install_writes_skill_and_state(config, capsys):
    code, out, _ = run(capsys, "install", "--no-deps", "specification-writer", "-f")
    assert code == 0
    target = config.parent / "home" / ".vibe" / "skills" / "specification-writer" / "SKILL.md"
    assert target.is_file()
    assert str(target) in out
    entries = state.load(state.state_path())
    assert [e["name"] for e in entries] == ["specification-writer"]
    assert entries[0]["version"] == SPEC_WRITER_VERSION
    assert entries[0]["scope"] == "global"


# --- install by id and source (SPEC items 3.11, 3.11.1 to 3.11.3)


def test_install_by_id_installs_the_bundled_skill(config, capsys):
    code, out, _ = run(capsys, "install", "builtin.specification-writer", "-f")
    assert code == 0
    target = config.parent / "home" / ".vibe" / "skills" / "specification-writer"
    assert (target / "SKILL.md").is_file()
    assert "installed specification-writer" in out


def test_install_id_and_bare_name_are_the_same_skill(config, capsys):
    code, _, _ = run(capsys, "install", "--no-deps", "memory", "-f")
    assert code == 0
    code, out, _ = run(capsys, "install", "--no-deps", "builtin.memory", "-f")
    assert code == 0
    assert "memory " in out and "is already up to date" in out


def test_install_with_explicit_builtin_source_works(config, capsys):
    code, out, _ = run(capsys, "install", "builtin.memory",
                       "--source", "builtin", "-f")
    assert code == 0
    assert "installed memory" in out


def test_install_with_unknown_source_exits_two(config, capsys):
    code, _, err = run(capsys, "install", "memory", "--source", "github", "-f")
    assert code == 2
    assert "unknown source 'github'" in err
    target = config.parent / "home" / ".vibe" / "skills" / "memory"
    assert not target.exists()


def test_install_id_with_unknown_group_is_an_unknown_skill(config, capsys):
    code, _, err = run(capsys, "install", "mozilla.firefox", "-f")
    assert code == 2
    assert "unknown skill" in err


def test_project_install_lands_in_the_project(config, capsys, tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    code, _, _ = run(capsys, "install", "specification-writer", "--project", "-f")
    assert code == 0
    target = tmp_path / "work" / ".vibe" / "skills" / "specification-writer" / "SKILL.md"
    assert target.is_file()
    assert state.load(state.state_path())[0]["scope"] == "project"


# --- install: draft, confirm, force (SPEC items 6.2, 6.2.1 to 6.2.3)


def test_install_prints_draft_and_confirms(config, capsys, monkeypatch):
    prompts = []

    def answer(prompt):
        prompts.append(prompt)
        return "y"

    monkeypatch.setattr("builtins.input", answer)
    code, out, err = run(capsys, "install", "--no-deps", "specification-writer")
    assert code == 0
    assert f"would install specification-writer {SPEC_WRITER_VERSION} (vibe, global)" in out
    assert f"installed specification-writer {SPEC_WRITER_VERSION}" in out
    assert "proceed with 1 install(s)? [Y/n]" in err
    assert prompts == [""]  # the question is printed to stderr, not the ask


def test_install_prompt_default_is_yes(config, capsys, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    code, out, _ = run(capsys, "install", "specification-writer")
    assert code == 0
    assert f"installed specification-writer {SPEC_WRITER_VERSION}" in out


def test_install_prompt_no_aborts_without_writing(config, capsys, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    code, out, _ = run(capsys, "install", "specification-writer")
    assert code == 0
    assert "aborted" in out
    target = config.parent / "home" / ".vibe" / "skills" / "specification-writer"
    assert not target.exists()
    assert state.load(state.state_path()) == []


def test_install_prompt_eof_aborts(config, capsys, monkeypatch):
    def eof(prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    code, out, _ = run(capsys, "install", "specification-writer")
    assert code == 0
    assert "aborted" in out
    assert state.load(state.state_path()) == []


def test_install_same_version_is_up_to_date(config, capsys, monkeypatch):
    monkeypatch.setattr("builtins.input",
                        lambda prompt: (_ for _ in ()).throw(
                            AssertionError("up to date must not prompt")))
    run(capsys, "install", "specification-writer", "-f")
    code, out, _err = run(capsys, "install", "specification-writer")
    assert code == 0
    assert f"specification-writer {SPEC_WRITER_VERSION} is already up to date (vibe, global)" in out
    assert "nothing to install" in out
    assert recorded("specification-writer")["path"].endswith(
        "specification-writer/SKILL.md")


def test_install_older_version_shows_the_update_path(config, capsys, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "y")
    run(capsys, "install", "specification-writer", "-f")
    target = (config.parent / "home" / ".vibe" / "skills" / "specification-writer"
              / "SKILL.md")
    body = registry.load_skills()["specification-writer"].skill_md.read_text(encoding="utf-8")
    target.write_text(body.replace(f"version: {SPEC_WRITER_VERSION}", "version: 1.0.0"),
                      encoding="utf-8")
    code, out, _ = run(capsys, "install", "specification-writer")
    assert code == 0
    assert f"would update specification-writer 1.0.0 -> {SPEC_WRITER_VERSION} (vibe, global)" in out
    assert f"updated specification-writer 1.0.0 -> {SPEC_WRITER_VERSION} (vibe, global)" in out
    assert target.read_text(encoding="utf-8") == body
    assert recorded("specification-writer")["version"] == SPEC_WRITER_VERSION


def test_update_path_install_preserves_memories(config, capsys, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "y")
    run(capsys, "install", "specification-writer", "-f")
    memories = (config.parent / "home" / ".vibe" / "skills" / "specification-writer"
                / "MEMORIES.md")
    memories.write_text("precious\n", encoding="utf-8")
    body = registry.load_skills()["specification-writer"].skill_md.read_text(encoding="utf-8")
    target = memories.parent / "SKILL.md"
    target.write_text(body.replace(f"version: {SPEC_WRITER_VERSION}", "version: 1.0.0"),
                      encoding="utf-8")
    run(capsys, "install", "specification-writer")
    assert memories.read_text(encoding="utf-8") == "precious\n"


def test_force_fresh_install_skips_the_prompt(config, capsys, monkeypatch):
    def fail(prompt):
        raise AssertionError("force must not prompt")

    monkeypatch.setattr("builtins.input", fail)
    code, out, _ = run(capsys, "install", "specification-writer", "--force")
    assert code == 0
    assert "would install specification-writer" in out
    assert f"installed specification-writer {SPEC_WRITER_VERSION}" in out


# --- draft colors (SPEC item 6.14)


def test_install_draft_is_plain_without_color(config, capsys, monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    code, out, _ = run(capsys, "install", "specification-writer")
    assert code == 0
    assert "\x1b[" not in out
    assert f"would install specification-writer {SPEC_WRITER_VERSION} (vibe, global)" in out


def test_install_draft_colorizes_name_and_version(
        config, capsys, monkeypatch):
    monkeypatch.setenv("FORCE_COLOR", "1")
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setattr("builtins.input", lambda prompt: "y")
    code, out, _ = run(capsys, "install", "specification-writer")
    assert code == 0
    assert f"{NAME_COLOR}specification-writer" in out
    assert f"{VERSION_COLOR}{SPEC_WRITER_VERSION}" in out


def test_update_path_draft_colorizes_the_installed_version(
        config, capsys, monkeypatch):
    monkeypatch.setenv("FORCE_COLOR", "1")
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setattr("builtins.input", lambda prompt: "y")
    run(capsys, "install", "specification-writer", "-f")
    body = registry.load_skills()["specification-writer"].skill_md.read_text(encoding="utf-8")
    target = (config.parent / "home" / ".vibe" / "skills" / "specification-writer"
              / "SKILL.md")
    target.write_text(body.replace(f"version: {SPEC_WRITER_VERSION}", "version: 1.0.0"),
                      encoding="utf-8")
    code, out, _ = run(capsys, "install", "specification-writer")
    assert code == 0
    assert f"{CATEGORY_COLOR}1.0.0" in out
    assert f"{VERSION_COLOR}{SPEC_WRITER_VERSION}" in out
    assert f"updated specification-writer 1.0.0 -> {SPEC_WRITER_VERSION}" in out


def test_short_force_flag_matches_long(config, capsys):
    code, _out, _ = run(capsys, "install", "specification-writer", "-f")
    assert code == 0


# --- one skill per install, no bulk (SPEC item 3.1)


def test_category_is_not_an_install_word(config, capsys):
    code, _, err = run(capsys, "install", "security")
    assert code == 2
    assert "unknown skill" in err
    assert state.load(state.state_path()) == []


def test_all_is_not_an_install_word(config, capsys):
    code, _, err = run(capsys, "install", "all")
    assert code == 2
    assert "unknown skill 'all'" in err
    assert state.load(state.state_path()) == []


def test_unknown_category_word_with_install_exits_two(config, capsys):
    code, _, err = run(capsys, "install", "documentaton")
    assert code == 2
    assert "did you mean" in err


# --- update (SPEC section 7)


def test_update_skips_a_current_skill_without_prompting(config, capsys):
    run(capsys, "install", "specification-writer", "-f")
    code, out, err = run(capsys, "update", "specification-writer")
    assert code == 0  # SPEC item 7.9: same version, no prompt
    assert f"specification-writer {SPEC_WRITER_VERSION} is already up to date" in out
    assert "proceed" not in err
    assert "nothing to update" in out


def test_update_refreshes_installed_skills(config, capsys):
    path = state.state_path()
    skills_root = config.parent / "home" / ".vibe" / "skills"
    state.save([{"name": "specification-writer", "version": "1.0.0", "harness": "vibe",
                 "scope": "global",
                 "path": str(skills_root / "specification-writer" / "SKILL.md"),
                 "installed": "2026-01-01"}], path)
    (skills_root / "specification-writer").mkdir(parents=True)
    (skills_root / "specification-writer" / "SKILL.md").write_text("-old one-\n",
                                                         encoding="utf-8")
    code, out, _err = run(capsys, "update", "-f")
    assert code == 0
    assert f"would update specification-writer 1.0.0 -> {SPEC_WRITER_VERSION} (vibe, global)" in out
    assert f"1.0.0 -> {SPEC_WRITER_VERSION}" in out
    assert recorded("specification-writer", path)["version"] == SPEC_WRITER_VERSION
    installed = (skills_root / "specification-writer" / "SKILL.md").read_text(
        encoding="utf-8")
    assert "-old one-" not in installed
    assert installed == registry.load_skills()["specification-writer"].skill_md.read_text(
        encoding="utf-8")


def _record_older_version(name, version="0.9.0"):
    """Force a state entry older than the bundle, as a real update."""
    path = state.state_path()
    entries = state.load(path)
    for entry in entries:
        if entry["name"] == name:
            entry["version"] = version
    state.save(entries, path)


def test_update_heals_a_legacy_nested_copy(config, capsys):
    skills_root = config.parent / "home" / ".vibe" / "skills"
    run(capsys, "install", "specification-writer", "-f")
    _record_older_version("specification-writer")
    legacy = skills_root / "specification-writer" / "specification-writer"
    shutil.copytree(registry.load_skills()["specification-writer"].source_dir, legacy)
    code, _, _ = run(capsys, "update", "-f")
    assert code == 0
    assert not legacy.exists()
    assert (skills_root / "specification-writer" / "SKILL.md").is_file()


def test_update_nothing_installed(config, capsys):
    code, out, _ = run(capsys, "update")
    assert code == 0
    assert "nothing installed" in out


def test_update_warns_for_unbundled_skill(config, capsys):
    path = state.state_path()
    state.save([{"name": "ghost", "version": "1.0.0", "harness": "vibe",
                 "scope": "global", "path": "/tmp/ghost/SKILL.md",
                 "installed": "2026-01-01"}], path)
    code, _out, err = run(capsys, "update")
    assert code == 0
    assert "no registered source" in err


def test_update_reinstalls_a_missing_target(config, capsys, tmp_path):
    path = state.state_path()
    skills_root = config.parent / "home" / ".vibe" / "skills"
    state.save([{"name": "specification-writer", "version": "1.1.0", "harness": "vibe",
                 "scope": "global",
                 "path": str(skills_root / "specification-writer" / "SKILL.md"),
                 "installed": "2026-01-01"}], path)
    code, out, _ = run(capsys, "update", "-f")
    assert code == 0
    assert f"would reinstall specification-writer {SPEC_WRITER_VERSION} (vibe, global)" in out
    assert f"1.1.0 -> {SPEC_WRITER_VERSION}" in out
    assert (skills_root / "specification-writer" / "SKILL.md").is_file()


def test_update_named_skill_only(config, capsys, monkeypatch):
    path = state.state_path()
    skills_root = config.parent / "home" / ".vibe" / "skills"
    entries = []
    for name, old in (("specification-writer", "1.0.0"), ("memory", "1.0.0")):
        entries.append({"name": name, "version": old, "harness": "vibe",
                        "scope": "global",
                        "path": str(skills_root / name / "SKILL.md"),
                        "installed": "2026-01-01"})
    state.save(entries, path)
    code, out, _ = run(capsys, "update", "--no-deps", "specification-writer", "-f")
    assert code == 0
    assert f"updated specification-writer 1.0.0 -> {SPEC_WRITER_VERSION}" in out
    assert "memory" not in out
    versions = {e["name"]: e["version"] for e in state.load(path)}
    assert versions == {"specification-writer": SPEC_WRITER_VERSION, "memory": "1.0.0"}  # untouched


def test_update_named_unknown_exits_two(config, capsys):
    code, _, err = run(capsys, "update", "ghost")
    assert code == 2
    assert "no tracked installation" in err


# --- update: draft, confirm, force (SPEC items 7.1, 7.8)


def test_update_prompt_no_aborts_without_writing(config, capsys, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    path = state.state_path()
    skills_root = config.parent / "home" / ".vibe" / "skills"
    state.save([{"name": "specification-writer", "version": "1.0.0", "harness": "vibe",
                 "scope": "global",
                 "path": str(skills_root / "specification-writer" / "SKILL.md"),
                 "installed": "2026-01-01"}], path)
    (skills_root / "specification-writer").mkdir(parents=True)
    old = skills_root / "specification-writer" / "SKILL.md"
    old.write_text("-old one-\n", encoding="utf-8")
    code, out, err = run(capsys, "update", "--no-deps")
    assert code == 0
    assert f"would update specification-writer 1.0.0 -> {SPEC_WRITER_VERSION} (vibe, global)" in out
    assert "aborted" in out
    assert "proceed with 1 update(s)? [Y/n]" in err
    assert old.read_text(encoding="utf-8") == "-old one-\n"
    assert state.load(path)[0]["version"] == "1.0.0"


def test_update_prompt_default_is_yes(config, capsys, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    path = state.state_path()
    state.save([{"name": "specification-writer", "version": "1.1.0", "harness": "vibe",
                 "scope": "global",
                 "path": str(config.parent / "home" / ".vibe" / "skills"
                             / "specification-writer" / "SKILL.md"),
                 "installed": "2026-01-01"}], path)
    code, out, _ = run(capsys, "update")
    assert code == 0
    assert f"updated specification-writer 1.1.0 -> {SPEC_WRITER_VERSION}" in out


def test_update_force_skips_the_prompt(config, capsys, monkeypatch):
    def fail(prompt):
        raise AssertionError("force must not prompt")

    monkeypatch.setattr("builtins.input", fail)
    path = state.state_path()
    state.save([{"name": "specification-writer", "version": "1.1.0", "harness": "vibe",
                 "scope": "global",
                 "path": str(config.parent / "home" / ".vibe" / "skills"
                             / "specification-writer" / "SKILL.md"),
                 "installed": "2026-01-01"}], path)
    code, out, _ = run(capsys, "update", "--force")
    assert code == 0
    assert f"updated specification-writer 1.1.0 -> {SPEC_WRITER_VERSION}" in out


def test_update_with_no_bundled_target_prompts_nothing(config, capsys):
    path = state.state_path()
    state.save([{"name": "ghost", "version": "1.0.0", "harness": "vibe",
                 "scope": "global", "path": "/tmp/ghost/SKILL.md",
                 "installed": "2026-01-01"}], path)
    code, out, err = run(capsys, "update")
    assert code == 0
    assert "no registered source" in err
    assert "nothing to update" in out


# --- list (SPEC items 6.16 to 6.17)


def test_list_with_nothing_installed(config, capsys):
    code, out, _ = run(capsys, "list")
    assert code == 0
    assert "nothing installed" in out


def test_list_shows_tracked_and_untracked(config, capsys):
    run(capsys, "install", "specification-writer", "-f")
    untracked = (config.parent / "home" / ".vibe" / "skills" / "memory")
    shutil.copytree(registry.load_skills()["memory"].source_dir, untracked)
    code, out, _ = run(capsys, "list")
    assert code == 0
    assert "specification-writer" in out and "builtin" in out
    assert "builtin.specification-writer" in out  # the id of a bundled install (6.17.1)
    assert "memory" in out and "untracked" in out
    assert str(untracked) in out


def test_list_keeps_a_tracked_entry_whose_skill_left_the_bundle(
        config, capsys):
    path = state.state_path()
    state.save([{"name": "ghost", "version": "1.0.0", "harness": "vibe",
                 "scope": "global", "path": "/tmp/ghost/SKILL.md",
                 "installed": "2026-01-01"}], path)
    code, out, _ = run(capsys, "list")
    assert code == 0
    assert "ghost" in out and "unknown" in out
    assert "unknown.ghost" not in out  # no known group: bare name (6.17.1)


def test_list_includes_project_scope_installs(config, capsys, tmp_path,
                                              monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    run(capsys, "install", "specification-writer", "--project", "-f")
    code, out, _ = run(capsys, "list")
    assert code == 0
    assert "specification-writer" in out
    assert str(work / ".vibe" / "skills" / "specification-writer") in out


def test_list_skips_dirs_without_a_valid_skill_md(config, capsys):
    poisoned = config.parent / "home" / ".vibe" / "skills" / "random"
    poisoned.mkdir(parents=True)
    (poisoned / "SKILL.md").write_text("random notes, no front matter",
                                       encoding="utf-8")
    code, out, _ = run(capsys, "list")
    assert code == 0
    assert "random" not in out


def test_list_of_untracked_project_scope(config, capsys, tmp_path,
                                         monkeypatch):
    work = tmp_path / "work"
    (work / ".vibe" / "skills").mkdir(parents=True)
    monkeypatch.chdir(work)
    shutil.copytree(registry.load_skills()["memory"].source_dir,
                    work / ".vibe" / "skills" / "memory")
    code, out, _ = run(capsys, "list")
    assert code == 0
    assert "memory" in out and "untracked" in out


# --- source add / source edit (SPEC items 3.1.2, 14.6, 14.8)


def test_source_add_with_an_unreadable_feed_exits_two(config, capsys):
    code, _, err = run(capsys, "source", "add", "/nonexistent/feed.json")
    assert code == 2
    assert "cannot read the feed" in err


def test_source_without_a_sub_verb_exits_two(config, capsys):
    code, _, err = run(capsys, "source")
    assert code == 2
    assert "source" in err
    assert "add" in err and "edit" in err


# --- source edit (SPEC items 3.1.2, 14.8)


def sources_path(config):
    return config / "phronesis" / "sources.json"


def test_edit_source_bootstraps_a_placeholder_to_the_default(
        config, capsys, monkeypatch):
    path = sources_path(config)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"sources": []}), encoding="utf-8")
    monkeypatch.setenv("EDITOR", "true")
    code, out, _ = run(capsys, "source", "edit")
    assert code == 0
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data == {"sources": [{"name": "builtin", "ref": "builtin://"}]}
    assert "bootstrapped" in out


def test_edit_source_creates_the_file_and_opens_the_editor(
        config, capsys, monkeypatch):
    monkeypatch.setenv("EDITOR", "true")
    code, out, _ = run(capsys, "source", "edit")
    assert code == 0
    data = json.loads(sources_path(config).read_text(encoding="utf-8"))
    assert data == {"sources": [{"name": "builtin", "ref": "builtin://"}]}
    assert "bootstrapped" in out and str(sources_path(config)) in out


def test_edit_source_exits_with_the_editors_code(config, capsys, monkeypatch):
    monkeypatch.setenv("EDITOR", "false")
    code, _, _ = run(capsys, "source", "edit")
    assert code == 1
    assert json.loads(sources_path(config).read_text(encoding="utf-8")) == {
        "sources": [{"name": "builtin", "ref": "builtin://"}]}


def test_edit_source_prefers_visual_over_editor(config, capsys, monkeypatch):
    monkeypatch.setenv("VISUAL", "false")
    monkeypatch.setenv("EDITOR", "true")
    code, _, _ = run(capsys, "source", "edit")
    assert code == 1  # VISUAL (`false`) ran, not EDITOR (`true`)


def test_edit_source_keeps_an_existing_file(config, capsys, monkeypatch):
    sources_path(config).parent.mkdir(parents=True)
    sources_path(config).write_text(
        '{"sources": [{"name": "mine", "ref": "/tmp/mine.json"}]}',
        encoding="utf-8")
    monkeypatch.setenv("EDITOR", "true")
    code, out, _ = run(capsys, "source", "edit")
    assert code == 0
    assert "bootstrapped" not in out
    assert "mine" in sources_path(config).read_text(encoding="utf-8")


def test_edit_source_splits_editor_arguments(config, capsys, monkeypatch):
    monkeypatch.setenv("EDITOR", f"{sys.executable} -c pass")
    code, _, _ = run(capsys, "source", "edit")
    assert code == 0  # the editor command with an argument launched fine


def test_edit_source_editor_that_cannot_launch_exits_two(
        config, capsys, monkeypatch):
    monkeypatch.setenv("EDITOR", "/nonexistent/editor-binary")
    code, _, err = run(capsys, "source", "edit")
    assert code == 2
    assert "/nonexistent/editor-binary" in err


# --- state (SPEC section 8)


def test_state_entries_unique_by_scope(config, capsys, tmp_path, monkeypatch):
    run(capsys, "install", "--no-deps", "specification-writer", "-f")
    work = tmp_path / "work2"
    work.mkdir()
    monkeypatch.chdir(work)
    run(capsys, "install", "--no-deps", "specification-writer", "--project", "-f")
    entries = state.load(state.state_path())
    assert sorted(e["scope"] for e in entries) == ["global", "project"]


def test_installed_json_is_plain_json(config, capsys):
    run(capsys, "install", "specification-writer", "-f")
    data = json.loads(state.state_path().read_text(encoding="utf-8"))
    assert set(data) == {"schema", "skills"}  # schema 2 (audit 3.1)
    assert data["schema"] == state.SCHEMA
    assert {"name", "version", "harness", "scope", "path", "source", "id",
            "protected", "installed", "files", "content_sha256"} <= set(data["skills"][0])
    row = next(e for e in data["skills"] if e["name"] == "specification-writer")
    assert row["source"] == "builtin"  # SPEC item 14.5
    assert row["id"] == "builtin.specification-writer"
    assert row["protected"] == ["MEMORIES.md"]  # 8.2, 14.2.1


# --- uninstall (SPEC items 6.6, 6.7, 8.4)


def test_uninstall_removes_skill_and_state(config, capsys, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "o")  # 6.18 prompt
    run(capsys, "install", "--no-deps", "specification-writer", "-f")
    target = config.parent / "home" / ".vibe" / "skills" / "specification-writer"
    code, out, _ = run(capsys, "uninstall", "specification-writer")
    assert code == 0
    assert f"removed specification-writer {SPEC_WRITER_VERSION} (vibe, global)" in out
    assert not target.exists()
    assert state.load(state.state_path()) == []


def test_uninstall_project_scoped(config, capsys, tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setattr("builtins.input", lambda prompt: "o")  # 6.18
    run(capsys, "install", "--no-deps", "specification-writer", "--project", "-f")
    code, _, _ = run(capsys, "uninstall", "specification-writer", "--project")
    assert code == 0
    assert not (work / ".vibe" / "skills" / "specification-writer").exists()
    assert state.load(state.state_path()) == []


def test_uninstall_needs_the_skill_installed(config, capsys):
    code, _, err = run(capsys, "uninstall", "specification-writer")
    assert code == 2
    assert "not installed" in err


def test_uninstall_refuses_a_non_skill_directory(config, capsys):
    target = config.parent / "home" / ".vibe" / "skills" / "not-a-skill"
    target.mkdir(parents=True)
    (target / "SKILL.md").write_text("random notes, no front matter",
                                     encoding="utf-8")
    code, _, err = run(capsys, "uninstall", "not-a-skill")
    assert code == 2
    assert "refusing to remove" in err
    assert (target / "SKILL.md").is_file()


def test_uninstall_refuses_a_name_mismatch(config, capsys):
    run(capsys, "install", "specification-writer", "-f")
    target_dir = config.parent / "home" / ".vibe" / "skills" / "specification-writer"
    other = target_dir.parent / "other-name"
    other.mkdir()
    shutil.copytree(target_dir, other, dirs_exist_ok=True)
    code, _, err = run(capsys, "uninstall", "other-name")
    assert code == 2
    assert "does not match the directory" in err
    assert (other / "SKILL.md").is_file()


def test_uninstall_works_without_a_state_entry(config, capsys):
    target = config.parent / "home" / ".vibe" / "skills" / "specification-writer"
    target.mkdir(parents=True)
    body = registry.load_skills()["specification-writer"].skill_md.read_text(encoding="utf-8")
    (target / "SKILL.md").write_text(body, encoding="utf-8")
    code, out, _ = run(capsys, "uninstall", "specification-writer")
    assert code == 0
    assert "removed" in out
    assert not target.exists()


def test_uninstall_of_unbundled_name_is_allowed(config, capsys):
    target = config.parent / "home" / ".vibe" / "skills" / "retired-skill"
    target.mkdir(parents=True)
    (target / "SKILL.md").write_text(
        "---\nname: retired-skill\nversion: 0.9.0\ndescription: gone\n"
        "category: misc\n---\n", encoding="utf-8")
    code, _out, _ = run(capsys, "uninstall", "retired-skill")
    assert code == 0
    assert not target.exists()


# --- MEMORIES.md is add-only (SPEC items 4.7, 6.8, 6.9, 7.6)


def test_every_bundled_skill_ships_a_memory_template():
    for name, skill in registry.load_skills().items():
        assert (skill.source_dir / "MEMORIES.md").is_file(), name


def test_install_adds_the_memory_template(config, capsys):
    run(capsys, "install", "specification-writer", "-f")
    memories = (config.parent / "home" / ".vibe" / "skills" / "specification-writer"
                / "MEMORIES.md")
    assert memories.is_file()
    assert "specification-writer Memories" in memories.read_text(encoding="utf-8")


def test_reinstall_preserves_a_locally_edited_memory(config, capsys):
    run(capsys, "install", "specification-writer", "-f")
    memories = (config.parent / "home" / ".vibe" / "skills" / "specification-writer"
                / "MEMORIES.md")
    memories.write_text("my precious local notes\n", encoding="utf-8")
    code, _, _ = run(capsys, "install", "specification-writer", "--force")
    assert code == 0
    assert memories.read_text(encoding="utf-8") == "my precious local notes\n"


def test_update_preserves_a_locally_edited_memory(config, capsys):
    run(capsys, "install", "specification-writer", "-f")
    memories = (config.parent / "home" / ".vibe" / "skills" / "specification-writer"
                / "MEMORIES.md")
    memories.write_text("keep me\n", encoding="utf-8")
    state_path = state.state_path()
    entries = state.load(state_path)
    next(e for e in entries if e["name"] == "specification-writer")["version"] = "1.0.0"
    state.save(entries, state_path)
    run(capsys, "update", "-f")
    assert memories.read_text(encoding="utf-8") == "keep me\n"
    assert recorded("specification-writer", state_path)["version"] == SPEC_WRITER_VERSION


def test_update_adds_a_missing_memory_file(config, capsys):
    run(capsys, "install", "specification-writer", "-f")
    _record_older_version("specification-writer")
    memories = (config.parent / "home" / ".vibe" / "skills" / "specification-writer"
                / "MEMORIES.md")
    memories.unlink()
    run(capsys, "update", "-f")
    assert memories.is_file()
    assert "specification-writer Memories" in memories.read_text(encoding="utf-8")


def test_uninstall_keeps_protected_files_by_default(config, capsys,
                                                    monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    run(capsys, "install", "--no-deps", "specification-writer", "-f")
    target = config.parent / "home" / ".vibe" / "skills" / "specification-writer"
    memories = target / "MEMORIES.md"
    code, out, err = run(capsys, "uninstall", "specification-writer")
    assert code == 0
    assert "uninstalling would wipe" in err  # SPEC item 6.18 prompt
    assert "kept MEMORIES.md -> " in out
    assert memories.is_file()
    assert not (target / "SKILL.md").exists()
    assert state.load(state.state_path()) == []  # 6.9 drops the entry


def test_uninstall_prompt_eof_keeps_protected_files(config, capsys,
                                                    monkeypatch):
    def eof(prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    run(capsys, "install", "specification-writer", "-f")
    target = config.parent / "home" / ".vibe" / "skills" / "specification-writer"
    code, _, _ = run(capsys, "uninstall", "specification-writer")
    assert code == 0
    assert (target / "MEMORIES.md").is_file()  # 6.18.1: EOF keeps
    assert not (target / "SKILL.md").exists()


def test_uninstall_overwrite_answer_wipes_protected_files(config, capsys,
                                                          monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt: "o")
    run(capsys, "install", "--no-deps", "specification-writer", "-f")
    target = config.parent / "home" / ".vibe" / "skills" / "specification-writer"
    code, _out, _ = run(capsys, "uninstall", "specification-writer")
    assert code == 0
    assert not target.exists()  # nothing of the skill survives
    assert state.load(state.state_path()) == []


def test_uninstall_without_recorded_protection_removes_whole(config, capsys):
    # untracked install, no state entry: nothing is protected (6.9)
    target = config.parent / "home" / ".vibe" / "skills" / "ghost"
    target.mkdir(parents=True)
    (target / "MEMORIES.md").write_text("hand-made", encoding="utf-8")
    (target / "SKILL.md").write_text(
        "---\nname: ghost\nversion: 0.1.0\ndescription: g\n"
        "category: misc\n---\n", encoding="utf-8")
    code, _, _ = run(capsys, "uninstall", "ghost")
    assert code == 0
    assert not target.exists()


# --- tab-completion init (SPEC section 13)


def test_init_appends_the_managed_block(config, capsys, tmp_path):
    bashrc = tmp_path / "bashrc"
    bashrc.write_text("export A=1\n", encoding="utf-8")
    code, _out, _err = run(capsys, "--init", "--bashrc", str(bashrc))
    assert code == 0
    text = bashrc.read_text(encoding="utf-8")
    assert text.startswith("export A=1\n")
    assert text.endswith("# END phronesis init: argcomplete\n")
    assert "' phronesis)\"" in text
    assert "register-python-argcomplete" in text


def test_init_is_idempotent(config, capsys, tmp_path):
    bashrc = tmp_path / "bashrc"
    run(capsys, "--init", "--bashrc", str(bashrc))
    before = bashrc.read_text(encoding="utf-8")
    code, out, _ = run(capsys, "--init", "--bashrc", str(bashrc))
    assert code == 0
    assert "already enabled" in out
    assert bashrc.read_text(encoding="utf-8") == before


def test_init_dry_run_writes_nothing(config, capsys, tmp_path):
    bashrc = tmp_path / "bashrc"
    code, out, _ = run(capsys, "--init", "--dry-run", "--bashrc", str(bashrc))
    assert code == 0
    assert "BEGIN phronesis init" in out
    assert "dry run" in out
    assert not bashrc.exists()


def test_init_without_a_register_script_exits_three(
        config, capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "register_script_path", lambda: None)
    bashrc = tmp_path / "bashrc"
    code, _out, err = run(capsys, "--init", "--bashrc", str(bashrc))
    assert code == 3
    assert "register-python-argcomplete" in err
    assert not bashrc.exists()


def test_bashrc_and_dry_run_need_init(config, capsys):
    code, _, err = run(capsys, "--dry-run")
    assert code == 2
    code, _, err = run(capsys, "--bashrc", "/tmp/whatever")
    assert code == 2
    assert "--init" in err


# --- tab-completion init on Windows: PowerShell profile (SPEC items 13.8 to 13.16)

@pytest.fixture
def windows(monkeypatch):
    monkeypatch.setattr(cli, "is_windows", lambda: True)
    monkeypatch.setattr(cli, "register_script_path",
                        lambda: pathlib.Path(WIN_REGISTER))
    monkeypatch.setattr(cli, "execution_policy", lambda: "RemoteSigned")


def test_register_script_path_looks_for_the_exe_on_windows(
        tmp_path, monkeypatch):
    scripts = tmp_path / "Scripts"
    scripts.mkdir()
    (scripts / "register-python-argcomplete.exe").write_text("", encoding="utf-8")
    monkeypatch.setattr(cli, "is_windows", lambda: True)
    monkeypatch.setattr(cli.sys, "executable", str(scripts / "python.exe"))
    assert cli.register_script_path() == scripts / "register-python-argcomplete.exe"


def test_windows_init_writes_the_powershell_block(
        config, capsys, tmp_path, windows):
    profile = tmp_path / "Documents" / "PowerShell" / "profile.ps1"
    code, out, _ = run(capsys, "--init", "--profile", str(profile))
    assert code == 0
    text = profile.read_text(encoding="utf-8")
    assert text.startswith(WIN_BEGIN + "\n")
    assert (f"& '{WIN_REGISTER}' --shell powershell phronesis"
            " | Out-String | Invoke-Expression") in text
    assert text.endswith("# END phronesis init: argcomplete\n")
    assert ". $PROFILE" in out


def test_windows_init_asks_powershell_for_the_profile(
        config, capsys, tmp_path, windows, monkeypatch):
    profile = tmp_path / "onedrive" / "profile.ps1"
    monkeypatch.setattr(cli, "powershell_profile", lambda: profile)
    code, _, _ = run(capsys, "--init")
    assert code == 0
    assert WIN_BEGIN in profile.read_text(encoding="utf-8")


def test_windows_profile_lookup_failure_exits_three(
        config, capsys, windows, monkeypatch):
    monkeypatch.setattr(cli, "powershell_profile", lambda: None)
    code, _, err = run(capsys, "--init")
    assert code == 3
    assert "--profile" in err


def test_windows_init_is_idempotent(config, capsys, tmp_path, windows):
    profile = tmp_path / "profile.ps1"
    run(capsys, "--init", "--profile", str(profile))
    before = profile.read_text(encoding="utf-8")
    code, out, _ = run(capsys, "--init", "--profile", str(profile))
    assert code == 0
    assert "already enabled" in out
    assert profile.read_text(encoding="utf-8") == before


def test_windows_dry_run_writes_nothing(config, capsys, tmp_path, windows):
    profile = tmp_path / "profile.ps1"
    code, out, _ = run(capsys, "--init", "--dry-run", "--profile", str(profile))
    assert code == 0
    assert WIN_BEGIN in out
    assert "dry run" in out
    assert not profile.exists()


def test_windows_restricted_policy_prints_a_hint_and_changes_nothing(
        config, capsys, tmp_path, windows, monkeypatch):
    monkeypatch.setattr(cli, "execution_policy", lambda: "Restricted")
    profile = tmp_path / "profile.ps1"
    code, out, _ = run(capsys, "--init", "--profile", str(profile))
    assert code == 0
    assert "Set-ExecutionPolicy -Scope CurrentUser RemoteSigned" in out
    assert WIN_BEGIN in profile.read_text(encoding="utf-8")


def test_windows_failing_policy_probe_is_ignored(
        config, capsys, tmp_path, windows, monkeypatch):
    monkeypatch.setattr(cli, "execution_policy", lambda: None)
    profile = tmp_path / "profile.ps1"
    code, _, _ = run(capsys, "--init", "--profile", str(profile))
    assert code == 0
    assert WIN_BEGIN in profile.read_text(encoding="utf-8")


def test_windows_missing_register_script_exits_three(
        config, capsys, tmp_path, windows, monkeypatch):
    monkeypatch.setattr(cli, "register_script_path", lambda: None)
    profile = tmp_path / "profile.ps1"
    code, _, err = run(capsys, "--init", "--profile", str(profile))
    assert code == 3
    assert "register-python-argcomplete" in err
    assert not profile.exists()


def test_windows_rejects_bashrc(config, capsys, tmp_path, windows):
    code, _, err = run(capsys, "--init", "--bashrc", str(tmp_path / "x"))
    assert code == 2
    assert "--profile" in err


def test_posix_rejects_profile(config, capsys, tmp_path):
    code, _, err = run(capsys, "--init", "--profile", str(tmp_path / "x"))
    assert code == 2
    assert "--bashrc" in err


def test_profile_and_dry_run_need_init(config, capsys):
    code, _, err = run(capsys, "--profile", "/tmp/whatever")
    assert code == 2
    assert "--init" in err


# --- list: same-directory scan deduplication (SPEC items 6.16, 6.16.1)


def test_list_does_not_double_count_home_as_project(config, capsys,
                                                    monkeypatch):
    home = config.parent / "home"
    home.mkdir()  # project_dir == global_dir from here
    monkeypatch.chdir(home)
    run(capsys, "install", "specification-writer", "-f")
    code, out, _ = run(capsys, "list")
    assert code == 0
    assert "untracked" not in out
    assert "specification-writer" in out and "builtin" in out
    assert out.count("/.vibe/skills/specification-writer") == 1


def test_list_includes_a_nonstandard_skill_md(config, capsys, tmp_path,
                                              monkeypatch):
    """A project skill without `category` is an install too (SPEC 4.8)."""
    work = tmp_path / "work"
    (work / ".vibe" / "skills" / "homemade").mkdir(parents=True)
    (work / ".vibe" / "skills" / "homemade" / "SKILL.md").write_text(
        "---\nname: homemade\nversion: 0.9.0\ndescription: mine\n---\n",
        encoding="utf-8")
    monkeypatch.chdir(work)
    code, out, _ = run(capsys, "list")
    assert code == 0
    assert "homemade" in out and "untracked" in out
    assert "untracked.homemade" not in out  # no known group (SPEC 6.17.1)
    assert "0.9.0" in out
    row = next(line for line in out.splitlines() if line.startswith("homemade"))
    assert " - " in row  # the missing category renders as a dash cell


# --- bare install targets every detected harness; list groups installs


def test_bare_install_targets_every_detected_harness(config, capsys):
    (config.parent / "claude-home" / ".claude").mkdir(parents=True)  # detected
    (config.parent / "home" / ".vibe").mkdir(parents=True)  # detected too
    code, _, err = run(capsys, "install", "specification-writer", "-f")
    assert code == 0, err
    assert (config.parent / "home" / ".vibe" / "skills" / "specification-writer" / "SKILL.md").is_file()
    assert (config.parent / "claude-home" / ".claude" / "skills" / "specification-writer"
            / "SKILL.md").is_file()


def test_list_shows_one_row_per_skill_with_every_path(config, capsys):
    run(capsys, "install", "specification-writer", "-f", "--harness", "all")
    code, out, _ = run(capsys, "list")
    assert code == 0
    table_rows = [line for line in out.splitlines() if line.startswith("builtin.specification-writer")]
    assert len(table_rows) == 1
    assert str(config.parent / "home" / ".vibe" / "skills" / "specification-writer") in out
    assert str(config.parent / "claude-home" / ".claude" / "skills" / "specification-writer") in out


def test_list_json_keeps_one_entry_per_install(config, capsys):
    run(capsys, "install", "specification-writer", "-f", "--harness", "all")
    code, out, _ = run(capsys, "list", "--json")
    assert code == 0
    rows = [row for row in json.loads(out) if row["name"] == "specification-writer"]
    assert len(rows) == len(harnesses.HARNESS_REGISTRY)  # one per harness


def test_list_gives_each_version_its_own_row(config, capsys):
    run(capsys, "install", "specification-writer", "-f", "--harness", "all")
    entries = state.load(state.state_path())
    for entry in entries:  # the claude-code copy is one version behind
        if entry["harness"] == "claude-code":
            entry["version"] = "0.0.1"
    state.save(entries, state.state_path())
    code, out, _ = run(capsys, "list")
    assert code == 0
    table_rows = [line for line in out.splitlines() if line.startswith("builtin.specification-writer")]
    assert len(table_rows) == 1  # one entry per skill, whatever the versions
    assert "mixed" in table_rows[0]  # the version column says the installs differ
    claude = str(config.parent / "claude-home" / ".claude" / "skills" / "specification-writer")
    vibe = str(config.parent / "home" / ".vibe" / "skills" / "specification-writer")
    assert f"claude-code 0.0.1 {claude}" in out  # harness and version inline
    assert f"vibe {SPEC_WRITER_VERSION} {vibe}" in out


def test_list_one_entry_when_one_harness_is_untracked(config, capsys):
    run(capsys, "install", "specification-writer", "-f")  # tracked for vibe
    claude = config.parent / "claude-home" / ".claude" / "skills" / "specification-writer"
    shutil.copytree(config.parent / "home" / ".vibe" / "skills" / "specification-writer", claude)
    code, out, _ = run(capsys, "list")
    assert code == 0
    table_rows = [line for line in out.splitlines() if line.startswith("specification-writer")]
    assert len(table_rows) == 1
    assert f"claude-code {SPEC_WRITER_VERSION} {claude}" in out



def test_up_to_date_install_on_disk_is_recorded(config, capsys):
    # a copy already in place with no state entry, as after a manual copy
    run(capsys, "install", "--no-deps", "specification-writer", "-f")
    claude = config.parent / "claude-home" / ".claude" / "skills" / "specification-writer"
    shutil.copytree(config.parent / "home" / ".vibe" / "skills" / "specification-writer", claude)
    code, out, _ = run(capsys, "install", "--no-deps", "specification-writer", "-f", "--harness", "claude-code")
    assert code == 0
    assert "already up to date (claude-code, global)" in out
    recorded = [entry for entry in state.load(state.state_path())
                if entry["harness"] == "claude-code"]
    assert len(recorded) == 1 and recorded[0]["name"] == "specification-writer"
    code, out, _ = run(capsys, "list")
    assert "untracked" not in out


def test_list_cuts_a_long_install_path_to_the_width(config, capsys, monkeypatch):
    monkeypatch.setenv("COLUMNS", "60")
    (config.parent / "claude-home" / ".claude").mkdir(parents=True)
    run(capsys, "install", "--no-deps", "specification-writer", "-f",
        "--harness", "claude-code")
    code, out, _ = run(capsys, "list")
    assert code == 0
    line = next(line for line in out.splitlines() if line.startswith("        claude-code"))
    assert len(line) <= 60
    assert line.startswith(f"        claude-code {SPEC_WRITER_VERSION} ...")
    assert line.endswith("/skills/specification-writer")


def test_bare_install_detects_chatgpt(config, capsys):
    harnesses.HARNESS_REGISTRY["chatgpt"].home = config.parent / "chatgpt-home"
    (config.parent / "chatgpt-home" / ".codex").mkdir(parents=True)  # detected
    code, _, err = run(capsys, "install", "specification-writer", "-f")
    assert code == 0, err
    assert (config.parent / "chatgpt-home" / ".codex" / "skills" / "specification-writer"
            / "SKILL.md").is_file()


def test_bare_install_detects_hermes(config, capsys):
    harnesses.HARNESS_REGISTRY["hermes"].home = config.parent / "hermes-home"
    (config.parent / "hermes-home" / ".hermes").mkdir(parents=True)  # detected
    code, _, err = run(capsys, "install", "specification-writer", "-f")
    assert code == 0, err
    assert (config.parent / "hermes-home" / ".hermes" / "skills" / "specification-writer"
            / "SKILL.md").is_file()


def test_bare_install_detects_gemini_and_antigravity(config, capsys):
    harnesses.HARNESS_REGISTRY["gemini"].home = config.parent / "gemini-home"
    harnesses.HARNESS_REGISTRY["antigravity"].home = config.parent / "antigravity-home"
    (config.parent / "gemini-home" / ".gemini").mkdir(parents=True)
    (config.parent / "antigravity-home" / ".gemini" / "config").mkdir(parents=True)
    code, _, err = run(capsys, "install", "specification-writer", "-f")
    assert code == 0, err
    assert (config.parent / "gemini-home" / ".gemini" / "skills" / "specification-writer"
            / "SKILL.md").is_file()
    assert (config.parent / "antigravity-home" / ".gemini" / "config" / "skills"
            / "specification-writer" / "SKILL.md").is_file()


def test_bare_install_detects_copilot(config, capsys):
    harnesses.HARNESS_REGISTRY["copilot"].home = config.parent / "copilot-home"
    (config.parent / "copilot-home" / ".copilot").mkdir(parents=True)  # detected
    code, _, err = run(capsys, "install", "specification-writer", "-f")
    assert code == 0, err
    assert (config.parent / "copilot-home" / ".copilot" / "skills" / "specification-writer"
            / "SKILL.md").is_file()


# --- progress (SPEC item 3.13)


class FakeTerminal(io.StringIO):
    """A stderr that claims to be a terminal."""

    def isatty(self) -> bool:
        return True


def _update_on_a_terminal(capsys, monkeypatch, *argv):
    terminal = FakeTerminal()
    monkeypatch.setattr(sys, "stderr", terminal)
    code = cli.main(["update", *argv])
    return code, capsys.readouterr().out, terminal.getvalue()


def test_update_draws_the_fetching_line_and_no_progress_turns_it_off(
        config, capsys, monkeypatch):
    run(capsys, "install", "specification-writer", "-f")
    code, out, err = _update_on_a_terminal(capsys, monkeypatch)
    assert code == 0
    assert "reading sources [" in err and "fetching skills [" in err
    quiet_code, quiet_out, quiet_err = _update_on_a_terminal(
        capsys, monkeypatch, "--no-progress")
    assert quiet_code == 0
    assert "\r" not in quiet_err
    assert quiet_out == out


def test_progress_is_not_drawn_when_stderr_is_not_a_terminal(
        config, capsys, monkeypatch):
    run(capsys, "install", "specification-writer", "-f")
    stream = io.StringIO()
    monkeypatch.setattr(sys, "stderr", stream)
    assert cli.main(["update"]) == 0
    assert "\r" not in stream.getvalue()


def test_progress_is_not_drawn_under_json(config, capsys, monkeypatch):
    run(capsys, "install", "specification-writer", "-f")
    terminal = FakeTerminal()
    monkeypatch.setattr(sys, "stderr", terminal)
    assert cli.main(["outdated", "--json"]) == 0
    assert "\r" not in terminal.getvalue()


@pytest.mark.parametrize("argv", [
    ["catalog"], ["search", "memory"], ["show", "memory"],
    ["install", "memory", "-f"], ["list"], ["source", "update"]])
def test_progress_reading_sources_is_drawn_by_every_verb(
        config, capsys, monkeypatch, argv):
    terminal = FakeTerminal()
    monkeypatch.setattr(sys, "stderr", terminal)
    assert cli.main(argv) == 0
    assert "reading sources [" in terminal.getvalue()
    capsys.readouterr()


@pytest.mark.parametrize("argv", [
    ["catalog"], ["search", "memory"], ["show", "memory"],
    ["install", "memory", "-f"], ["update"], ["list"], ["outdated"],
    ["import", "lock.json"], ["source", "update"]])
def test_progress_flag_is_accepted_by_every_verb(config, argv):
    parsed = cli.build_parser().parse_args([*argv, "--no-progress"])
    assert parsed.no_progress is True


def test_progress_warning_starts_on_a_clean_line(config, capsys, monkeypatch):
    run(capsys, "install", "specification-writer", "-f")
    path = sources.sources_path()
    rows = sources.registered()
    rows.append({"name": "broken", "ref": str(config / "missing-feed.json")})
    path.write_text(json.dumps({"sources": rows}), encoding="utf-8")
    code, _out, err = _update_on_a_terminal(capsys, monkeypatch)
    assert code == 0
    assert re.search(r"\r {10,}\rphronesis: source 'broken'", err)


def test_progress_outdated_draws_both_phases(config, capsys, monkeypatch):
    run(capsys, "install", "specification-writer", "-f")
    terminal = FakeTerminal()
    monkeypatch.setattr(sys, "stderr", terminal)
    assert cli.main(["outdated"]) == 0
    assert "reading sources [" in terminal.getvalue()
    assert "fetching skills [" in terminal.getvalue()
    capsys.readouterr()


def test_progress_import_draws_fetching_skills(config, capsys, monkeypatch):
    run(capsys, "install", "specification-writer", "-f")
    lock = config.parent / "lock.json"
    run(capsys, "export", str(lock))
    terminal = FakeTerminal()
    monkeypatch.setattr(sys, "stderr", terminal)
    assert cli.main(["import", str(lock), "-f"]) == 0
    assert "fetching skills [" in terminal.getvalue()
    capsys.readouterr()
