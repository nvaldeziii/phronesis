"""Retired sources and moved ids (SPEC item 14.12; skills plan section 7).

Local files and local bare repositories only; the feed reads of the
phronesis-skills ref are stubbed, so nothing reaches the network.
"""
import json
import os
import pathlib

import pytest

from phronesis import cli, harnesses, sources, state

OLD_REF = "https://git.example/old.git"
NEW_REF = sources.PHRONESIS_SKILLS_REF
OLD_ID = "oldsource.sample-skill"
NEW_ID = "phronesis.sample-skill"
SKILL_MD = ("---\nname: sample-skill\nversion: 1.2.0\n"
            "description: Harden a Linux server.\ncategory: security\n---\n"
            "# Sample Skill\nUse it.\n")
FIONA_ROW = {
    "name": "fiona", "id": "builtin.fiona", "version": "2.2.0",
    "source": "builtin", "harness": "vibe", "scope": "global",
    "path": "/x/fiona/SKILL.md", "files": ["SKILL.md", "MEMORIES.md"],
    "content_sha256": "abc", "protected": ["MEMORIES.md"],
    "installed": "2026-12-01T00:00:00",
}
MEMORIES = "# memories\n- a note\n"


@pytest.fixture(autouse=True)
def made_up_tables(monkeypatch):
    """Patch the migration tables with made-up values (SPEC item 14.12.0)."""
    monkeypatch.setattr(sources, "RETIRED_REFS", {OLD_REF: NEW_REF})
    monkeypatch.setattr(sources, "RETIRED_SOURCES",
                        {"oldsource": sources.PHRONESIS_NAME})
    monkeypatch.setattr(sources, "MOVED_IDS", {
        OLD_ID: NEW_ID, "builtin.fiona": "phronesis.fiona"})


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setenv("PHRONESIS_CONFIG", str(tmp_path / "cfg"))
    monkeypatch.setattr(sources, "DEFAULT_SOURCES", [
        {"name": "builtin", "ref": sources.BUILTIN_REF}])
    harnesses.HARNESS_REGISTRY["vibe"].home = tmp_path / "home"
    harnesses.HARNESS_REGISTRY["claude-code"].home = tmp_path / "claude-home"
    yield tmp_path
    harnesses.HARNESS_REGISTRY["vibe"].home = None
    harnesses.HARNESS_REGISTRY["claude-code"].home = None


def sources_file() -> pathlib.Path:
    return sources.sources_path()


def write_rows(rows) -> None:
    sources_file().parent.mkdir(parents=True, exist_ok=True)
    sources_file().write_text(json.dumps({"sources": rows}, indent=2),
                              encoding="utf-8")


def read_rows():
    return json.loads(sources_file().read_text(encoding="utf-8"))["sources"]


def run(capsys, *argv):
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def make_skill_tree(root: pathlib.Path) -> pathlib.Path:
    """A local skill folder with the two files of the real skill."""
    skill = root / "sample-skill"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(SKILL_MD, encoding="utf-8")
    (skill / "MEMORIES.md").write_text(MEMORIES, encoding="utf-8")
    return skill


def feed_for(source: str, skill_dir: pathlib.Path) -> str:
    """A feed text that holds the skill as a local install."""
    return json.dumps({"source": source, "skills": [{
        "id": f"{source}.sample-skill",
        "name": "sample-skill",
        "description": "Harden a Linux server.",
        "category": "security",
        "files": ["*.md", {"pattern": "MEMORIES.md", "protected": True}],
        "install": {"type": "local", "path": str(skill_dir)},
    }]})


def stub_feeds(monkeypatch, texts: dict[str, str]) -> None:
    """Answer the given refs with stub feed texts; other refs stay real."""
    real = sources.feed_text

    def fake(ref, environ=None, **kwargs):
        if ref in texts:
            return texts[ref], pathlib.Path(".")
        return real(ref, environ, **kwargs)

    monkeypatch.setattr(sources, "feed_text", fake)


# --- sources.json rows (14.12.1)


