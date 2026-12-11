"""Source-feed tests: registration, feeds, fetch, source add (SPEC 14)."""
import hashlib
import json
import pathlib
import subprocess
import zipfile

import pytest

from phronesis import cli, harnesses, sources, state

SKILL_MD = ("---\nname: {name}\nversion: {version}\n"
            "description: {description}\ncategory: {category}\n---\n"
            "# {name}\nUse it wisely.\n")


@pytest.fixture
def config(tmp_path, monkeypatch):
    """An isolated config home and an isolated vibe home."""
    monkeypatch.setenv("PHRONESIS_CONFIG", str(tmp_path / "cfg"))
    monkeypatch.setenv("PHRONESIS_ALLOW_LOCAL_GIT", "1")  # file:// test repos (audit 3.2)
    harnesses.HARNESS_REGISTRY["vibe"].home = tmp_path / "home"
    # the claude-code home is empty, so detection falls back to vibe
    harnesses.HARNESS_REGISTRY["claude-code"].home = tmp_path / "claude-home"
    yield tmp_path
    harnesses.HARNESS_REGISTRY["vibe"].home = None
    harnesses.HARNESS_REGISTRY["claude-code"].home = None


def make_skill(root: pathlib.Path, name: str, version: str = "1.0.0") -> None:
    skill_dir = root / name
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        SKILL_MD.format(name=name, version=version,
                        description=f"The {name} skill", category="testing"),
        encoding="utf-8")


def write_feed(path: pathlib.Path, source: str, entries: list[dict]) -> None:
    for entry in entries:  # default whitelist unless the test opts out
        entry.setdefault("files", ["*.md"])
    path.write_text(json.dumps({"source": source, "skills": entries}, indent=2),
                    encoding="utf-8")


def register(config: pathlib.Path, name: str, ref: str) -> None:
    path = sources.sources_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = sources.registered()
    rows.append({"name": name, "ref": ref})
    path.write_text(json.dumps({"sources": rows}, indent=2), encoding="utf-8")


# --- registration (SPEC items 14.1, 14.1.1)


def test_missing_sources_file_means_the_default(config):
    assert sources.registered() == sources.DEFAULT_SOURCES


def test_empty_sources_list_means_the_default(config):
    path = sources.sources_path()
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"sources": []}), encoding="utf-8")
    assert sources.registered() == sources.DEFAULT_SOURCES  # 14.1


def test_broken_sources_file_raises(config):
    path = sources.sources_path()
    path.parent.mkdir(parents=True)
    path.write_text("not json", encoding="utf-8")
    with pytest.raises(sources.SourcesError):
        sources.registered()


# --- feed parsing (SPEC items 14.2, 14.2.1)


def test_feed_entry_with_a_version_key_is_skipped(config, tmp_path):
    feed = tmp_path / "acme.json"
    make_skill(tmp_path, "parser")
    write_feed(feed, "acme", [
        {"id": "acme.parser", "name": "parser",
         "description": "parse things", "category": "testing",
         "version": "1.0.0",
         "install": {"type": "local", "path": "parser"}},
        {"id": "acme.other", "name": "other",
         "description": "other things", "category": "testing",
         "install": {"type": "local", "path": "other"}},
    ])
    make_skill(tmp_path, "other")
    _name, entries = sources.parse_feed(feed.read_text(encoding="utf-8"),
                                        source_hint=str(feed))
    assert [entry["name"] for entry in entries] == ["other"]


def test_feed_ids_must_be_group_name(config, tmp_path):
    make_skill(tmp_path, "parser")
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "parser", "name": "parser",  # no group
         "description": "x", "category": "testing",
         "install": {"type": "local", "path": "parser"}},
    ])
    _name, entries = sources.parse_feed(feed.read_text(encoding="utf-8"),
                                        source_hint=str(feed))
    assert entries == []


def test_local_feed_reads_live_versions(config, tmp_path):
    make_skill(tmp_path, "parser", version="3.2.1")
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "install": {"type": "local", "path": "parser"}},
    ])
    register(config, "acme", str(feed))
    entries = sources.catalog(sources.load_feeds())
    fetched = [e for e in entries if e.id == "acme.parser"]
    assert fetched and fetched[0].version == "3.2.1"  # live (14.3)


