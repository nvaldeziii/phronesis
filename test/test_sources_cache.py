"""Feed cache, offline reads, git checkouts, archives, and source errors
(SPEC section 14, audit items 2.1, 2.3.3, 2.6, 3.2, 4.4)."""
import hashlib
import json
import os
import pathlib
import subprocess
import tarfile
import urllib.error
import zipfile

import pytest

from phronesis import harnesses, sources

SKILL_MD = ("---\nname: {name}\nversion: {version}\n"
            "description: {description}\ncategory: {category}\n---\n"
            "# {name}\nUse it wisely.\n")
IDENTITY = ["-c", "user.name=test", "-c", "user.email=t@example.org"]


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setenv("PHRONESIS_CONFIG", str(tmp_path / "cfg"))
    monkeypatch.setenv("PHRONESIS_ALLOW_LOCAL_GIT", "1")
    harnesses.HARNESS_REGISTRY["vibe"].home = tmp_path / "home"
    harnesses.HARNESS_REGISTRY["claude-code"].home = tmp_path / "claude-home"
    yield tmp_path
    harnesses.HARNESS_REGISTRY["vibe"].home = None
    harnesses.HARNESS_REGISTRY["claude-code"].home = None


def feed_document(source: str, name: str = "tool", version: str = "1.0.0") -> str:
    return json.dumps({"source": source, "skills": [
        {"id": f"{source}.{name}", "name": name, "description": "d",
         "category": "testing", "files": ["*.md"],
         "install": {"type": "local", "path": name}}]})


def register(name: str, ref: str) -> None:
    path = sources.sources_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = sources.registered()
    rows.append({"name": name, "ref": ref})
    path.write_text(json.dumps({"sources": rows}), encoding="utf-8")


def make_skill_dir(root: pathlib.Path, name: str, version: str) -> pathlib.Path:
    skill = root / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        SKILL_MD.format(name=name, version=version, description="d",
                        category="testing"), encoding="utf-8")
    (skill / "notes.md").write_text("notes\n", encoding="utf-8")
    return skill


def git(*args: str, cwd: pathlib.Path | None = None) -> str:
    command = ["git", *IDENTITY, *args]
    run = subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=True)
    return run.stdout


# --- https feeds: the TTL cache, refresh, and offline (audit 2.1)


def test_https_feed_is_downloaded_once_then_served_from_cache(config, monkeypatch):
    calls = []

    def fake_download(url, target):
        calls.append(url)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(feed_document("remote"), encoding="utf-8")

    monkeypatch.setattr(sources, "_download", fake_download)
    url = "https://example.org/feed.json"
    sources.feed_text(url)
    sources.feed_text(url)
    assert len(calls) == 1  # the second read is fresh, no network
    sources.feed_text(url, refresh=True)
    assert len(calls) == 2  # refresh forces the origin


def test_a_stale_cache_is_read_again(config, monkeypatch):
    calls = []

    def fake_download(url, target):
        calls.append(url)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(feed_document("remote"), encoding="utf-8")

    monkeypatch.setattr(sources, "_download", fake_download)
    url = "https://example.org/feed.json"
    sources.feed_text(url)
    cached = sources.cache_dir() / "feeds" / f"{sources._digest(url)}.json"
    old = cached.stat().st_mtime - sources.FEED_TTL_SECONDS - 60
    os.utime(cached, (old, old))
    sources.feed_text(url)
    assert len(calls) == 2


def test_failed_refresh_falls_back_to_the_cache_with_a_warning(config, monkeypatch, capsys):
    url = "https://example.org/feed.json"
    cached = sources.cache_dir() / "feeds" / f"{sources._digest(url)}.json"
    cached.parent.mkdir(parents=True)
    cached.write_text(feed_document("remote"), encoding="utf-8")

    def broken(url, target):
        raise urllib.error.URLError("no route")

    monkeypatch.setattr(sources, "_download", broken)
    text, _base = sources.feed_text(url, refresh=True)
    assert "remote" in text
    assert "using the cached feed" in capsys.readouterr().err


