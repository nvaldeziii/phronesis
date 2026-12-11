"""Tests for the audit.md fixes: atomic installs, locking, hashes, verify,
lock files, git URL policy, download and archive caps, id collisions,
harness detection, offline reads, and the source verbs (audit items 2
to 4, SPEC sections 6, 7, 8, 14)."""
import json
import os
import pathlib
import subprocess
import zipfile

import pytest

from phronesis import cli, harnesses, registry, sources, state

SKILL_MD = ("---\nname: {name}\nversion: {version}\n"
            "description: {description}\ncategory: {category}\n---\n"
            "# {name}\nUse it wisely.\n")


if os.name != "nt":  # the lock test below is POSIX only
    import fcntl


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setenv("PHRONESIS_CONFIG", str(tmp_path / "cfg"))
    monkeypatch.setenv("PHRONESIS_ALLOW_LOCAL_GIT", "1")
    harnesses.HARNESS_REGISTRY["vibe"].home = tmp_path / "home"
    harnesses.HARNESS_REGISTRY["claude-code"].home = tmp_path / "claude-home"
    yield tmp_path
    harnesses.HARNESS_REGISTRY["vibe"].home = None
    harnesses.HARNESS_REGISTRY["claude-code"].home = None


def run(capsys, *argv):
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def make_skill(root: pathlib.Path, name: str, version: str = "1.0.0") -> pathlib.Path:
    skill_dir = root / name
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        SKILL_MD.format(name=name, version=version,
                        description=f"The {name} skill", category="testing"),
        encoding="utf-8")
    return skill_dir


def write_feed(path: pathlib.Path, source: str, entries: list[dict]) -> None:
    for entry in entries:
        entry.setdefault("files", ["*.md"])
    path.write_text(json.dumps({"source": source, "skills": entries}, indent=2),
                    encoding="utf-8")


def register(name: str, ref: str) -> None:
    path = sources.sources_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = sources.registered()
    rows.append({"name": name, "ref": ref})
    path.write_text(json.dumps({"sources": rows}, indent=2), encoding="utf-8")


def local_feed(tmp: pathlib.Path, source: str, name: str, version: str = "1.0.0",
               extra_files: tuple[str, ...] = ()) -> pathlib.Path:
    """A local source with one skill; returns the feed path."""
    base = tmp / f"{source}-src"
    skill = make_skill(base, name, version)
    for relative in extra_files:
        target = skill / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"{relative} body\n", encoding="utf-8")
    feed = base / "feed.json"
    write_feed(feed, source, [{"id": f"{source}.{name}", "name": name,
                               "description": f"The {name} skill",
                               "category": "testing",
                               "install": {"type": "local", "path": name}}])
    register(source, str(feed))
    return feed


# --- 2.2 atomic, staged installs


def test_update_drops_files_the_new_version_removed(config, capsys, tmp_path):
    feed = local_feed(tmp_path, "acme", "tool", "1.0.0", ("old.md",))
    assert run(capsys, "install", "acme.tool", "-f")[0] == 0
    installed = config / "home" / ".vibe" / "skills" / "tool"
    assert (installed / "old.md").is_file()
    skill = tmp_path / "acme-src" / "tool"
    (skill / "old.md").unlink()
    (skill / "SKILL.md").write_text(
        SKILL_MD.format(name="tool", version="2.0.0",
                        description="The tool skill", category="testing"),
        encoding="utf-8")
    assert run(capsys, "update", "-f")[0] == 0
    assert not (installed / "old.md").exists()  # the old tree was replaced
    assert not list(installed.parent.glob(".tool.staging-*"))  # nothing left behind
    assert feed.is_file()


def test_failed_swap_leaves_the_old_tree_in_place(config, tmp_path, monkeypatch):
    local_feed(tmp_path, "acme", "tool")
    skill = sources.load_feeds()[1].entries[0]  # the acme feed (builtin is first)
    fetched, temp = sources.fetch(skill, sources.load_feeds())
    target = tmp_path / "skills"
    target.mkdir()
    (target / "tool").mkdir()
    (target / "tool" / "SKILL.md").write_text("old\n", encoding="utf-8")
    real_rename = cli.os.rename

    def failing(src, dst):
        if str(src).endswith("/tool") and str(dst).endswith("/tool"):  # the swap only
            raise OSError("disk trouble")
        return real_rename(src, dst)

    monkeypatch.setattr(cli.os, "rename", failing)
    with pytest.raises(OSError):
        cli.copy_skill(fetched, target, force=True)
    assert (target / "tool" / "SKILL.md").read_text(encoding="utf-8") == "old\n"
    temp.cleanup()


# --- 2.3 locking and atomic state writes