# --- install flows through feeds (SPEC items 14.2.2, 14.5)


def test_install_from_a_local_source_by_id(config, tmp_path, capsys):
    make_skill(tmp_path, "parser", version="3.2.1")
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "install": {"type": "local", "path": "parser"}},
    ])
    register(config, "acme", str(feed))

    code, out, err = _run(cli, capsys, "install", "acme.parser", "-f")
    assert code == 0, err
    assert "installed parser 3.2.1" in out
    entries = state.load(state.state_path())
    assert entries[0]["source"] == "acme" and entries[0]["id"] == "acme.parser"


def _run(cli, capsys, *argv):
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def test_install_from_a_git_source(config, tmp_path, capsys):
    repo = tmp_path / "frobnicate-skill"
    repo.mkdir()  # the repo root IS the skill dir (SPEC item 14.2.2.3)
    (repo / "SKILL.md").write_text(
        SKILL_MD.format(name="frobnicate", version="9.9.9",
                        description="The frobnicate skill",
                        category="testing"), encoding="utf-8")
    identity = ["-c", "user.name=test", "-c", "user.email=t@example.org"]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), *identity, "commit", "-q",
                   "-m", "one"], check=True)
    subprocess.run(["git", "-C", str(repo), "tag", "v9.9.9"], check=True)
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "acme.frobnicate", "name": "frobnicate",
         "description": "The frobnicate skill", "category": "testing",
         "install": {"type": "git", "url": repo.as_uri(), "ref": "v9.9.9"}},
    ])
    register(config, "acme", str(feed))

    code, out, err = _run(cli, capsys, "install", "acme.frobnicate", "-f")
    assert code == 0, err
    assert "installed frobnicate 9.9.9" in out
    target = config / "home" / ".vibe" / "skills" / "frobnicate" / "SKILL.md"
    assert target.is_file()
    assert not (config / "home" / ".vibe" / "skills" / "frobnicate"
                / ".git").exists()  # SPEC item 14.2.2.3


def test_install_from_an_archive_with_sha256(config, tmp_path, capsys):
    make_skill(tmp_path / "stage", "parser", version="2.0.0")
    archive = tmp_path / "parser.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.write(tmp_path / "stage" / "parser" / "SKILL.md", "parser/SKILL.md")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "install": {"type": "archive", "url": archive.as_uri(),
                     "sha256": digest, "subdir": "parser"}},
    ])
    register(config, "acme", str(feed))

    code, out, err = _run(cli, capsys, "install", "acme.parser", "-f")
    assert code == 0, err
    assert "installed parser 2.0.0" in out
    assert (config / "home" / ".vibe" / "skills" / "parser"
            / "SKILL.md").is_file()


def test_archive_with_a_bad_sha256_is_refused(config, tmp_path, capsys):
    make_skill(tmp_path / "stage", "parser", version="2.0.0")
    archive = tmp_path / "parser.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.write(tmp_path / "stage" / "parser" / "SKILL.md", "parser/SKILL.md")
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "install": {"type": "archive", "url": archive.as_uri(),
                     "sha256": "0" * 64, "subdir": "parser"}},
    ])
    register(config, "acme", str(feed))

    code, _, err = _run(cli, capsys, "install", "acme.parser", "-f")
    assert code == 2
    assert "sha256 mismatch" in err
    assert not (config / "home" / ".vibe" / "skills" / "parser").exists()


def test_archive_with_an_escaping_member_is_refused(config, tmp_path, capsys):
    archive = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("../evil.txt", "broken out")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "acme.evil", "name": "evil",
         "description": "The evil skill", "category": "testing",
         "install": {"type": "archive", "url": archive.as_uri(),
                     "sha256": digest}},
    ])
    register(config, "acme", str(feed))

    code, _, err = _run(cli, capsys, "install", "acme.evil", "-f")
    assert code == 2
    assert "escapes the extraction root" in err
    assert not (tmp_path / "evil.txt").exists()


