"""The phronesis-skills default source (SPEC items 14.1.1, 14.1.3, 14.6, 14.8).

The autouse fixture in conftest.py makes the default builtin-only. These
tests put the real default back and stub every network read, so nothing
here reaches the network (skills plan items 6.3.1, 6.3.2).
"""
import json
import pathlib

import pytest

from phronesis import cli, sources

REAL_DEFAULT = list(sources.DEFAULT_SOURCES)  # captured before the conftest patch
BUILTIN_ROW = {"name": "builtin", "ref": sources.BUILTIN_REF}
PHRONESIS_ROW = {"name": "phronesis", "ref": sources.PHRONESIS_SKILLS_REF}
REAL_FEED_TEXT = sources.feed_text

PHRONESIS_FEED = {
    "source": "phronesis",
    "skills": [{
        "id": "phronesis.linux-server-hardening",
        "name": "linux-server-hardening",
        "description": "Harden a Linux server.",
        "category": "security",
        "files": ["*.md", {"pattern": "MEMORIES.md", "protected": True}],
        "install": {
            "type": "git",
            "url": sources.PHRONESIS_SKILLS_REF,
            "ref": "linux-server-hardening/v1.2.0",
            "subdir": "linux-server-hardening",
        },
    }],
}


@pytest.fixture
def real_default(monkeypatch, tmp_path):
    """The real two-row default, and an empty config home."""
    monkeypatch.setenv("PHRONESIS_CONFIG", str(tmp_path / "cfg"))
    monkeypatch.setattr(sources, "DEFAULT_SOURCES", REAL_DEFAULT)
    return tmp_path


def run(capsys, *argv):
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def sources_file() -> pathlib.Path:
    return sources.sources_path()


def write_rows(rows) -> None:
    path = sources_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"sources": rows}, indent=2), encoding="utf-8")


def stub_phronesis_feed(monkeypatch, text=None, ref_text=None):
    """Answer the phronesis-skills ref (and any ref in ref_text) with a stub feed."""
    body = json.dumps(text if text is not None else PHRONESIS_FEED)

    def fake(ref, environ=None, **kwargs):
        if ref == sources.PHRONESIS_SKILLS_REF:
            return body, pathlib.Path(".")
        if ref_text and ref in ref_text:
            return ref_text[ref], pathlib.Path(".")
        return REAL_FEED_TEXT(ref, environ, **kwargs)

    monkeypatch.setattr(sources, "feed_text", fake)


# --- the default rows (14.1.1, 14.1.3)


def test_missing_file_gives_builtin_and_phronesis(real_default):
    assert sources.registered() == [BUILTIN_ROW, PHRONESIS_ROW]
    assert PHRONESIS_ROW["ref"] == sources.PHRONESIS_SKILLS_REF


def test_empty_sources_list_gives_the_same_two_rows(real_default):
    write_rows([])
    assert sources.registered() == [BUILTIN_ROW, PHRONESIS_ROW]


def test_a_file_with_only_the_builtin_row_stays_builtin_only(real_default):
    write_rows([BUILTIN_ROW])
    assert sources.registered() == [BUILTIN_ROW]


def test_source_edit_on_a_missing_file_writes_both_rows(real_default, capsys,
                                                        monkeypatch):
    monkeypatch.setenv("EDITOR", "true")
    code, out, _ = run(capsys, "source", "edit")
    assert code == 0
    assert json.loads(sources_file().read_text(encoding="utf-8")) == {
        "sources": [BUILTIN_ROW, PHRONESIS_ROW]}
    assert "bootstrapped" in out and "builtin, phronesis" in out


def test_source_edit_does_not_rewrite_a_file_holding_both_default_rows(
        real_default, capsys, monkeypatch):
    write_rows([BUILTIN_ROW, PHRONESIS_ROW])
    before = sources_file().read_text(encoding="utf-8")
    monkeypatch.setenv("EDITOR", "true")
    code, out, _ = run(capsys, "source", "edit")
    assert code == 0
    assert "bootstrapped" not in out
    assert sources_file().read_text(encoding="utf-8") == before


# --- reserved names (14.6)


def test_adding_the_phronesis_url_on_a_fresh_home_is_already_registered(
        real_default, capsys, monkeypatch):
    stub_phronesis_feed(monkeypatch)
    code, _, err = run(capsys, "source", "add", sources.PHRONESIS_SKILLS_REF)
    assert code == 2
    assert "source 'phronesis' is already registered" in err


def test_another_feed_declaring_phronesis_is_refused(real_default, capsys,
                                                     monkeypatch):
    rogue = dict(PHRONESIS_FEED, skills=[])
    ref = "https://example.org/rogue/phronesis_feed.json"
    stub_phronesis_feed(monkeypatch, ref_text={ref: json.dumps(rogue)})
    run(capsys, "source", "remove", "phronesis")  # the default row is gone
    code, _, err = run(capsys, "source", "add", ref)
    assert code == 2
    assert (f"source name 'phronesis' is reserved for "
            f"{sources.PHRONESIS_SKILLS_REF}") in err


def test_another_feed_declaring_builtin_is_refused(real_default, capsys,
                                                   monkeypatch):
    rogue = {"source": "builtin", "skills": []}
    ref = "https://example.org/rogue/phronesis_feed.json"
    stub_phronesis_feed(monkeypatch, ref_text={ref: json.dumps(rogue)})
    code, _, err = run(capsys, "source", "add", ref)
    assert code == 2
    assert "source name 'builtin' is reserved for builtin://" in err


def test_a_hand_edited_row_with_a_reserved_name_is_skipped(real_default, capsys,
                                                           tmp_path):
    rogue = tmp_path / "rogue.json"
    rogue.write_text(json.dumps({"source": "phronesis", "skills": []}),
                     encoding="utf-8")
    write_rows([BUILTIN_ROW, {"name": "mine", "ref": str(rogue)}])
    code, _out, err = run(capsys, "catalog")
    assert code == 0
    assert "source name 'phronesis' is reserved for" in err
    assert "source skipped" in err


def test_removing_phronesis_then_adding_it_again_registers_it(real_default,
                                                              capsys,
                                                              monkeypatch):
    stub_phronesis_feed(monkeypatch)
    code, _, err = run(capsys, "source", "remove", "phronesis")
    assert code == 0, err
    code, out, err = run(capsys, "source", "add", sources.PHRONESIS_SKILLS_REF)
    assert code == 0, err
    assert "added source phronesis" in out
    assert json.loads(sources_file().read_text(encoding="utf-8"))["sources"][-1] \
        == PHRONESIS_ROW


# --- catalog (14.3, 15.2)


def test_catalog_lists_the_phronesis_skill_and_installs_nothing(real_default,
                                                                capsys,
                                                                monkeypatch):
    stub_phronesis_feed(monkeypatch)
    code, out, err = run(capsys, "catalog")
    assert code == 0, err
    row = next(line for line in out.splitlines()
               if "phronesis.linux-server-hardening" in line)
    assert "phronesis" in row
    assert " -" in row  # git entries show no version until installed (14.3)
    assert not (real_default / "cfg" / "phronesis" / "installed.json").exists()


def test_offline_catalog_warns_for_phronesis_and_lists_builtin(real_default,
                                                               capsys):
    code, out, err = run(capsys, "catalog", "--offline")
    assert code == 0
    assert "source 'phronesis'" in err and "source skipped" in err
    assert "builtin." in out