def test_failed_first_download_is_an_error(config, monkeypatch):
    def broken(url, target):
        raise urllib.error.URLError("no route")

    monkeypatch.setattr(sources, "_download", broken)
    with pytest.raises(sources.SourcesError, match="download failed"):
        sources.feed_text("https://example.org/feed.json")


def test_offline_uncached_https_feed_is_refused(config):
    with pytest.raises(sources.SourcesError, match="--offline"):
        sources.feed_text("https://example.org/feed.json", offline=True)


def test_offline_reads_the_cached_https_feed_even_when_old(config, monkeypatch):
    url = "https://example.org/feed.json"
    cached = sources.cache_dir() / "feeds" / f"{sources._digest(url)}.json"
    cached.parent.mkdir(parents=True)
    cached.write_text(feed_document("remote"), encoding="utf-8")
    old = cached.stat().st_mtime - sources.FEED_TTL_SECONDS * 10
    os.utime(cached, (old, old))

    def never(url, target):
        raise AssertionError("offline must not touch the network")

    monkeypatch.setattr(sources, "_download", never)
    text, _base = sources.feed_text(url, offline=True)
    assert "remote" in text


def test_cache_age_reports_remote_feeds_only(config, monkeypatch):
    assert sources.cache_age(sources.BUILTIN_REF) is None
    assert sources.cache_age("/some/local/feed.json") is None
    assert sources.cache_age("https://example.org/feed.json") is None  # not cached yet
    url = "https://example.org/feed.json"
    cached = sources.cache_dir() / "feeds" / f"{sources._digest(url)}.json"
    cached.parent.mkdir(parents=True)
    cached.write_text("{}", encoding="utf-8")
    assert sources.cache_age(url) is not None


def test_download_writes_through_a_temp_file_and_renames(config, tmp_path):
    source = tmp_path / "payload.txt"
    source.write_text("hello", encoding="utf-8")
    target = tmp_path / "out" / "payload.txt"
    sources._download(source.as_uri(), target)
    assert target.read_text(encoding="utf-8") == "hello"
    assert not list(target.parent.glob(".download-*"))


# --- git feeds and repo refs (audit 2.1.4, 3.2)


def test_repo_ref_feed_is_cached_and_read_offline(config, capsys):
    repo = config / "shop.git"
    repo.mkdir()
    (repo / "phronesis_feed.json").write_text(feed_document("shop"), encoding="utf-8")
    git("init", "-q", str(repo))
    git("-C", str(repo), "add", ".")
    git("-C", str(repo), "commit", "-q", "-m", "one")
    register("shop", str(repo))
    assert [f.name for f in sources.load_feeds()] == ["builtin", "shop"]
    offline = sources.load_feeds(offline=True)
    assert [f.name for f in offline] == ["builtin", "shop"]  # from the clone cache


def test_repo_ref_not_cached_is_skipped_offline(config, capsys, tmp_path):
    register("ghost", str(tmp_path / "never.git"))
    feeds = sources.load_feeds(offline=True)
    assert [f.name for f in feeds] == ["builtin"]
    assert "--offline" in capsys.readouterr().err


def test_git_ref_starting_with_a_dash_is_refused(config):
    with pytest.raises(sources.SourcesError, match="starts with '-'"):
        sources._git_clone_cached("https://example.org/r.git", "-bad", False,
                                  None, False, False, what="x")


def test_git_url_that_is_empty_is_refused(config):
    assert sources.check_git_url("") == "the git url is empty"
    assert "starts with '-'" in sources.check_git_url("--upload-pack=x")


def test_git_entry_with_a_bad_ref_is_skipped(config, tmp_path, capsys):
    feed = tmp_path / "bad.json"
    feed.write_text(json.dumps({"source": "bad", "skills": [
        {"id": "bad.tool", "name": "tool", "description": "d", "category": "testing",
         "files": ["*.md"],
         "install": {"type": "git", "url": "https://example.org/t.git",
                     "ref": "-evil"}}]}), encoding="utf-8")
    register("bad", str(feed))
    feeds = sources.load_feeds()
    assert [e.id for f in feeds if f.name == "bad" for e in f.entries] == []
    assert "invalid ref" in capsys.readouterr().err