def test_fetched_skill_with_a_wrong_name_is_refused(config, tmp_path, capsys):
    make_skill(tmp_path, "notthename")
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "install": {"type": "local", "path": "notthename"}},
    ])
    register(config, "acme", str(feed))

    code, _, err = _run(cli, capsys, "install", "acme.parser", "-f")
    assert code == 2
    assert "does not match the entry name" in err


# --- collisions and --source (SPEC items 14.4, 3.11.2)


def test_source_add_registers_and_is_usable(config, tmp_path, capsys):
    make_skill(tmp_path, "parser")
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "install": {"type": "local", "path": "parser"}},
    ])

    code, out, err = _run(cli, capsys, "source", "add", str(feed))
    assert code == 0, err
    assert "added source acme" in out
    code, out, _ = _run(cli, capsys, "catalog")
    assert "acme.parser" in out

    code, _, err = _run(cli, capsys, "source", "add", str(feed))
    assert code == 2
    assert "source 'acme' is already registered" in err


def test_colliding_name_resolves_to_the_first_source(config, tmp_path):
    make_skill(tmp_path / "a", "parser", version="1.0.0")
    make_skill(tmp_path / "b", "parser", version="2.0.0")
    feed_a = tmp_path / "a" / "a.json"
    feed_b = tmp_path / "b" / "b.json"
    write_feed(feed_a, "first", [
        {"id": "first.parser", "name": "parser",
         "description": "parser one", "category": "testing",
         "install": {"type": "local", "path": "parser"}}])
    write_feed(feed_b, "second", [
        {"id": "second.parser", "name": "parser",
         "description": "parser two", "category": "testing",
         "install": {"type": "local", "path": "parser"}}])
    register(tmp_path, "first", str(feed_a))
    register(tmp_path, "second", str(feed_b))

    feeds = sources.load_feeds()
    # audit 3.3: a bare name shared by two sources is refused, not guessed
    with pytest.raises(sources.AmbiguousError, match="first.parser"):
        sources.resolve(feeds, "parser")
    assert sources.resolve(feeds, "first.parser").version == "1.0.0"
    assert sources.resolve(feeds, "second.parser").version == "2.0.0"
    assert sources.resolve(feeds, "parser",
                           source="second").version == "2.0.0"


# --- repo refs and default ref resolution (SPEC items 14.1.2, 14.2.2.3)


def make_repo(path: pathlib.Path, version: str, source: str = "acme",
              name: str = "parser", ref: str | None = None) -> pathlib.Path:
    """A single-skill git repo plus its phronesis_feed.json, committed."""
    path.mkdir(parents=True)
    (path / "SKILL.md").write_text(
        SKILL_MD.format(name=name, version=version,
                        description=f"The {name} skill", category="testing"),
        encoding="utf-8")
    install = {"type": "git", "url": path.as_uri()}  # points at itself
    if ref is not None:
        install["ref"] = ref
    (path / "phronesis_feed.json").write_text(json.dumps(
        {"source": source, "skills": [
            {"id": f"{source}.{name}", "name": name,
             "description": f"The {name} skill", "category": "testing",
             "files": ["*.md"], "install": install}]}, indent=2),
        encoding="utf-8")
    identity = ["-c", "user.name=test", "-c", "user.email=t@example.org"]
    for command in (["git", "init", "-q", str(path)],
                    ["git", "-C", str(path), "add", "."],
                    ["git", "-C", str(path), *identity, "commit", "-q",
                     "-m", "one"]):
        subprocess.run(command, check=True)
    return path


def test_git_repo_ref_resolves_phronesis_feed_json(config, tmp_path, capsys):
    # SPEC item 14.1.2: a bare repository ref resolves the
    # conventional phronesis_feed.json at its root
    make_repo(tmp_path / "hardening.git", "3.0.0", source="oldsource",
              name="hardening")
    ref = (tmp_path / "hardening.git").as_uri()

    code, out, err = _run(cli, capsys, "source", "add", ref)
    assert code == 0, err
    assert "added source oldsource" in out
    code, out, _ = _run(cli, capsys, "catalog")
    assert "oldsource.hardening" in out
    code, out, err = _run(cli, capsys, "install", "oldsource.hardening", "-f")
    assert code == 0, err
    assert "installed hardening 3.0.0" in out  # no tags: default branch