def test_retired_row_becomes_phronesis_and_warns_once(config, capsys):
    write_rows([{"name": "builtin", "ref": "builtin://"},
                {"name": "oldsource", "ref": OLD_REF}])
    rows = sources.registered()
    assert rows == [{"name": "builtin", "ref": "builtin://"},
                    {"name": "phronesis", "ref": NEW_REF}]
    err = capsys.readouterr().err
    assert err.count("sources.json updated") == 1
    assert ("phronesis: source 'oldsource' is now the default 'phronesis' "
            "source; sources.json updated") in err
    assert read_rows() == rows

    before = sources_file().read_text(encoding="utf-8")
    assert sources.registered() == rows
    assert "sources.json updated" not in capsys.readouterr().err
    assert sources_file().read_text(encoding="utf-8") == before


def test_message_names_the_retired_row_from_the_table(config, capsys,
                                                      monkeypatch):
    monkeypatch.setattr(sources, "RETIRED_REFS",
                        {"https://git.example/other.git": NEW_REF})
    write_rows([{"name": "othername",
                 "ref": "https://git.example/other.git"}])
    sources.registered()
    assert ("phronesis: source 'othername' is now the default 'phronesis' "
            "source; sources.json updated") in capsys.readouterr().err


def test_other_rows_keep_their_order(config):
    write_rows([{"name": "acme", "ref": "https://acme.example/feed.json"},
                {"name": "oldsource", "ref": OLD_REF},
                {"name": "other", "ref": "/srv/other"}])
    assert [row["name"] for row in sources.registered()] == [
        "acme", "phronesis", "other"]


def test_retired_row_is_dropped_when_phronesis_is_already_there(config):
    write_rows([{"name": "builtin", "ref": "builtin://"},
                {"name": "oldsource", "ref": OLD_REF},
                {"name": "phronesis", "ref": NEW_REF}])
    assert sources.registered() == [{"name": "builtin", "ref": "builtin://"},
                                    {"name": "phronesis", "ref": NEW_REF}]
    assert len(read_rows()) == 2


def test_read_only_sources_file_returns_the_rows_and_warns(config, capsys,
                                                           monkeypatch):
    write_rows([{"name": "oldsource", "ref": OLD_REF}])

    def refuse(path, text):
        raise OSError("read-only file system")

    monkeypatch.setattr(state, "atomic_write", refuse)
    assert sources.registered() == [{"name": "phronesis", "ref": NEW_REF}]
    err = capsys.readouterr().err
    assert "could not be updated" in err
    assert read_rows() == [{"name": "oldsource", "ref": OLD_REF}]


def test_source_remove_of_a_migrated_home_writes_the_new_rows(config, capsys):
    write_rows([{"name": "builtin", "ref": "builtin://"},
                {"name": "oldsource", "ref": OLD_REF}])
    code, _, err = run(capsys, "source", "remove", "builtin")
    assert code == 0, err
    assert read_rows() == [{"name": "phronesis", "ref": NEW_REF}]


# --- installed.json rows (14.12.2)


def owner_rows(skill_dir: pathlib.Path) -> list[dict]:
    """Two installs as the owner's machine records them (old ids and source)."""
    rows = []
    for harness, home in (("claude-code", "claude"), ("hermes", "hermes")):
        rows.append({
            "name": "sample-skill", "id": OLD_ID, "version": "1.2.0",
            "source": "oldsource", "harness": harness, "scope": "global",
            "path": str(skill_dir / home / "SKILL.md"),
            "files": ["SKILL.md", "MEMORIES.md"],
            "content_sha256": "abc", "resolved_commit": "c2f9db3",
            "protected": ["MEMORIES.md"], "installed": "2026-11-20T00:00:00",
        })
    return rows


def test_installed_rows_get_the_new_id_and_source(config, capsys):
    state_file = state.state_path()
    state_file.parent.mkdir(parents=True)
    before = owner_rows(config)
    state.save(before, state_file)
    other = {"name": "parser", "id": "acme.parser", "version": "2.0.0",
             "source": "acme", "harness": "vibe", "scope": "global",
             "path": "/x/SKILL.md", "files": ["SKILL.md"],
             "content_sha256": "def", "protected": [], "installed": "x"}
    state.save([*before, other], state_file)

    notes = state.migrate(state_file, sources.MOVED_IDS, sources.RETIRED_SOURCES)
    assert len(notes) == 2
    after = state.load(state_file)
    for old, new in zip(before, after[:2]):
        assert new["id"] == NEW_ID and new["source"] == "phronesis"
        for key in old:
            if key not in ("id", "source"):
                assert new[key] == old[key]
    assert after[2] == other  # other rows are untouched