def test_roller_ref_picks_latest_over_stable(config, tmp_path):
    repo = tmp_path / "roll"
    make_skill_dir(repo, "roll-skill", "1.0.0")
    git("init", "-q", str(repo))
    git("-C", str(repo), "add", ".")
    git("-C", str(repo), "commit", "-q", "-m", "one")
    git("-C", str(repo), "tag", "stable")
    (repo / "roll-skill" / "SKILL.md").write_text(
        SKILL_MD.format(name="roll-skill", version="2.0.0", description="d",
                        category="testing"), encoding="utf-8")
    git("-C", str(repo), "commit", "-q", "-am", "two")
    git("-C", str(repo), "tag", "latest")
    clone, commit = sources._git_clone_cached(
        repo.as_uri(), None, True, None, False, False, what="roll")
    assert commit == git("rev-parse", "HEAD", cwd=repo).strip()
    assert "version: 2.0.0" in (clone / "roll-skill" / "SKILL.md").read_text(encoding="utf-8")


def test_a_fresh_git_checkout_is_reused_without_cloning(config, monkeypatch):
    calls = []
    real = sources._git

    def counting(arguments, what, cwd=None, url=None):
        if arguments and arguments[0] == "clone":
            calls.append(arguments)
        return real(arguments, what, cwd=cwd, url=url)

    monkeypatch.setattr(sources, "_git", counting)
    repo = config / "again"
    make_skill_dir(repo, "again", "1.0.0")
    git("init", "-q", str(repo))
    git("-C", str(repo), "add", ".")
    git("-C", str(repo), "commit", "-q", "-m", "one")
    url = repo.as_uri()
    sources._git_clone_cached(url, None, False, None, False, False, what="again")
    sources._git_clone_cached(url, None, False, None, False, False, what="again")
    assert len(calls) == 1  # the second read reuses the fresh checkout
    sources.RUN_CHECKOUTS.clear()  # a new run: the run cache holds no checkout
    sources._git_clone_cached(url, None, False, None, True, False, what="again")
    assert len(calls) == 2  # refresh clones again


def _counting_clones(monkeypatch):
    calls = []
    real = sources._git

    def counting(arguments, what, cwd=None, url=None):
        if arguments and arguments[0] == "clone":
            calls.append(arguments)
        return real(arguments, what, cwd=cwd, url=url)

    monkeypatch.setattr(sources, "_git", counting)
    return calls


def _two_ref_repo(config):
    repo = config / "twice"
    make_skill_dir(repo, "twice", "1.0.0")
    git("init", "-q", str(repo))
    git("-C", str(repo), "add", ".")
    git("-C", str(repo), "commit", "-q", "-m", "one")
    git("-C", str(repo), "tag", "v1")
    git("-C", str(repo), "tag", "v2")
    return repo.as_uri()


def test_refreshing_the_same_url_and_ref_twice_runs_git_clone_once(
        config, monkeypatch):
    calls = _counting_clones(monkeypatch)
    url = _two_ref_repo(config)
    first = sources._git_clone_cached(url, "v1", True, None, True, False, what="a")
    second = sources._git_clone_cached(url, "v1", True, None, True, False, what="b")
    assert len(calls) == 1  # SPEC item 15.16
    assert first == second


def test_two_refs_of_the_same_url_still_clone_twice(config, monkeypatch):
    calls = _counting_clones(monkeypatch)
    url = _two_ref_repo(config)
    sources._git_clone_cached(url, "v1", True, None, True, False, what="a")
    sources._git_clone_cached(url, "v2", True, None, True, False, what="b")
    assert len(calls) == 2