def test_git_install_ref_defaults_to_latest_roller(config, tmp_path, capsys):
    # SPEC item 14.2.2.3: latest beats stable beats the branch
    src = tmp_path / "hardening.git"
    make_repo(src, "1.0.0", source="oldsource", name="hardening")
    subprocess.run(["git", "-C", str(src), "tag", "stable"], check=True)
    skill = src / "SKILL.md"
    skill.write_text(SKILL_MD.format(name="hardening", version="9.9.9",
                                     description="The hardening skill",
                                     category="testing"), encoding="utf-8")
    subprocess.run(["git", "-C", str(src), "add", "."], check=True)
    subprocess.run(["git", "-C", str(src), "-c", "user.name=t",
                    "-c", "user.email=t@e", "commit", "-q", "-m", "two"],
                   check=True)
    subprocess.run(["git", "-C", str(src), "tag", "latest"], check=True)
    skill.write_text(SKILL_MD.format(name="hardening", version="5.0.0",
                                     description="The hardening skill",
                                     category="testing"), encoding="utf-8")
    subprocess.run(["git", "-C", str(src), "add", "."], check=True)
    subprocess.run(["git", "-C", str(src), "-c", "user.name=t",
                    "-c", "user.email=t@e", "commit", "-q", "-m", "three"],
                   check=True)

    register(config, "oldsource", str(src))
    code, out, err = _run(cli, capsys, "install", "hardening", "-f")
    assert code == 0, err
    assert "installed hardening 9.9.9" in out  # the latest roller tag


def test_directory_ref_resolves_phronesis_feed_json(config, tmp_path, capsys):
    make_skill(tmp_path / "share", "parser", version="4.3.2")
    share = tmp_path / "share"
    write_feed(share / "phronesis_feed.json", "acme", [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "install": {"type": "local", "path": "."}}])

    code, out, err = _run(cli, capsys, "source", "add", str(share))
    assert code == 0, err
    assert "added source acme" in out
    code, out, _ = _run(cli, capsys, "catalog")
    assert "acme.parser" in out


# --- the files whitelist (SPEC item 14.2.1)


def test_feed_entry_without_files_is_skipped(config, tmp_path, capsys):
    # SPEC item 14.2.1: an entry without a files whitelist never loads
    make_skill(tmp_path, "parser")
    feed = tmp_path / "acme.json"
    entries = [{"id": "acme.parser", "name": "parser",
                "description": "The parser skill", "category": "testing",
                "install": {"type": "local", "path": "parser"}}]
    feed.write_text(json.dumps({"source": "acme", "skills": entries},
                               indent=2), encoding="utf-8")
    register(config, "acme", str(feed))
    code, _, err = _run(cli, capsys, "install", "acme.parser", "-f")
    assert code == 2
    assert "needs a non-empty 'files' list" in err


def test_install_materializes_only_the_whitelisted_files(config, tmp_path,
                                                         capsys):
    # SPEC item 14.2.1: files that match no pattern never reach the
    # harness; "*" crosses "/" so *.md covers the whole tree
    make_skill(tmp_path, "parser")
    skill = tmp_path / "parser"
    (skill / "notes.txt").write_text("junk", encoding="utf-8")
    (skill / "docs").mkdir()
    (skill / "docs" / "x.md").write_text("doc", encoding="utf-8")
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "install": {"type": "local", "path": "parser"}}])
    register(config, "acme", str(feed))
    code, _, err = _run(cli, capsys, "install", "acme.parser", "-f")
    assert code == 0, err
    root = config / "home" / ".vibe" / "skills" / "parser"
    assert (root / "SKILL.md").is_file()
    assert (root / "docs" / "x.md").is_file()
    assert not (root / "notes.txt").exists()


def test_feed_whitelist_excluding_skill_md_is_refused(config, tmp_path,
                                                      capsys):
    # SPEC item 14.2.1: patterns that exclude SKILL.md refuse the fetch
    make_skill(tmp_path, "parser")
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "files": ["notes.txt"],
         "install": {"type": "local", "path": "parser"}}])
    register(config, "acme", str(feed))
    code, _, err = _run(cli, capsys, "install", "acme.parser", "-f")
    assert code == 2
    assert "exclude SKILL.md" in err
    assert not (config / "home" / ".vibe" / "skills" / "parser").exists()