def test_state_with_no_retired_values_is_not_rewritten(config):
    state_file = state.state_path()
    state_file.parent.mkdir(parents=True)
    state.save([{"name": "parser", "id": "acme.parser", "version": "1.0.0",
                 "source": "acme", "harness": "vibe", "scope": "global",
                 "path": "/x/SKILL.md", "files": [], "protected": [],
                 "installed": "x"}], state_file)
    os.utime(state_file, (1_000_000_000, 1_000_000_000))
    assert state.migrate(state_file, sources.MOVED_IDS,
                         sources.RETIRED_SOURCES) == []
    assert state_file.stat().st_mtime == 1_000_000_000


def test_read_only_installed_file_warns_and_the_run_goes_on(config, capsys,
                                                            monkeypatch):
    state_file = state.state_path()
    state_file.parent.mkdir(parents=True)
    state.save(owner_rows(config), state_file)

    def refuse(entries, path):
        raise OSError("read-only file system")

    monkeypatch.setattr(state, "save", refuse)
    code, out, err = run(capsys, "list")
    assert code == 0
    assert "could not be updated" in err
    assert "sample-skill" in out


# --- end to end with local files (14.12.2 to 14.12.3)


def install_old_then_retire(config, monkeypatch, capsys):
    """Install from a local feed that still says oldsource, then the owner's row."""
    skill = make_skill_tree(config / "skillsrc")
    feed = config / "old-feed.json"
    feed.write_text(feed_for("oldsource", skill), encoding="utf-8")
    write_rows([{"name": "builtin", "ref": "builtin://"},
                {"name": "oldsource", "ref": str(feed)}])
    code, _, err = run(capsys, "install", OLD_ID, "-f")
    assert code == 0, err
    write_rows([{"name": "builtin", "ref": "builtin://"},
                {"name": "oldsource", "ref": OLD_REF}])
    stub_feeds(monkeypatch, {NEW_REF: feed_for("phronesis", skill)})
    return skill


def test_migrated_home_updates_verifies_and_lists_phronesis(config, capsys,
                                                            monkeypatch):
    install_old_then_retire(config, monkeypatch, capsys)
    code, _, err = run(capsys, "list")
    assert code == 0
    assert all(row["source"] == "phronesis" and row["id"] == NEW_ID
               for row in state.load(state.state_path()))
    code, out, err = run(capsys, "update")
    assert code == 0, err
    assert "already up to date" in out and "nothing to update" in out
    code, out, err = run(capsys, "verify")
    assert code == 0, err
    assert "ok" in out and "missing" not in out


def test_old_id_still_installs_with_a_note(config, capsys, monkeypatch):
    skill = make_skill_tree(config / "skillsrc")
    write_rows([{"name": "builtin", "ref": "builtin://"},
                {"name": "phronesis", "ref": NEW_REF}])
    stub_feeds(monkeypatch, {NEW_REF: feed_for("phronesis", skill)})
    code, out, err = run(capsys, "install", OLD_ID, "-f")
    assert code == 0, err
    assert f"id '{OLD_ID}' moved to '{NEW_ID}'" in err
    assert "installed sample-skill 1.2.0" in out


def test_old_source_name_maps_with_a_note(config, capsys, monkeypatch):
    skill = make_skill_tree(config / "skillsrc")
    write_rows([{"name": "builtin", "ref": "builtin://"},
                {"name": "phronesis", "ref": NEW_REF}])
    stub_feeds(monkeypatch, {NEW_REF: feed_for("phronesis", skill)})
    code, out, err = run(capsys, "install", "--source", "oldsource",
                         "sample-skill", "-f")
    assert code == 0, err
    assert "source 'oldsource' is now 'phronesis'" in err
    assert "installed sample-skill 1.2.0" in out