def test_offline_git_without_a_checkout_is_refused(config, tmp_path):
    with pytest.raises(sources.SourcesError, match="--offline"):
        sources._git_clone_cached((tmp_path / "nope").as_uri(), None, False,
                                  None, False, True, what="nope")


def test_a_failed_clone_leaves_no_partial_cache(config, tmp_path):
    with pytest.raises(sources.SourcesError, match="git clone"):
        sources._git_clone_cached((tmp_path / "missing").as_uri(), None, False,
                                  None, False, False, what="missing")
    assert not any((sources.cache_dir() / "git").glob("*/fetched"))


# --- archives: cached by sha256, zip and tar (audit 2.3.3, 2.6)


def write_zip(path: pathlib.Path, skill: pathlib.Path) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        for item in skill.rglob("*"):
            if item.is_file():
                zf.write(item, arcname=f"pack/{item.relative_to(skill.parent).as_posix()}")


def archive_feed(tmp: pathlib.Path, archive: pathlib.Path, digest: str,
                 subdir: str | None = "pack/tool", name: str = "tool") -> pathlib.Path:
    install = {"type": "archive", "url": archive.as_uri(), "sha256": digest}
    if subdir is not None:
        install["subdir"] = subdir
    feed = tmp / "arc.json"
    feed.write_text(json.dumps({"source": "arc", "skills": [
        {"id": f"arc.{name}", "name": name, "description": "d", "category": "testing",
         "files": ["*.md"], "install": install}]}), encoding="utf-8")
    return feed


def test_archive_is_cached_by_hash_and_reused_offline(config, tmp_path, capsys):
    skill = make_skill_dir(tmp_path / "src", "tool", "1.0.0")
    archive = tmp_path / "tool.zip"
    write_zip(archive, skill)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    register("arc", str(archive_feed(tmp_path, archive, digest)))
    feeds = sources.load_feeds()
    entry = sources.resolve(feeds, "arc.tool")
    skill_obj, temp = sources.fetch(entry, feeds)
    temp.cleanup()
    assert (sources.cache_dir() / "archives" / f"{digest}.archive").is_file()
    feeds = sources.load_feeds(offline=True)
    entry = sources.resolve(feeds, "arc.tool")
    skill_obj, temp = sources.fetch(entry, feeds, offline=True)
    assert skill_obj.version == "1.0.0"
    temp.cleanup()


def test_archive_not_cached_is_refused_offline(config, tmp_path):
    skill = make_skill_dir(tmp_path / "src", "tool", "1.0.0")
    archive = tmp_path / "tool.zip"
    write_zip(archive, skill)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    register("arc", str(archive_feed(tmp_path, archive, digest)))
    feeds = sources.load_feeds(offline=True)
    assert [f.name for f in feeds] == ["builtin", "arc"]  # the feed is local; the archive is not cached
    entry = sources.Entry(name="tool", id="arc.tool", description="d",
                          category="testing", source="arc", version="-",
                          install={"type": "archive", "url": archive.as_uri(),
                                   "sha256": digest},
                          files=("*.md",), protected=(), local_dir=None)
    with pytest.raises(sources.SourcesError, match="--offline"):
        sources.fetch(entry, [], offline=True)


def test_archive_without_the_subdir_is_refused(config, tmp_path):
    skill = make_skill_dir(tmp_path / "src", "tool", "1.0.0")
    archive = tmp_path / "tool.zip"
    write_zip(archive, skill)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    entry = sources.Entry(name="tool", id="arc.tool", description="d",
                          category="testing", source="arc", version="-",
                          install={"type": "archive", "url": archive.as_uri(),
                                   "sha256": digest, "subdir": "nope"},
                          files=("*.md",), protected=(), local_dir=None)
    with pytest.raises(sources.SourcesError, match="holds no 'nope'"):
        sources.fetch(entry, [])