def test_state_save_is_atomic_and_leaves_no_temp_files(config):
    path = state.state_path()
    state.save([{"name": "x"}], path)
    assert json.loads(path.read_text(encoding="utf-8"))["schema"] == state.SCHEMA
    assert not list(path.parent.glob(".installed.json.*"))


def test_state_refuses_a_newer_schema(config):
    path = state.state_path()
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"schema": 99, "skills": []}), encoding="utf-8")
    with pytest.raises(state.StateError, match="newer"):
        state.load(path)


def test_schema_one_files_still_load(config):
    path = state.state_path()
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"skills": [{"name": "x"}]}), encoding="utf-8")
    assert state.load(path) == [{"name": "x"}]


@pytest.mark.skipif(os.name == "nt", reason="uses fcntl")
def test_locked_blocks_a_second_holder_until_released(config):
    path = state.state_path()
    with state.locked(path):
        lock_file = path.with_name(state.LOCK_NAME)
        with open(lock_file, "a+b") as other, pytest.raises(BlockingIOError):
            fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    with open(path.with_name(state.LOCK_NAME), "a+b") as other:
        fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)  # free now


# --- 3.1 and 3.4 hashes, verify, and local edits


def test_install_records_file_hashes_and_verify_passes(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool", extra_files=("notes.md",))
    run(capsys, "install", "acme.tool", "-f")
    code, out, _ = run(capsys, "verify")
    assert code == 0 and "ok" in out
    entry = state.load(state.state_path())[0]
    assert len(entry["content_sha256"]) == 64
    assert "notes.md" in entry["files"]


def test_verify_flags_a_modified_file(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool")
    run(capsys, "install", "acme.tool", "-f")
    installed = config / "home" / ".vibe" / "skills" / "tool" / "SKILL.md"
    installed.write_text(installed.read_text(encoding="utf-8") + "edit\n",
                         encoding="utf-8")
    code, out, _ = run(capsys, "verify")
    assert code == cli.EXIT_PROBLEMS
    assert "modified" in out and "changed SKILL.md" in out


def test_verify_json_and_missing_install(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool")
    run(capsys, "install", "acme.tool", "-f")
    (config / "home" / ".vibe" / "skills" / "tool" / "SKILL.md").unlink()
    code, out, _ = run(capsys, "verify", "--json")
    rows = json.loads(out)
    assert code == cli.EXIT_PROBLEMS
    assert rows[0]["status"] == "missing"


def test_update_warns_before_overwriting_local_edits(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool", "1.0.0")
    run(capsys, "install", "acme.tool", "-f")
    installed = config / "home" / ".vibe" / "skills" / "tool" / "SKILL.md"
    installed.write_text(installed.read_text(encoding="utf-8") + "mine\n",
                         encoding="utf-8")
    skill = tmp_path / "acme-src" / "tool" / "SKILL.md"
    skill.write_text(SKILL_MD.format(name="tool", version="2.0.0",
                                     description="The tool skill", category="testing"),
                     encoding="utf-8")
    code, out, _ = run(capsys, "update", "-f")
    assert code == 0
    assert "local edits will be overwritten: SKILL.md" in out
    assert "updated tool 1.0.0 -> 2.0.0" in out


def test_outdated_reports_a_newer_origin(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool", "1.0.0")
    run(capsys, "install", "acme.tool", "-f")
    skill = tmp_path / "acme-src" / "tool" / "SKILL.md"
    skill.write_text(SKILL_MD.format(name="tool", version="2.0.0",
                                     description="The tool skill", category="testing"),
                     encoding="utf-8")
    code, out, _ = run(capsys, "outdated", "--json")
    rows = json.loads(out)
    assert code == 0
    assert rows[0]["status"] == "outdated" and rows[0]["latest"] == "2.0.0"


def test_outdated_with_a_word_shows_only_that_skill(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool")
    local_feed(tmp_path, "acme2", "other")
    run(capsys, "install", "acme.tool", "-f")
    run(capsys, "install", "acme2.other", "-f", "--harness", "claude-code")
    run(capsys, "install", "acme.tool", "-f", "--harness", "claude-code")
    for word in ("tool", "acme.tool"):  # a name or an id (SPEC item 15.9.1.2)
        code, out, _ = run(capsys, "outdated", word)
        assert code == 0
        assert len(out.splitlines()) == 2 and "other" not in out
        assert "(vibe, global)" in out and "(claude-code, global)" in out


def test_outdated_unknown_word_exits_two_and_fetches_nothing(config, capsys, tmp_path, monkeypatch):
    local_feed(tmp_path, "acme", "tool")
    run(capsys, "install", "acme.tool", "-f")

    def boom(*_args, **_kwargs):
        raise AssertionError("fetched")
    monkeypatch.setattr(cli.sources, "fetch", boom)
    code, out, err = run(capsys, "outdated", "tol")
    assert code == 2 and out == "" and "did you mean: tool" in err


def test_outdated_with_nothing_installed(config, capsys):
    code, out, _ = run(capsys, "outdated")
    assert code == 0 and out == "nothing installed\n"


# --- 2.4 ids: a name cannot hold two ids in one scope


def test_a_name_cannot_hold_two_ids_in_one_scope(config, capsys, tmp_path):
    local_feed(tmp_path, "first", "parser")
    local_feed(tmp_path, "second", "parser")
    assert run(capsys, "install", "first.parser", "-f")[0] == 0
    code, _, err = run(capsys, "install", "second.parser", "-f")
    assert code == 2
    assert "already installed from 'first.parser'" in err


def test_update_follows_the_recorded_id(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool", "1.0.0")
    run(capsys, "install", "acme.tool", "-f")
    entry = state.load(state.state_path())[0]
    assert entry["id"] == "acme.tool"  # recorded so update resolves by id (2.4.2)


# --- 2.5 no import-time bundle scan


def test_registry_has_no_import_time_scan():
    assert not hasattr(registry, "SKILLS")
    assert not hasattr(registry, "CATEGORIES")
    assert "specification-writer" in registry.load_skills()


# --- 3.2 git URL policy


@pytest.mark.parametrize("url", [
    "ssh://git@example.org/repo.git",
    "git@example.org:repo.git",
    "http://example.org/repo.git",
    "-oProxyCommand=evil",
])
def test_git_urls_outside_https_are_refused(url, monkeypatch):
    monkeypatch.delenv("PHRONESIS_ALLOW_LOCAL_GIT", raising=False)
    assert sources.check_git_url(url) is not None


def test_https_git_urls_are_allowed(monkeypatch):
    monkeypatch.delenv("PHRONESIS_ALLOW_LOCAL_GIT", raising=False)
    assert sources.check_git_url("https://example.org/repo.git") is None


def test_local_git_urls_need_the_opt_in(monkeypatch):
    monkeypatch.delenv("PHRONESIS_ALLOW_LOCAL_GIT", raising=False)
    assert sources.check_git_url("file:///tmp/repo") is not None
    monkeypatch.setenv("PHRONESIS_ALLOW_LOCAL_GIT", "1")
    assert sources.check_git_url("file:///tmp/repo") is None


def test_a_feed_entry_with_an_ssh_git_url_is_skipped(config, tmp_path, capsys):
    feed = tmp_path / "bad.json"
    write_feed(feed, "bad", [{"id": "bad.tool", "name": "tool",
                              "description": "x", "category": "testing",
                              "install": {"type": "git",
                                          "url": "ssh://git@example.org/t.git"}}])
    register("bad", str(feed))
    feeds = sources.load_feeds()
    assert [e.id for f in feeds if f.name == "bad" for e in f.entries] == []
    assert "not https" in capsys.readouterr().err  # warned on stderr


# --- 2.6 download and archive caps


def test_download_over_the_byte_cap_is_refused(config, tmp_path, monkeypatch):
    blob = tmp_path / "big.bin"
    blob.write_bytes(b"x" * 4096)
    monkeypatch.setattr(sources, "MAX_DOWNLOAD_BYTES", 1024)
    with pytest.raises(sources.SourcesError, match="exceeds"):
        sources._download(blob.as_uri(), tmp_path / "out" / "big.bin")
    assert not (tmp_path / "out" / "big.bin").exists()


def test_archive_over_the_member_cap_is_refused(config, tmp_path, monkeypatch):
    archive = tmp_path / "pack.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("a.md", "a")
        zf.writestr("b.md", "b")
    monkeypatch.setattr(sources, "MAX_ARCHIVE_MEMBERS", 1)
    with pytest.raises(sources.SourcesError, match="members exceed"):
        sources._extract_zip_safe(archive, tmp_path / "root")


# --- 2.1 cache, offline, and the source verbs


def test_offline_with_no_cache_skips_remote_sources(config, capsys):
    register("remote", "https://example.org/feed.json")
    feeds = sources.load_feeds(offline=True)
    assert all(feed.name != "remote" for feed in feeds)
    assert "not cached and --offline" in capsys.readouterr().err


def test_source_list_json_shows_the_registered_rows(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool")
    code, out, _ = run(capsys, "source", "list", "--json")
    names = [row["name"] for row in json.loads(out)]
    assert code == 0 and "builtin" in names and "acme" in names


def test_source_remove_keeps_installed_skills(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool")
    run(capsys, "install", "acme.tool", "-f")
    code, out, _ = run(capsys, "source", "remove", "acme")
    assert code == 0 and "installed skills stay" in out
    assert (config / "home" / ".vibe" / "skills" / "tool" / "SKILL.md").is_file()
    assert "acme" not in [row["name"] for row in sources.registered()]


def test_source_remove_unknown_name_exits_two(config, capsys):
    code, _, err = run(capsys, "source", "remove", "nonesuch")
    assert code == 2 and "no registered source" in err


def test_source_update_reports_the_count(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool")
    code, out, _ = run(capsys, "source", "update")
    assert code == 0 and out.startswith("refreshed")


# --- 2.4 lock files: export and import (4.4.4)


def test_export_then_import_reinstalls_the_set(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool")
    run(capsys, "install", "acme.tool", "-f")
    lock = tmp_path / "phronesis.lock.json"
    assert run(capsys, "export", str(lock))[0] == 0
    run(capsys, "uninstall", "tool")
    assert not (config / "home" / ".vibe" / "skills" / "tool").exists()
    code, _out, err = run(capsys, "import", str(lock), "-f")
    assert code == 0, err
    assert (config / "home" / ".vibe" / "skills" / "tool" / "SKILL.md").is_file()


def test_import_rejects_a_file_that_is_not_a_lock(config, capsys, tmp_path):
    bogus = tmp_path / "bogus.json"
    bogus.write_text('{"skills": []}', encoding="utf-8")
    code, _, err = run(capsys, "import", str(bogus), "-f")
    assert code == 2 and "not a phronesis lock file" in err


# --- 4.1 harnesses


def test_default_harness_follows_detection(config, capsys, tmp_path):
    assert harnesses.default_name() == "vibe"  # nothing detected: the fallback
    (tmp_path / "claude-home" / ".claude").mkdir(parents=True)
    assert harnesses.default_name() == "claude-code"


def test_harness_all_installs_into_every_harness(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool")
    code, _, err = run(capsys, "install", "acme.tool", "-f", "--harness", "all")
    assert code == 0, err
    assert (config / "home" / ".vibe" / "skills" / "tool" / "SKILL.md").is_file()
    assert (config / "claude-home" / ".claude" / "skills" / "tool" / "SKILL.md").is_file()


def test_claude_code_harness_installs_into_its_skills_dir(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool")
    code, _, err = run(capsys, "install", "acme.tool", "-f", "--harness", "claude-code")
    assert code == 0, err
    assert (config / "claude-home" / ".claude" / "skills" / "tool" / "SKILL.md").is_file()


# --- 3.4 protected prompts never choose unattended with --yes (4.4.5)


def test_yes_refuses_to_choose_on_a_protected_conflict():
    with pytest.raises(cli.UsageError, match="will not choose"):
        cli.prompt_skip_or_overwrite("tool: MEMORIES.md differs", False,
                                     lambda _: "o", assume_yes=True)


def test_a_harness_transform_reshapes_the_staged_copy(config, capsys, tmp_path, monkeypatch):
    class Marking(harnesses.VibeHarness):
        def transform(self, skill_dir):
            (skill_dir / "TRANSFORMED").write_text("yes\n", encoding="utf-8")

    monkeypatch.setitem(harnesses.HARNESS_REGISTRY, "vibe", Marking())
    harnesses.HARNESS_REGISTRY["vibe"].home = config / "home"
    local_feed(tmp_path, "acme", "tool")
    assert run(capsys, "install", "acme.tool", "-f", "--harness", "vibe")[0] == 0
    assert (config / "home" / ".vibe" / "skills" / "tool" / "TRANSFORMED").is_file()


def test_yes_still_confirms_a_plan(config, capsys, tmp_path):
    local_feed(tmp_path, "acme", "tool")
    code, out, _ = run(capsys, "install", "acme.tool", "-y")
    assert code == 0 and "installed tool" in out


def test_a_harness_declares_no_memory_file_by_default():
    assert harnesses.HARNESS_REGISTRY["vibe"].memory_file() is None
    assert harnesses.HARNESS_REGISTRY["claude-code"].memory_file() is None


def test_an_unpinned_git_install_warns(config, tmp_path, capsys):
    repo = tmp_path / "unpinned"
    make_skill(repo, "unpinned", "1.0.0")
    feed = repo / "feed.json"
    write_feed(feed, "git", [{"id": "git.unpinned", "name": "unpinned",
                              "description": "d", "category": "testing",
                              "install": {"type": "git", "url": (repo / "unpinned").as_uri()}}])
    register("git", str(feed))
    feeds = sources.load_feeds()
    entry = sources.resolve(feeds, "git.unpinned")
    subprocess.run(["git", "init", "-q", str(repo / "unpinned")], check=True)
    subprocess.run(["git", "-C", str(repo / "unpinned"), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo / "unpinned"), "-c", "user.name=t",
                    "-c", "user.email=t@example.org", "commit", "-q", "-m", "one"], check=True)
    _skill, temp = sources.fetch(entry, feeds)
    temp.cleanup()
    assert "no ref pinned" in capsys.readouterr().err