def test_fetched_symlinks_never_reach_the_harness(config, tmp_path, capsys):
    # SPEC item 14.2.1: symlinked files are skipped with a warning
    make_skill(tmp_path, "parser")
    secret = tmp_path / "secret.md"
    secret.write_text("private", encoding="utf-8")
    (tmp_path / "parser" / "linked.md").symlink_to(secret)
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "install": {"type": "local", "path": "parser"}}])
    register(config, "acme", str(feed))
    code, _, err = _run(cli, capsys, "install", "acme.parser", "-f")
    assert code == 0, err
    root = config / "home" / ".vibe" / "skills" / "parser"
    assert (root / "SKILL.md").is_file()
    assert not (root / "linked.md").exists()


# --- the protected tag (SPEC items 14.2.1, 6.8, 6.18, 6.9)


def _bump_skill(tmp_path, name="parser", version="2.0.0"):
    """Rewrite a fixture skill's SKILL.md at a new version."""
    (tmp_path / name / "SKILL.md").write_text(
        SKILL_MD.format(name=name, version=version,
                        description=f"The {name} skill", category="testing"),
        encoding="utf-8")


def _custom_convention_feed(tmp_path, name="parser"):
    """A feed whose skill protects CONVENTION.md, not MEMORIES.md."""
    make_skill(tmp_path, "parser")
    (tmp_path / "parser" / "CONVENTION.md").write_text(
        "template v1\n", encoding="utf-8")
    feed = tmp_path / "acme.json"
    write_feed(feed, "acme", [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "files": ["SKILL.md", {"pattern": "CONVENTION.md",
                                "protected": True}],
         "install": {"type": "local", "path": "parser"}}])
    return feed


def test_protected_pattern_is_also_a_whitelist_pattern(config, tmp_path,
                                                       capsys):
    # the tagged object is an element of files: it whitelists too
    feed = _custom_convention_feed(tmp_path)
    register(config, "acme", str(feed))
    code, _, err = _run(cli, capsys, "install", "acme.parser", "-f")
    assert code == 0, err
    convention = (config / "home" / ".vibe" / "skills" / "parser"
                  / "CONVENTION.md")
    assert convention.read_text(encoding="utf-8") == "template v1\n"
    entry = next(e for e in sources.catalog(sources.load_feeds())
                 if e.id == "acme.parser")
    assert entry.protected == ("CONVENTION.md",)
    row = next(e for e in state.load(state.state_path())
               if e["name"] == "parser")
    assert row["protected"] == ["CONVENTION.md"]  # SPEC item 8.2


def test_protected_pattern_matching_skill_md_is_refused(config, tmp_path,
                                                        capsys):
    # a protected SKILL.md would freeze the skill body: invalid entry
    make_skill(tmp_path, "parser")
    feed = tmp_path / "acme.json"
    entries = [{"id": "acme.parser", "name": "parser",
                "description": "The parser skill", "category": "testing",
                "files": ["*.md", {"pattern": "SKILL.md",
                                   "protected": True}],
                "install": {"type": "local", "path": "parser"}}]
    feed.write_text(json.dumps({"source": "acme", "skills": entries},
                               indent=2), encoding="utf-8")
    register(config, "acme", str(feed))
    code, _, err = _run(cli, capsys, "install", "acme.parser", "-f")
    assert code == 2
    assert "protected pattern matching SKILL.md" in err


def test_differing_protected_file_prompts_overwrite(config, tmp_path,
                                                    capsys, monkeypatch):
    # a differing incoming protected file goes through the 6.18 prompt
    feed = _custom_convention_feed(tmp_path)
    register(config, "acme", str(feed))
    convention = (config / "home" / ".vibe" / "skills" / "parser"
                  / "CONVENTION.md")
    code, _, err = _run(cli, capsys, "install", "acme.parser", "-f")
    assert code == 0, err
    convention.write_text("precious local memory\n", encoding="utf-8")
    _bump_skill(tmp_path)  # a new incoming SKILL.md
    answers = iter(["y", "o"])  # confirm, then overwrite
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    code, _out, err = _run(cli, capsys, "install", "acme.parser")
    assert code == 0, err
    assert "the incoming CONVENTION.md differs" in err  # SPEC item 6.18.2
    assert convention.read_text(encoding="utf-8") == "template v1\n"