def test_tar_gz_archive_installs(config, tmp_path):
    skill = make_skill_dir(tmp_path / "src", "tool", "1.0.0")
    archive = tmp_path / "tool.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(skill, arcname="pack/tool")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    entry = sources.Entry(name="tool", id="arc.tool", description="d",
                          category="testing", source="arc", version="-",
                          install={"type": "archive", "url": archive.as_uri(),
                                   "sha256": digest, "subdir": "pack/tool"},
                          files=("*.md",), protected=(), local_dir=None)
    skill_obj, temp = sources.fetch(entry, [])
    assert skill_obj.version == "1.0.0"
    temp.cleanup()


def test_an_unknown_archive_type_is_refused(config, tmp_path):
    payload = tmp_path / "thing.rar"
    payload.write_bytes(b"not an archive")
    digest = hashlib.sha256(payload.read_bytes()).hexdigest()
    entry = sources.Entry(name="tool", id="arc.tool", description="d",
                          category="testing", source="arc", version="-",
                          install={"type": "archive", "url": payload.as_uri(),
                                   "sha256": digest},
                          files=("*.md",), protected=(), local_dir=None)
    with pytest.raises(sources.SourcesError, match="not a .zip or .tar"):
        sources.fetch(entry, [])


def test_symlink_member_in_a_zip_is_refused(config, tmp_path):
    archive = tmp_path / "links.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        info = zipfile.ZipInfo("pack/link.md")
        info.external_attr = (0o120777) << 16
        zf.writestr(info, "target")
    with pytest.raises(sources.SourcesError, match="is a symlink"):
        sources._extract_zip_safe(archive, tmp_path / "root")


# --- local entries, parse, and registration errors (SPEC 14.2, 14.8)


def test_a_local_entry_whose_directory_vanished_fails_on_fetch(config, tmp_path):
    feed = tmp_path / "loc" / "feed.json"
    make_skill_dir(tmp_path / "loc", "tool", "1.0.0")
    feed.write_text(json.dumps({"source": "loc", "skills": [
        {"id": "loc.tool", "name": "tool", "description": "d", "category": "testing",
         "files": ["*.md"], "install": {"type": "local", "path": "tool"}}]}),
        encoding="utf-8")
    register("loc", str(feed))
    feeds = sources.load_feeds()
    entry = sources.resolve(feeds, "loc.tool")
    (tmp_path / "loc" / "tool" / "SKILL.md").unlink()
    with pytest.raises(sources.SourcesError, match="local skill directory missing"):
        sources.fetch(entry, feeds)


def test_a_local_skill_with_a_mismatched_name_has_no_live_version(config, tmp_path, capsys):
    base = tmp_path / "mm"
    make_skill_dir(base, "other", "3.0.0")
    feed = base / "feed.json"
    feed.write_text(json.dumps({"source": "mm", "skills": [
        {"id": "mm.tool", "name": "tool", "description": "d", "category": "testing",
         "files": ["*.md"], "install": {"type": "local", "path": "other"}}]}),
        encoding="utf-8")
    register("mm", str(feed))
    feeds = sources.load_feeds()
    entry = sources.resolve(feeds, "mm.tool")
    assert entry.version == "-"
    assert "does not match the feed entry" in capsys.readouterr().err


def test_parse_feed_skips_duplicate_ids_and_names(config, capsys):
    text = json.dumps({"source": "dup", "skills": [
        {"id": "dup.a", "name": "a", "description": "d", "category": "testing",
         "files": ["*.md"], "install": {"type": "local", "path": "a"}},
        {"id": "dup.a", "name": "a", "description": "d", "category": "testing",
         "files": ["*.md"], "install": {"type": "local", "path": "a"}},
        {"id": "other.a", "name": "a", "description": "d", "category": "testing",
         "files": ["*.md"], "install": {"type": "local", "path": "a"}},
    ]})
    name, valid = sources.parse_feed(text)
    assert name == "dup" and [row["id"] for row in valid] == ["dup.a"]
    err = capsys.readouterr().err
    assert "duplicate id" in err  # the second dup.a
    # the third entry names another group: refused (SPEC item 14.2.1),
    # so a duplicate name can no longer reach the name check on its own
    assert "must use the source name as its group" in err