def test_import_maps_the_old_id_and_source(config, capsys, monkeypatch):
    skill = make_skill_tree(config / "skillsrc")
    write_rows([{"name": "builtin", "ref": "builtin://"},
                {"name": "phronesis", "ref": NEW_REF}])
    stub_feeds(monkeypatch, {NEW_REF: feed_for("phronesis", skill)})
    lock = config / "old.lock.json"
    lock.write_text(json.dumps({"kind": "phronesis-lock", "schema": 2, "skills": [{
        "name": "sample-skill", "id": OLD_ID, "version": "1.2.0",
        "source": "oldsource", "harness": "vibe", "scope": "global"}]}),
        encoding="utf-8")
    code, out, err = run(capsys, "import", str(lock), "-f")
    assert code == 0, err
    assert "installed sample-skill 1.2.0" in out


def test_import_first_after_upgrade_migrates_the_old_install(config, capsys,
                                                             monkeypatch):
    """import as the first verb after the upgrade still renames the old row (14.12.2)."""
    install_old_then_retire(config, monkeypatch, capsys)
    harness = state.load(state.state_path())[0]["harness"]
    lock = config / "old.lock.json"
    lock.write_text(json.dumps({"kind": "phronesis-lock", "schema": 2, "skills": [{
        "name": "sample-skill", "id": OLD_ID, "version": "1.2.0",
        "source": "oldsource", "harness": harness, "scope": "global"}]}),
        encoding="utf-8")
    code, _, err = run(capsys, "import", str(lock), "-f")
    assert code == 0, err
    assert "cannot hold two ids" not in err
    assert all(row["id"] == NEW_ID and row["source"] == "phronesis"
               for row in state.load(state.state_path()))


# --- a moved id with another source prefix moves the source too (14.12.4)




def test_moved_id_with_another_prefix_moves_the_source():
    """builtin.fiona from builtin becomes phronesis.fiona from phronesis."""
    out = sources.migrated_row(FIONA_ROW)
    assert out["id"] == "phronesis.fiona" and out["source"] == "phronesis"
    for key, value in FIONA_ROW.items():
        if key not in ("id", "source"):
            assert out[key] == value


def test_moved_id_leaves_an_unrelated_source_alone():
    """oldsource.x -> phronesis.x changes the prefix; a custom source stays."""
    assert sources.migrated_row({"id": OLD_ID, "source": "x"})["source"] == "x"


def test_fiona_words_resolve_to_the_phronesis_entry(config, capsys,
                                                    monkeypatch, tmp_path):
    (tmp_path / "fiona").mkdir()
    (tmp_path / "fiona" / "SKILL.md").write_text(
        "---\nname: fiona\nversion: 2.3.0\ndescription: d\n"
        "category: productivity\n---\n# f\n", encoding="utf-8")
    text = json.dumps({"source": "phronesis", "skills": [{
        "id": "phronesis.fiona", "name": "fiona", "description": "d",
        "category": "productivity", "files": ["*.md"],
        "install": {"type": "local", "path": "fiona"}}]})
    monkeypatch.setattr(sources, "feed_text",
                        lambda ref, environ=None, **kw: (text, tmp_path))
    write_rows([{"name": "phronesis", "ref": NEW_REF}])
    feeds = sources.load_feeds()
    assert sources.resolve(feeds, "fiona").id == "phronesis.fiona"
    assert capsys.readouterr().err == ""
    assert sources.resolve(feeds, "builtin.fiona").id == "phronesis.fiona"
    assert "id 'builtin.fiona' moved to 'phronesis.fiona'" in capsys.readouterr().err


def test_installed_fiona_row_migrates_on_disk_once(config, capsys):
    """builtin.fiona moves to phronesis.fiona and source phronesis (14.12.4)."""
    state_file = state.state_path()
    state_file.parent.mkdir(parents=True)
    state.save([dict(FIONA_ROW)], state_file)
    cli._migrate_installed()
    err = capsys.readouterr().err
    assert err.count("moved from builtin.fiona to phronesis.fiona") == 1
    assert ("phronesis: fiona (vibe, global) moved from builtin.fiona "
            "to phronesis.fiona") in err
    row = state.load(state_file)[0]
    assert (row["id"], row["source"]) == ("phronesis.fiona", "phronesis")
    for key, value in FIONA_ROW.items():
        if key not in ("id", "source"):
            assert row[key] == value
    os.utime(state_file, (1_000_000_000, 1_000_000_000))
    cli._migrate_installed()
    assert capsys.readouterr().err == ""
    assert state_file.stat().st_mtime == 1_000_000_000
