---
name: phronesis-skills-plan
version: 0.1.0
description: Plan for the phronesis-skills repository and shipping it as a default source of phronesis.
title: phronesis plan, phronesis-skills default source
---

# phronesis plan: phronesis-skills default source

How phronesis ships the owner's skills repository,
[phronesis-skills](https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills),
as a default source next to `builtin`. The first skill moved there is
`linux-server-hardening`, which now lives in its own repository,
[linux-server-hardening](https://gitea.nolivaldeziii.com/nvaldez/linux-server-hardening).
That repository is deleted once the release is out. This is the same
change daedalus made for daedalus-scripts (daedalus commit `94e78a7`,
daedalus SPEC item 13.3.2.1).

Written 2026-11-29 against phronesis 0.19.0 (`7314da9`) and
linux-server-hardening `c2f9db3` (tag `v1.2.0`). Cite an item as
`skills plan item N.M`. Nothing here is behavior yet: each phase
changes [SPEC](./SPEC.md) first, then code and tests (SPEC preamble).

<!-- toc-start: headings 2..6 -->

- [1. Goal and outcome](#1-goal-and-outcome)
- [2. Where things stand today](#2-where-things-stand-today)
- [3. Decisions](#3-decisions)
- [4. Phase 1: build the phronesis-skills repository](#4-phase-1-build-the-phronesis-skills-repository)
- [5. Phase 2: git installs gain subdir](#5-phase-2-git-installs-gain-subdir)
- [6. Phase 3: phronesis-skills is a default source](#6-phase-3-phronesis-skills-is-a-default-source)
- [7. Phase 4: move existing registrations off the old repository](#7-phase-4-move-existing-registrations-off-the-old-repository)
- [8. Phase 5: documentation](#8-phase-5-documentation)
- [9. Phase 6: release 0.20.0](#9-phase-6-release-0200)
- [10. Phase 7: retire the linux-server-hardening repository](#10-phase-7-retire-the-linux-server-hardening-repository)
- [11. Risks](#11-risks)
- [12. Verification checklist](#12-verification-checklist)

<!-- toc-end -->

## 1. Goal and outcome

- **1.1** After this plan, a new phronesis config home starts with two
  sources:
  - **1.1.1** `builtin` (`builtin://`): the skills bundled in the wheel,
    unchanged.
  - **1.1.2** `nolivaldez`
    (`https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git`):
    the owner's skills repository.
- **1.2** `phronesis catalog` and `phronesis search hardening` list
  `nolivaldez.linux-server-hardening` with no `source add` step.
  `phronesis install nolivaldez.linux-server-hardening` (or the bare
  name `linux-server-hardening`) shows the draft and installs after
  confirmation.
- **1.3** The default source adds no code and installs nothing by itself.
  Only `install` plus a confirmed draft writes a skill, the same rule as
  daedalus SPEC item 13.3.2.1.
- **1.4** Machines that already registered the old
  `linux-server-hardening.git` URL keep working after that repository is
  deleted (skills plan section 7). Their installed copies keep
  updating, with no reinstall.
- **1.5** New skills added to phronesis-skills later need no phronesis
  release: a folder plus a feed row in phronesis-skills is enough.

## 2. Where things stand today

- **2.1** The default sources are hardcoded in
  `src/phronesis/sources.py:39`:
  `DEFAULT_SOURCES = [{"name": "builtin", "ref": BUILTIN_REF}]`.
  `registered()` (`sources.py:87`) returns that list when
  `sources.json` is missing, or when it holds an empty `sources` list
  (SPEC item 14.1).
- **2.2** Other readers of `DEFAULT_SOURCES`:
  - **2.2.1** `cli.py:993` `edit_source_file()` materializes the default
    into a new `sources.json` and prints
    `bootstrapped <path> with the default builtin source;`
    (SPEC item 14.8).
  - **2.2.2** `completions.py:23` falls back to
    `DEFAULT_SOURCES[0]["name"]` when `sources.json` is broken.
- **2.3** `linux-server-hardening` left the bundle in 0.13.0
  (`2980b33`). Today it is its own repository with the files
  `SKILL.md` (1.2.0), `MEMORIES.md`, and `phronesis_feed.json`.
  The feed declares source `nolivaldez`, id
  `nolivaldez.linux-server-hardening`, category `security`, files
  `["*.md", {"pattern": "MEMORIES.md", "protected": true}]`, and
  install `{"type": "git", "url": ".../linux-server-hardening.git"}`
  with no `ref`.
- **2.4** Git installs (SPEC item 14.2.2.3, `sources.fetch`,
  `sources.py:671`) clone the whole repository and materialize it from
  its root. There is **no `subdir`** for git; only archives have one
  (`sources.py:621`). A git entry pointing at a repository with several
  skills would therefore sweep every `*.md` in it, including the README
  and other skills' files, into one install. Phase 2 fixes this, and
  the move cannot work without it.
- **2.5** Tests isolate the config home with `PHRONESIS_CONFIG` set to a
  temp dir that has no `sources.json` (`test/test_cli.py:17`
  `config` fixture). Today that means builtin only. Once the default
  holds a git URL, every such test would clone from the network.
  Phase 3 has to guard that.
- **2.6** The owner's machine already has
  `{"name": "nolivaldez", "ref": ".../linux-server-hardening.git"}` in
  `~/.config/phronesis/sources.json`. It has `installed.json` rows with
  `source: nolivaldez`, `id: nolivaldez.linux-server-hardening`,
  version 1.2.0, and `resolved_commit` `c2f9db3`. Other users who
  followed README.md (line 142) have the same row.
- **2.7** The daedalus-scripts precedent, mirrored here:
  - **2.7.1** One repository, one folder per item, with the feed
    (`daedalus_feed.json`), `README.md`, `autotest.py`, `conftest.py`,
    `pyproject.toml` (a `dev` group), and `.gitignore` at the root.
  - **2.7.2** Each feed row pins `install.ref` to a release tag and
    names its folder with `install.subdir`.
  - **2.7.3** daedalus lists the repository in `DEFAULT_SOURCES`. Its
    tests write a builtin-only sources file, so no test fetches the
    default feed. A dedicated `test_default_source.py` covers the
    default.

## 3. Decisions

Settled for this plan. The owner can override any of them before
Phase 1 starts.

- **3.1** The source name stays `nolivaldez` and the id stays
  `nolivaldez.linux-server-hardening`. The phronesis-skills feed
  declares `"source": "nolivaldez"`.
  - **3.1.1** Why: every existing `installed.json` row records
    `source: nolivaldez` and that id. `update` resolves by recorded
    source and id (`cli.py:592` `resolve_tracked`). Keeping both means
    existing installs follow the new repository with no reinstall, and
    the README install command does not change.
  - **3.1.2** Rejected: a `phronesis` source with `phronesis.<name>` ids,
    which would mirror daedalus's `daedalus` naming. Every existing
    install would show as in no registered source (SPEC item 6.17). It
    would also need an id-rename map that phronesis does not have.
- **3.2** Git installs gain `subdir` (Phase 2), the same key archives
  already have and daedalus git installs have. The alternative is a
  `local` entry resolved inside the cached clone of the feed. It works
  with no code change, but it records no `resolved_commit`, cannot
  pin a ref, and ties the install to the feed's 24-hour cache.
  Rejected.
- **3.3** Each skill is pinned to a per-skill tag
  `<skill>/v<version>`, for example `linux-server-hardening/v1.2.0`.
  A single repository-wide `v<version>` (daedalus-scripts) cannot
  version several skills on their own. Pinning removes the
  "git install has no ref pinned" warning (`sources.py:695`), which
  the current linux-server-hardening feed triggers on every install.
- **3.4** History is kept. The phronesis-skills repository imports the
  linux-server-hardening commits under the `linux-server-hardening/`
  prefix with `git subtree add` (not squashed). The old repository is
  deleted afterwards, and MEMORIES.md item 1.4.6 treats git as the
  memory's history.
- **3.5** An empty `sources` list keeps meaning "the default" (SPEC item
  14.1, unchanged), so it now means builtin plus nolivaldez. A user
  who wants builtin only keeps the builtin row and removes the other
  (`phronesis source remove nolivaldez`). This differs from daedalus
  on purpose: it is phronesis's existing rule.
- **3.6** A registered ref equal to the retired
  `https://gitea.nolivaldeziii.com/nvaldez/linux-server-hardening.git`
  is rewritten to the phronesis-skills URL (Phase 4). This is the one
  exception to "an existing `sources.json` is never changed by a new
  default". It fixes a ref that is about to stop resolving and adds
  nothing new.
- **3.7** Release as 0.20.0 (minor): a new default source and a new feed
  key. Nothing existing breaks.

## 4. Phase 1: build the phronesis-skills repository

Work in a clone of
`https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git` (empty
today). No phronesis change is needed for this phase, but tags and
the feed are only usable once Phase 2 ships `subdir`.

- **4.1** Import the skill with its history:

  ```bash
  git clone https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git
  cd phronesis-skills || exit 1
  git commit --allow-empty -m "Initial commit"   # subtree add needs a HEAD
  git subtree add --prefix=linux-server-hardening \
      https://gitea.nolivaldeziii.com/nvaldez/linux-server-hardening.git main
  git rm linux-server-hardening/phronesis_feed.json   # the feed moves to the root
  ```

  - **4.1.1** `linux-server-hardening/SKILL.md` and `MEMORIES.md` must
    stay byte-identical to `c2f9db3`. `installed.json` stores their
    sha256 (`SKILL.md` `23a7d250...`, `MEMORIES.md` `5278f546...`), so
    identical bytes keep `phronesis verify` at `ok` after migration.
    Check with `sha256sum linux-server-hardening/*.md`.
- **4.2** Target layout:

  ```text
  phronesis-skills/
  ├── phronesis_feed.json          # the one feed for every skill (SPEC 14.2)
  ├── README.md                    # skill table, use, development, release
  ├── autotest.py                  # feed check + daedalus linter
  ├── pyproject.toml               # dev dependency group only
  ├── daedalus-lint.json           # same settings as phronesis
  ├── .gitignore                   # copy of daedalus-scripts/.gitignore
  └── linux-server-hardening/
      ├── SKILL.md
      └── MEMORIES.md
  ```

- **4.3** `phronesis_feed.json` at the root:

  ```json
  {
    "source": "nolivaldez",
    "skills": [
      {
        "id": "nolivaldez.linux-server-hardening",
        "name": "linux-server-hardening",
        "description": "<exact SKILL.md description, unchanged>",
        "category": "security",
        "files": [
          "*.md",
          {"pattern": "MEMORIES.md", "protected": true}
        ],
        "install": {
          "type": "git",
          "url": "https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git",
          "ref": "linux-server-hardening/v1.2.0",
          "subdir": "linux-server-hardening"
        }
      }
    ]
  }
  ```

  - **4.3.1** No `version` key anywhere (SPEC item 14.2.1).
  - **4.3.2** `files` patterns are matched relative to the subdir (Phase
    2, skills plan item 5.2.3), so `*.md` takes only the skill's own
    files.
- **4.4** `autotest.py`, modelled on daedalus-scripts `autotest.py`,
  runs these checks and exits non-zero if any fails:
  - **4.4.1** `feed`: every row's `subdir` exists and holds `SKILL.md`
    and `MEMORIES.md` (phronesis SPEC item 4.7). The row's `name`,
    `description`, and `category` equal the SKILL.md front matter, and
    `name` equals the folder name. The id is `nolivaldez.<name>`. No
    row has a `version`. Every skill folder has exactly one row (the
    drift rule of phronesis SPEC item 14.7). Every `ref` is a tag
    that exists locally (`git tag --list`) and whose tree holds the
    same `SKILL.md` version as the ref name.
  - **4.4.2** `linter`: `python -m daedalus builtin.linter all .`, the
    same call as daedalus-scripts.
  - **4.4.3** Use only the standard library plus PyYAML for the front
    matter, which comes in with daedalus-tools. Tests never import
    phronesis.
- **4.5** `pyproject.toml`: a `[dependency-groups] dev` with
  `daedalus-tools>=0.29.0,<1` and `pyyaml`. The repository builds no
  package.
- **4.6** `README.md` follows daedalus-scripts `README.md`:
  - **4.6.1** A skills table: skill, id, version, category, description.
  - **4.6.2** Use: "a default source of phronesis 0.20.0 and newer; on
    older phronesis run
    `phronesis source add https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git`",
    then `phronesis install nolivaldez.linux-server-hardening`.
  - **4.6.3** Adding a skill: folder, `SKILL.md` (front matter of
    phronesis SPEC items 4.2 and 4.3), `MEMORIES.md` from the phronesis
    `skill/memory/MEMORIES.md` template, a feed row, a tag, and a
    README row.
  - **4.6.4** Release: bump `version` in the skill's `SKILL.md`, commit,
    tag `git tag -a <skill>/v<version> -m "<skill> <version>"`, set
    that row's `ref` to the tag, commit, then push the commit and the
    tag. Installed copies move only when `phronesis update` runs, and
    it shows the draft first.
- **4.7** Tag `linux-server-hardening/v1.2.0` on the commit that holds
  the moved files, before the commit that writes the feed. Push `main`
  and the tag. Pushing is outward-facing, so the developer confirms
  with the owner before the first push.
- **4.8** Acceptance: `python autotest.py` passes in phronesis-skills.
  `git show linux-server-hardening/v1.2.0:linux-server-hardening/SKILL.md`
  shows version 1.2.0. `git log -- linux-server-hardening/SKILL.md`
  shows the imported history.

## 5. Phase 2: git installs gain subdir

- **5.1** SPEC first. In SPEC item 14.2.2.3, change "`git`: `url` plus an
  optional `ref`" to "`url`, an optional `ref`, and an optional
  `subdir`". Add a new child item, 14.2.2.3.1:
  - **5.1.1** `subdir` is a non-empty relative path with forward slashes:
    no leading `/`, no `\`, no `..` part, no `:` in the first part
    (daedalus `feeds._relative_path`). Not starting with `-`.
  - **5.1.2** The skill root is `<checkout>/<subdir>`. It must be a
    directory, not a symlink, and must resolve inside the checkout.
    Otherwise the install refuses with
    `<id>: repository holds no '<subdir>' directory (SPEC item 14.2.2.3.1)`.
  - **5.1.3** `files` patterns, the `SKILL.md` checks of item 14.2.1,
    and the strict front matter of item 14.2.3 all apply to the skill
    root, not the checkout root.
  - **5.1.4** Several entries of one feed may share a `url` with
    different `ref` and `subdir` values. Each `(url, ref)` pair is its
    own cached checkout (the existing cache key, `sources.py:270`).
- **5.2** Code, in `src/phronesis/sources.py`:
  - **5.2.1** Add `_valid_subdir(value) -> bool` with the rules of 5.1.1.
    Call it from `_valid_entry` for `git` (new), and for `archive`
    too, which today accepts any string. An invalid `subdir` makes the
    entry invalid, so it is skipped with a stderr warning like any
    other bad entry.
  - **5.2.2** In `fetch()`, git branch (`sources.py:697`): after
    `_git_clone_cached`, set `raw_dir = clone / subdir` when `subdir`
    is given. Check `raw_dir.is_dir()`, `not raw_dir.is_symlink()`,
    and `raw_dir.resolve().is_relative_to(clone.resolve())`, else raise
    `SourcesError` (5.1.2).
  - **5.2.3** `_materialize(raw_dir, ...)` already walks from `raw_dir`
    and matches paths relative to it. That function does not change.
- **5.3** `schemas/feed.schema.json`: add `"subdir": {"type": "string",
  "pattern": "^(?![/-])(?!.*(^|/)\\.\\.(/|$))[^\\\\]+$"}` to the git
  install object. Use the same pattern on the archive `subdir`.
- **5.4** Tests in `test/test_sources.py`. Use a local bare repository
  with `PHRONESIS_ALLOW_LOCAL_GIT=1`, as the existing git tests do
  (for example `test_git_install_ref_defaults_to_latest_roller`).
  - **5.4.1** Two skills in one repository. Installing each with its
    `subdir` installs only that skill's files. The README at the root
    and the other skill's files are not installed.
  - **5.4.2** `subdir` plus a pinned tag checks out that tag's tree, and
    `resolved_commit` is the tag's commit.
  - **5.4.3** A missing subdir refuses with the 5.1.2 message, and
    nothing is installed.
  - **5.4.4** `subdir` values `../x`, `/abs`, `a\\b`, `-x`, and `""`
    make the entry invalid, with a warning and the entry skipped.
  - **5.4.5** A subdir that is a symlink pointing outside the checkout is
    refused.
  - **5.4.6** An archive entry with `subdir: "../x"` is now invalid too.
- **5.5** Acceptance: `uv run python autotest.py` passes, with coverage
  of `sources.py` at 90 percent or more (SPEC item 15.15).

## 6. Phase 3: phronesis-skills is a default source

- **6.1** SPEC first.
  - **6.1.1** Item 14.1.1 becomes: default content
    `{"sources": [{"name": "builtin", "ref": "builtin://"},
    {"name": "nolivaldez", "ref": "https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git"}]}`.
  - **6.1.2** Add item 14.1.3: "The `nolivaldez` default is the owner's
    phronesis-skills repository. It adds no code: nothing installs
    until the user runs `install` and answers the draft. An existing
    `sources.json` with rows is never changed by a new default (the
    one exception is SPEC item 14.12). Removing the `nolivaldez` row
    drops the default source like any other; a file holding only the
    builtin row stays builtin only."
  - **6.1.3** SPEC item 14.1 keeps "an empty `sources` list behaves the
    same" (skills plan item 3.5).
  - **6.1.4** SPEC item 14.8: the bootstrap message names both default
    sources.
- **6.2** Code:
  - **6.2.1** `sources.py`:

    ```python
    PHRONESIS_SKILLS_REF = "https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git"
    # Missing or empty sources.json: builtin plus the owner's phronesis-skills (SPEC 14.1.1, 14.1.3).
    DEFAULT_SOURCES = [{"name": "builtin", "ref": BUILTIN_REF},
                       {"name": "nolivaldez", "ref": PHRONESIS_SKILLS_REF}]
    ```

  - **6.2.2** `cli.py` `edit_source_file()`: change the message to
    `bootstrapped <path> with the default sources (builtin, nolivaldez);`.
    The detection condition at `cli.py:993` compares with
    `DEFAULT_SOURCES` and still works. Re-check it against the new
    list: a file holding exactly the two default rows must not be
    rewritten on every `source edit`. Add a test for that case.
  - **6.2.3** `completions.py:23` needs no change: `DEFAULT_SOURCES[0]`
    is still builtin. Better, use every default name:
    `[row["name"] for row in sources.DEFAULT_SOURCES]`.
  - **6.2.4** `structure.md` item 3 diagram, node B: change "missing or
    empty = builtin default" to "missing or empty = builtin +
    nolivaldez default".
- **6.3** Test isolation, the daedalus `conftest.py` pattern adapted:
  - **6.3.1** In `test/conftest.py`, add an autouse fixture that
    monkeypatches `sources.DEFAULT_SOURCES` to the builtin-only list.
    No test reaches the network through the default. `cli.py`,
    `completions.py`, and `sources.registered()` all read the module
    attribute, so one patch covers them. Do not write a `sources.json`
    here, as daedalus did: `test_missing_sources_file_*` and the
    `source edit` tests depend on the file being missing.
  - **6.3.2** Also in that fixture, make `sources._git` raise when its
    arguments contain `PHRONESIS_SKILLS_REF`. A future test that
    escapes the patch then fails loudly instead of cloning.
  - **6.3.3** The tests that pin the default list read
    `sources.DEFAULT_SOURCES` and so follow the patch. They stay
    valid: `test_sources.py:57`, `test_sources.py:61`,
    `test_sources_cache.py:477`, and the three `source edit` tests at
    `test_cli.py:669-700`. Rename `*_means_default_builtin` to
    `*_means_the_default`.
- **6.4** New `test/test_default_source.py`, which undoes the 6.3.1
  patch with `monkeypatch.setattr(sources, "DEFAULT_SOURCES",
  REAL_DEFAULT)`, where `REAL_DEFAULT` is captured at import:
  - **6.4.1** A missing `sources.json` gives
    `[builtin, nolivaldez]`, and the `nolivaldez` ref is
    `PHRONESIS_SKILLS_REF`.
  - **6.4.2** An empty `sources` list gives the same two rows (item 14.1).
  - **6.4.3** A file holding only the builtin row stays builtin only
    (item 14.1.3).
  - **6.4.4** `source edit` on a missing file writes both rows.
  - **6.4.5** `source add` of the phronesis-skills URL on a fresh home
    exits 2 with `source 'nolivaldez' is already registered`. Stub
    `feed_text` to return a fixture feed with `"source": "nolivaldez"`.
  - **6.4.6** `catalog`: stub `feed_text` for `PHRONESIS_SKILLS_REF`
    to return a copy of the Phase 1 feed. The catalog then lists
    `nolivaldez.linux-server-hardening` with version `-` (SPEC item
    14.3), and nothing is installed.
  - **6.4.7** With `--offline` and nothing cached, `catalog` prints the
    source-skipped warning for `nolivaldez`, still lists builtin, and
    exits 0 (SPEC items 14.3, 15.2).
- **6.5** Acceptance: autotest passes with no network. To check, run
  the suite with `git` removed from `PATH`, or block outbound traffic.

## 7. Phase 4: move existing registrations off the old repository

- **7.1** SPEC: add item 14.12, retired refs. phronesis keeps a map
  `RETIRED_REFS` from a retired source ref to its replacement. Today
  it has one entry, the old `linux-server-hardening.git` URL mapped
  to `PHRONESIS_SKILLS_REF`. When `registered()` reads a
  `sources.json` row whose `ref` is a key of the map, it rewrites the
  row's `ref` and writes the file back under the lock, atomically
  (SPEC item 15.6). It prints once to stderr:
  `phronesis: source 'nolivaldez' moved to <new ref>; sources.json updated`.
  The row keeps its `name`. Nothing else in the file changes.
- **7.2** Code, in `sources.py`:
  - **7.2.1** The map:

    ```python
    RETIRED_REFS = {
        "https://gitea.nolivaldeziii.com/nvaldez/linux-server-hardening.git":
            PHRONESIS_SKILLS_REF,
    }
    ```

  - **7.2.2** In `registered()`, after validating the rows, collect the
    rows whose `ref` is in `RETIRED_REFS`. If there are any, take
    `state.locked(path)`, re-read the file, rewrite those refs, call
    `state.atomic_write`, and warn through `_warn`. Return the
    rewritten rows.
  - **7.2.3** When the rewrite gives a row the same ref as another row,
    for example a user who already ran `source add` for
    phronesis-skills under another name, drop the retired row instead
    of duplicating it, and say so in the warning.
  - **7.2.4** A read-only config dir (`OSError` on write) still returns
    the rewritten rows in memory and warns that the file could not be
    updated. The run is not aborted.
- **7.3** Why this is enough for installed copies: the rows in
  `installed.json` record `source: nolivaldez` and the id
  `nolivaldez.linux-server-hardening`, both unchanged (skills plan
  item 3.1). `update` resolves them in the phronesis-skills feed. The
  version stays 1.2.0, so `update` reports them up to date. The files
  are byte-identical (skills plan item 4.1.1), so `verify` stays `ok`.
  The next real update records the new `resolved_commit`.
- **7.4** Tests, in `test/test_sources.py`:
  - **7.4.1** A sources file with builtin plus `nolivaldez` → old URL is
    rewritten to the new URL on the first `registered()`. The warning
    is printed once, and a second call neither warns nor writes.
  - **7.4.2** Other rows and their order are untouched.
  - **7.4.3** The duplicate case of 7.2.3 leaves one row.
  - **7.4.4** A read-only `sources.json` returns the new ref and warns,
    with no exception.
  - **7.4.5** End to end with a local bare repository standing in for
    phronesis-skills: a tracked install recorded from the old source
    updates as up to date after the rewrite.
- **7.5** Keep the map for at least two minor releases (0.20 and 0.21).
  Its removal is a CHANGELOG entry.

## 8. Phase 5: documentation

- **8.1** `README.md`:
  - **8.1.1** Replace the "moved to its own repository" paragraph (line
    142) with a "Default source skills" section. phronesis 0.20.0
    registers the phronesis-skills source by default. List its skills
    in a table: skill, id, category, link to
    `https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills/src/branch/main/<skill>/SKILL.md`.
    Absolute links, as SPEC item 12.7 requires. Install with
    `phronesis install nolivaldez.linux-server-hardening`. Remove the
    source with `phronesis source remove nolivaldez`.
  - **8.1.2** In the sources section, say that a new home starts with
    `builtin` and `nolivaldez`, and that the default fetches the feed
    but installs nothing.
- **8.2** `CONTRIBUTING.md`: in "Adding a skill", add a note that a skill
  that need not ship in the wheel goes to phronesis-skills, with a
  link to its README section on adding a skill.
- **8.3** `CHANGELOG.md`: add a 0.20.0 entry with these items:
  - **8.3.1** Added: the phronesis-skills source is a default source
    named `nolivaldez`. It installs nothing by itself (SPEC 14.1.1,
    14.1.3).
  - **8.3.2** Added: git installs take `subdir` (SPEC 14.2.2.3.1). An
    archive `subdir` must now be a safe relative path.
  - **8.3.3** Changed: a registered ref to the retired
    linux-server-hardening repository is rewritten to phronesis-skills
    (SPEC 14.12).
- **8.4** `SPEC.md`: bump the front matter `version`. Check that the
  1.2 usage block and item 3.1.1 still read correctly; `catalog` now
  lists the default source too.
- **8.5** `structure.md`: the item 6.2.4 change, and a bump of its
  version and its "drawn at commit" line (item 1.4).

## 9. Phase 6: release 0.20.0

- **9.1** Bump `version` in `pyproject.toml` to 0.20.0, run `uv lock`,
  and commit.
- **9.2** Follow SPEC section 12: tag `v0.20.0`, move `stable` and
  `latest` onto it, run `.venv/bin/python publish.py`, then
  `publish.py --upload`.
- **9.3** Order matters: phronesis-skills (Phase 1) must be pushed and
  tagged before 0.20.0 is published. Otherwise the first `catalog` on
  every new machine warns that the default source cannot be read.

## 10. Phase 7: retire the linux-server-hardening repository

The owner does this, after 0.20.0 is on PyPI.

- **10.1** On the owner's machine, upgrade with
  `uv tool upgrade phronesis`. Run `phronesis source list`: the
  `nolivaldez` row shows the phronesis-skills ref (Phase 4 rewrite).
- **10.2** Run `phronesis update` (reports up to date), then
  `phronesis verify` (all `ok`). Both claude-code and hermes installs
  of `linux-server-hardening` are tracked to `nolivaldez`.
- **10.3** Optional but safer: first archive the linux-server-hardening
  repository in Gitea (read-only) for one release cycle, then delete
  it. Any machine that has not upgraded keeps working until the
  deletion.
- **10.4** Delete the repository. On phronesis 0.19.0 or older, a home
  still pointing at it then warns `source 'nolivaldez' ... source
  skipped`. Its installed skill stays as it is (SPEC item 7.4), and
  upgrading phronesis fixes it.
- **10.5** Remove the local checkout
  `/home/user/repositories/linux-server-hardening`.

## 11. Risks

- **11.1** First-run network. A fresh home now clones phronesis-skills on
  the first `catalog`, `search`, `show`, or `install`. Offline, that
  is one warning per run until the cache exists (SPEC item 15.2).
  Accepted: daedalus does the same.
- **11.2** Gitea availability. If gitea.nolivaldeziii.com is down, every
  user sees a skipped-source warning, but builtin keeps working.
  Accepted. A GitHub mirror can be added later as a second ref.
- **11.3** Lock files. A lock file exported before migration records
  `resolved_commit` `c2f9db3`. `phronesis import` refuses a commit that
  no longer matches its pin (SPEC item 15.11), and the
  phronesis-skills tag points at a new commit. Re-export lock files
  after the upgrade, and say so in the CHANGELOG.
- **11.4** Trust posture. A default source is a publisher that every
  user trusts by default (SPEC item 14.9). Only the owner pushes to
  phronesis-skills, and pinned tags mean a push to `main` changes no
  installed skill until the feed's `ref` moves.
- **11.5** Tests reaching the network. This is guarded by skills plan
  items 6.3.1 and 6.3.2, and CI has no special network access.

## 12. Verification checklist

- [ ] **12.1** phronesis-skills: `python autotest.py` passes. The tag
  `linux-server-hardening/v1.2.0` exists on the remote, and the
  `*.md` sha256 values match `c2f9db3`.
- [ ] **12.2** phronesis: `uv run python autotest.py` passes, with
  coverage of `cli.py` and `sources.py` at 90 percent or more.
- [ ] **12.3** Fresh home:
  `PHRONESIS_CONFIG=$(mktemp -d) phronesis catalog` lists
  `nolivaldez.linux-server-hardening`.
- [ ] **12.4** Fresh home: `phronesis install linux-server-hardening
  --harness claude-code` installs only `SKILL.md` and `MEMORIES.md`,
  and `installed.json` records `source: nolivaldez` and a
  `resolved_commit` equal to the tag's commit.
- [ ] **12.5** Fresh home: `phronesis source remove nolivaldez`, then
  `catalog` shows builtin only and the file holds one row.
- [ ] **12.6** Migrated home: a copy of the owner's
  `~/.config/phronesis` gets its ref rewritten on the first run.
  `update` reports up to date and `verify` reports all `ok`.
- [ ] **12.7** Offline fresh home: `phronesis --offline catalog` warns
  once and exits 0.
- [ ] **12.8** 0.20.0 is on PyPI before the linux-server-hardening
  repository is deleted (skills plan items 9.3, 10.4).