def test_parse_feed_refuses_an_id_from_another_group(config, capsys):
    text = json.dumps({"source": "acme", "skills": [
        {"id": "mozilla.firefox", "name": "firefox", "description": "d",
         "category": "testing", "files": ["*.md"],
         "install": {"type": "local", "path": "firefox"}},
        {"id": "acme.tool", "name": "tool", "description": "d",
         "category": "testing", "files": ["*.md"],
         "install": {"type": "local", "path": "tool"}},
    ]})
    name, valid = sources.parse_feed(text)
    assert name == "acme" and [row["id"] for row in valid] == ["acme.tool"]
    err = capsys.readouterr().err
    assert ("id 'mozilla.firefox' must use the source name as its group: "
            "<acme>.'firefox'") in err


def test_feed_document_that_is_not_json_raises(config):
    with pytest.raises(sources.SourcesError, match="invalid JSON"):
        sources.parse_feed("{not json")


def test_feed_document_without_a_source_name_raises(config):
    with pytest.raises(sources.SourcesError, match="declares its own name"):
        sources.parse_feed(json.dumps({"skills": []}))


def test_registered_rows_need_a_name_and_ref(config):
    path = sources.sources_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"sources": [{"name": "x"}]}), encoding="utf-8")
    with pytest.raises(sources.SourcesError, match="needs a 'name' and a 'ref'"):
        sources.registered()


def test_registered_rejects_a_sources_file_that_is_not_a_list(config):
    path = sources.sources_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"sources": "nope"}), encoding="utf-8")
    with pytest.raises(sources.SourcesError, match="'sources' list"):
        sources.registered()


def test_add_source_refuses_an_unreadable_feed(config):
    with pytest.raises(sources.SourcesError, match="cannot read the feed"):
        sources.add_source(str(config / "absent.json"))


def test_add_source_refuses_a_duplicate_name(config, tmp_path):
    feed = tmp_path / "dup.json"
    feed.write_text(feed_document("dup"), encoding="utf-8")
    sources.add_source(str(feed))
    with pytest.raises(sources.SourcesError, match="already registered"):
        sources.add_source(str(feed))


def test_feed_ref_that_does_not_exist_is_refused(config):
    with pytest.raises(sources.SourcesError, match="does not exist"):
        sources.feed_text(str(config / "nothing.json"))


def test_a_directory_ref_without_a_feed_is_refused(config, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(sources.SourcesError, match="holds no"):
        sources.feed_text(str(empty))


def test_remove_source_with_no_sources_file_uses_the_default(config):
    with pytest.raises(sources.SourcesError, match="no registered source"):
        sources.remove_source("nonesuch")


def test_tar_extraction_refuses_too_many_members(config, tmp_path, monkeypatch):
    archive = tmp_path / "many.tar"
    with tarfile.open(archive, "w") as tar:
        for index in range(3):
            payload = tmp_path / f"f{index}.md"
            payload.write_text("x", encoding="utf-8")
            tar.add(payload, arcname=f"f{index}.md")
    monkeypatch.setattr(sources, "MAX_ARCHIVE_MEMBERS", 2)
    with pytest.raises(sources.SourcesError, match="members exceed"):
        sources._extract_tar_safe(archive, tmp_path / "root")


def test_resolve_by_id_with_an_unknown_source_returns_none(config):
    assert sources.resolve([], "x.y", source="nowhere") is None


def test_ambiguous_id_is_refused(config, tmp_path):
    def feed(name, source):
        entry = sources.Entry(name="t", id="same.t", description="d",
                              category="testing", source=source, version="1",
                              install={"type": "local", "path": "t"},
                              files=("*.md",), protected=(), local_dir=None)
        return sources.Feed(name=source, ref="x", base_dir=None, entries=[entry])

    with pytest.raises(sources.AmbiguousError, match="same.t"):
        sources.resolve([feed("a", "a"), feed("b", "b")], "same.t")