def test_differing_protected_file_prompt_skip_keeps_the_local_copy(
        config, tmp_path, capsys, monkeypatch):
    feed = _custom_convention_feed(tmp_path)
    register(config, "acme", str(feed))
    convention = (config / "home" / ".vibe" / "skills" / "parser"
                  / "CONVENTION.md")
    _run(cli, capsys, "install", "acme.parser", "-f")
    convention.write_text("precious local memory\n", encoding="utf-8")
    _bump_skill(tmp_path)
    answers = iter(["y", "skip"])  # confirm, then keep the local file
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    code, _, err = _run(cli, capsys, "install", "acme.parser")
    assert code == 0, err
    assert (convention.read_text(encoding="utf-8")
            == "precious local memory\n")  # 6.18.1: only o wipes


def test_force_skips_the_prompt_and_keeps_protected_files(config, tmp_path,
                                                          capsys, monkeypatch):
    def fail(prompt):
        raise AssertionError("force must not prompt")

    feed = _custom_convention_feed(tmp_path)
    register(config, "acme", str(feed))
    convention = (config / "home" / ".vibe" / "skills" / "parser"
                  / "CONVENTION.md")
    _run(cli, capsys, "install", "acme.parser", "-f")
    convention.write_text("precious local memory\n", encoding="utf-8")
    _bump_skill(tmp_path)
    monkeypatch.setattr("builtins.input", fail)
    code, _, err = _run(cli, capsys, "install", "acme.parser", "-f")
    assert code == 0, err
    assert (convention.read_text(encoding="utf-8")
            == "precious local memory\n")  # 6.18.1: force keeps


def test_uninstall_prompts_over_protected_files(config, tmp_path, capsys,
                                                monkeypatch):
    # a protected file of another convention survives uninstall
    feed = _custom_convention_feed(tmp_path)
    register(config, "acme", str(feed))
    root = config / "home" / ".vibe" / "skills" / "parser"
    _run(cli, capsys, "install", "acme.parser", "-f")
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    code, out, _err = _run(cli, capsys, "uninstall", "parser")
    assert code == 0
    assert "kept CONVENTION.md -> " in out  # SPEC item 6.9
    assert (root / "CONVENTION.md").is_file()
    assert not (root / "SKILL.md").exists()
    assert state.load(state.state_path()) == []


# --- git subdir: one repository, one skill per folder (SPEC item 14.2.2.3.1)


def make_multi_skill_repo(path: pathlib.Path) -> pathlib.Path:
    """A repository holding two skill folders and a README at its root."""
    path.mkdir(parents=True)
    make_skill(path, "alpha", version="1.0.0")
    make_skill(path, "beta", version="2.0.0")
    (path / "README.md").write_text("# the repository\n", encoding="utf-8")
    identity = ["-c", "user.name=test", "-c", "user.email=t@example.org"]
    for command in (["git", "init", "-q", str(path)],
                    ["git", "-C", str(path), "add", "."],
                    ["git", "-C", str(path), *identity, "commit", "-q",
                     "-m", "one"],
                    ["git", "-C", str(path), "tag", "alpha/v1.0.0"]):
        subprocess.run(command, check=True)
    return path


def write_subdir_feed(config, repo: pathlib.Path, *, subdir: str,
                      name: str, ref: str | None = None) -> None:
    install = {"type": "git", "url": repo.as_uri(), "subdir": subdir}
    if ref is not None:
        install["ref"] = ref
    feed = config / "multi.json"
    write_feed(feed, "acme", [
        {"id": f"acme.{name}", "name": name,
         "description": f"The {name} skill", "category": "testing",
         "install": install}])
    register(config, "acme", str(feed))


def test_git_subdir_installs_only_that_skill(config, tmp_path, capsys):
    # SPEC item 14.2.2.3.1: the README and the other skill stay behind
    repo = make_multi_skill_repo(tmp_path / "many.git")
    write_subdir_feed(config, repo, subdir="beta", name="beta")

    code, _out, err = _run(cli, capsys, "install", "acme.beta", "-f")
    assert code == 0, err
    skill_dir = config / "home" / ".vibe" / "skills" / "beta"
    assert sorted(p.name for p in skill_dir.iterdir()) == ["SKILL.md"]
    assert not (config / "home" / ".vibe" / "skills" / "alpha").exists()


def test_git_subdir_with_a_pinned_tag_records_the_tag_commit(config, tmp_path,
                                                             capsys):
    # SPEC item 14.2.2.3.1.4: the tag's tree, and resolved_commit is its commit
    repo = make_multi_skill_repo(tmp_path / "many.git")
    tag_commit = subprocess.run(["git", "-C", str(repo), "rev-parse",
                                 "alpha/v1.0.0^{commit}"], check=True,
                                capture_output=True, text=True).stdout.strip()
    write_subdir_feed(config, repo, subdir="alpha", name="alpha",
                      ref="alpha/v1.0.0")

    code, _out, err = _run(cli, capsys, "install", "acme.alpha", "-f")
    assert code == 0, err
    rows = state.load(state.state_path())
    assert rows[0]["resolved_commit"] == tag_commit


def test_git_subdir_missing_refuses_and_installs_nothing(config, tmp_path,
                                                         capsys):
    repo = make_multi_skill_repo(tmp_path / "many.git")
    write_subdir_feed(config, repo, subdir="gamma", name="gamma")

    code, _out, err = _run(cli, capsys, "install", "acme.gamma", "-f")
    assert code != 0
    assert "repository holds no 'gamma' directory (SPEC item 14.2.2.3.1)" in err
    assert not (config / "home" / ".vibe" / "skills" / "gamma").exists()


def test_git_subdir_symlink_outside_the_checkout_is_refused(config, tmp_path,
                                                            capsys):
    repo = make_multi_skill_repo(tmp_path / "many.git")
    outside = tmp_path / "outside"
    make_skill(tmp_path, "outside", version="3.0.0")  # a real skill elsewhere
    (repo / "linked").symlink_to(outside)
    identity = ["-c", "user.name=test", "-c", "user.email=t@example.org"]
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), *identity, "commit", "-q",
                    "-m", "link"], check=True)
    write_subdir_feed(config, repo, subdir="linked", name="linked")

    code, _out, err = _run(cli, capsys, "install", "acme.linked", "-f")
    assert code != 0
    assert "repository holds no 'linked' directory" in err


@pytest.mark.parametrize("subdir", ["../x", "/abs", "a\\b", "-x", "", "a/../b",
                                    "c:/d", 7])
def test_invalid_subdir_makes_the_git_entry_invalid(config, subdir, capsys):
    # SPEC item 14.2.2.3.1.1: the entry is skipped with a warning
    text = json.dumps({"source": "acme", "skills": [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "files": ["*.md"],
         "install": {"type": "git", "url": "https://example.org/p.git",
                     "subdir": subdir}}]})
    _name, entries = sources.parse_feed(text)
    assert entries == []
    assert "invalid subdir" in capsys.readouterr().err


def test_archive_subdir_with_dot_dot_is_now_invalid(capsys):
    # SPEC item 14.2.2.2: an archive subdir follows the same rule
    text = json.dumps({"source": "acme", "skills": [
        {"id": "acme.parser", "name": "parser",
         "description": "The parser skill", "category": "testing",
         "files": ["*.md"],
         "install": {"type": "archive", "url": "https://example.org/p.zip",
                     "sha256": "0" * 64, "subdir": "../x"}}]})
    _name, entries = sources.parse_feed(text)
    assert entries == []
    assert "invalid subdir" in capsys.readouterr().err


def test_valid_subdir_values_are_accepted():
    for value in ("parser", "skills/parser", "a.b/c", "."):
        assert sources._valid_subdir(value), value

def test_code_skills_moved_to_the_phronesis_source():
    # 0.28.0: code-architect and code-developer left the wheel
    assert sources.MOVED_IDS["builtin.code-architect"] == "phronesis.code-architect"
    assert sources.MOVED_IDS["builtin.code-developer"] == "phronesis.code-developer"
