---
name: phronesis-skills-plan
version: 0.9.0
description: Plan for the phronesis-skills repository and shipping it as the default phronesis source.
title: phronesis plan, phronesis-skills default source
---

# phronesis plan: phronesis-skills default source

How phronesis ships the owner's skills repository,
[phronesis-skills](https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills),
as a default source named `phronesis` next to `builtin`. The first
skill moved there is `linux-server-hardening`, which now lives in its
own repository,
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
- [6. Phase 3: phronesis is a default source](#6-phase-3-phronesis-is-a-default-source)
- [7. Phase 4: migrate the nolivaldez source and id](#7-phase-4-migrate-the-nolivaldez-source-and-id)
- [8. Phase 5: documentation](#8-phase-5-documentation)
- [9. Phase 6: release 0.20.0](#9-phase-6-release-0200)
- [10. Phase 7: retire the linux-server-hardening repository](#10-phase-7-retire-the-linux-server-hardening-repository)
- [11. Risks](#11-risks)
- [12. Verification checklist](#12-verification-checklist)
- [13. Follow-up: tab completion in Windows PowerShell](#13-follow-up-tab-completion-in-windows-powershell)
- [14. Follow-up: self-update with phronesis --update](#14-follow-up-self-update-with-phronesis---update)
- [15. Review 2026-12-02: architecture, UX, and libraries](#15-review-2026-12-02-architecture-ux-and-libraries)
  - [15.1 What to keep](#151-what-to-keep)
  - [15.2 Flaws](#152-flaws)
  - [15.3 Architecture](#153-architecture)
  - [15.4 Third-party libraries](#154-third-party-libraries)
  - [15.5 Consistency with daedalus and fiona-assistant](#155-consistency-with-daedalus-and-fiona-assistant)
- [16. Follow-up: skill dependencies](#16-follow-up-skill-dependencies)
- [17. Follow-up: code-architect and code-developer skills](#17-follow-up-code-architect-and-code-developer-skills)
  - [17.1 The workflow](#171-the-workflow)
  - [17.2 The implementation-spec.md format](#172-the-implementation-specmd-format)
  - [17.3 code-architect](#173-code-architect)
  - [17.4 code-developer](#174-code-developer)
  - [17.5 specification-writer 2.0.0](#175-specification-writer-200)
  - [17.6 Order of work and done when](#176-order-of-work-and-done-when)

<!-- toc-end -->

## 1. Goal and outcome

- **1.1** After this plan, a new phronesis config home starts with two
  sources:
  - **1.1.1** `builtin` (`builtin://`): the skills bundled in the wheel,
    unchanged.
  - **1.1.2** `phronesis`
    (`https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git`):
    the default skills repository that ships with phronesis. Its
    publisher is `phronesis`.
- **1.2** Every skill in phronesis-skills has the id
  `phronesis.<name>`, and its feed declares `"source": "phronesis"`.
  Nothing in that repository uses `nolivaldez`.
- **1.3** `phronesis catalog` and `phronesis search hardening` list
  `phronesis.linux-server-hardening` with no `source add` step.
  `phronesis install phronesis.linux-server-hardening` (or the bare
  name `linux-server-hardening`) shows the draft and installs after
  confirmation.
- **1.4** The default source adds no code and installs nothing by itself.
  Only `install` plus a confirmed draft writes a skill, the same rule as
  daedalus SPEC item 13.3.2.1.
- **1.5** Machines that registered the old `nolivaldez` source keep
  working after the old repository is deleted (skills plan section 7):
  - **1.5.1** The `nolivaldez` row in `sources.json` becomes the
    `phronesis` row.
  - **1.5.2** Installed copies are renamed to `source: phronesis` and
    `id: phronesis.linux-server-hardening` and keep updating, with no
    reinstall.
  - **1.5.3** The old id `nolivaldez.linux-server-hardening` still
    resolves, with a note, in `install`, `show`, and `import`.
- **1.6** New skills added to phronesis-skills later need no phronesis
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
  `~/.config/phronesis/sources.json`. It has `installed.json` rows for
  the claude-code and hermes harnesses, each with `source: nolivaldez`,
  `id: nolivaldez.linux-server-hardening`, version 1.2.0, and
  `resolved_commit` `c2f9db3`. Other users who followed README.md
  (line 142) have the same row.
- **2.7** `update` resolves a tracked install inside its recorded source
  only (`cli.py:592` `resolve_tracked`: by id, then by name, both with
  `source=origin`). An install recorded as `nolivaldez` therefore finds
  nothing once that source is gone, and reports "in no registered
  source anymore; kept as is" (SPEC item 7.4). It also never re-records
  an install that is already up to date. This is why Phase 4 rewrites
  the state rows instead of relying on the existing "moved from id"
  note at `cli.py:635`.
- **2.8** The daedalus-scripts precedent, mirrored here:
  - **2.8.1** One repository, one folder per item, with the feed
    (`daedalus_feed.json`), `README.md`, `autotest.py`, `conftest.py`,
    `pyproject.toml` (a `dev` group), and `.gitignore` at the root.
  - **2.8.2** The feed's source and the id group carry the tool's own
    name (`"source": "daedalus"`, `daedalus.linux-security-audit`).
    Here they are `phronesis` and `phronesis.<name>`.
  - **2.8.3** Each feed row pins `install.ref` to a release tag and
    names its folder with `install.subdir`.
  - **2.8.4** daedalus lists the repository in `DEFAULT_SOURCES`. Its
    tests write a builtin-only sources file, so no test fetches the
    default feed. A dedicated `test_default_source.py` covers the
    default.
  - **2.8.5** daedalus maps a moved id to its new id and source
    (`daedalus/tests/test_moved.py`), the model for skills plan
    item 7.3.

## 3. Decisions

- **3.1** The source name, the publisher, and the id group are all
  `phronesis` (owner decision, 2026-11-29). The phronesis-skills feed
  declares `"source": "phronesis"`, and every row's id is
  `phronesis.<name>`. `nolivaldez` appears nowhere in phronesis-skills.
  It survives in phronesis only as the old name in the migration
  tables of Phase 4.
- **3.2** The name `phronesis` is reserved for the default ref, the same
  way `builtin` belongs to `builtin://` (SPEC item 14.6 gains this).
  `source add` refuses any other feed that declares
  `"source": "phronesis"`. A third-party feed therefore cannot take the
  default publisher's name, even after the user removed the default
  row.
- **3.3** Git installs gain `subdir` (Phase 2), the same key archives
  already have and daedalus git installs have. The alternative is a
  `local` entry resolved inside the cached clone of the feed. It works
  with no code change, but it records no `resolved_commit`, cannot
  pin a ref, and ties the install to the feed's 24-hour cache.
  Rejected.
- **3.4** Each skill is pinned to a per-skill tag
  `<skill>/v<version>`, for example `linux-server-hardening/v1.2.0`.
  A single repository-wide `v<version>` (daedalus-scripts) cannot
  version several skills on their own. Pinning removes the
  "git install has no ref pinned" warning (`sources.py:695`), which
  the current linux-server-hardening feed triggers on every install.
- **3.5** History is kept. The phronesis-skills repository imports the
  linux-server-hardening commits under the `linux-server-hardening/`
  prefix with `git subtree add` (not squashed). The old repository is
  deleted afterwards, and MEMORIES.md item 1.4.6 treats git as the
  memory's history.
- **3.6** An empty `sources` list keeps meaning "the default" (SPEC item
  14.1, unchanged), so it now means builtin plus phronesis. A user who
  wants builtin only keeps the builtin row and removes the other
  (`phronesis source remove phronesis`). This differs from daedalus on
  purpose: it is phronesis's existing rule.
- **3.7** Existing registrations and installs are migrated
  automatically (Phase 4). This is the one exception to "an existing
  `sources.json` is never changed by a new default". It replaces a
  source that is about to stop resolving, under a name that is being
  retired, and adds nothing new.
- **3.8** Release as 0.20.0 (minor): a new default source, a new feed
  key, and a reserved source name. Nothing existing breaks; old ids
  keep resolving through the moved-id table.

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
  - **4.1.2** Neither file names the source or the id, so neither
    changes. Check with `grep -rn nolivaldez .`, which must find
    nothing outside `.git`.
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
    "source": "phronesis",
    "skills": [
      {
        "id": "phronesis.linux-server-hardening",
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
  - **4.4.1** `feed`:
    - **4.4.1.1** The feed declares `"source": "phronesis"`.
    - **4.4.1.2** Every row's `subdir` exists and holds `SKILL.md` and
      `MEMORIES.md` (phronesis SPEC item 4.7).
    - **4.4.1.3** The row's `name`, `description`, and `category` equal
      the SKILL.md front matter, and `name` equals the folder name.
    - **4.4.1.4** The id is `phronesis.<name>`, and no row has a
      `version`.
    - **4.4.1.5** Every skill folder has exactly one row (the drift rule
      of phronesis SPEC item 14.7).
    - **4.4.1.6** Every `url` is the phronesis-skills URL.
    - **4.4.1.7** Every `ref` is a tag that exists locally
      (`git tag --list`), and that tag's tree holds the `SKILL.md`
      version named in the ref.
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
  - **4.6.2** Use: "the default `phronesis` source of phronesis 0.20.0
    and newer; on older phronesis run
    `phronesis source add https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git`",
    then `phronesis install phronesis.linux-server-hardening`.
  - **4.6.3** Adding a skill: folder, `SKILL.md` (front matter of
    phronesis SPEC items 4.2 and 4.3), `MEMORIES.md` from the phronesis
    `skill/memory/MEMORIES.md` template, a feed row with id
    `phronesis.<name>`, a tag, and a README row.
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
- **4.9** Follow-up release, done 2026-11-29: `linux-server-hardening`
  1.2.1 makes both files lint clean, so the linter of item 4.4.2 runs
  over every skill folder with no exclusion. The description is a
  folded YAML scalar, and the MEMORIES.md link to sectionize-markdown
  is an absolute phronesis repository URL. It is tagged
  `linux-server-hardening/v1.2.1`, and the feed `ref` points there. The
  `v1.2.0` tag stays on the byte-identical import. Migrated installs
  still `verify` as `ok`, because their installed files are
  unchanged. `update` then offers 1.2.0 to 1.2.1 with the usual draft,
  and MEMORIES.md stays protected.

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

## 6. Phase 3: phronesis is a default source

- **6.1** SPEC first.
  - **6.1.1** Item 14.1.1 becomes: default content
    `{"sources": [{"name": "builtin", "ref": "builtin://"},
    {"name": "phronesis", "ref": "https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git"}]}`.
  - **6.1.2** Add item 14.1.3: "The `phronesis` default is the
    phronesis-skills repository, the skills that ship with phronesis
    without being bundled in the wheel. Its feed declares
    `"source": "phronesis"`, and its ids are `phronesis.<name>`. It
    adds no code: nothing installs until the user runs `install` and
    answers the draft. An existing `sources.json` with rows is never
    changed by a new default (the one exception is SPEC item 14.12).
    Removing the `phronesis` row drops the default source like any
    other; a file holding only the builtin row stays builtin only."
  - **6.1.3** SPEC item 14.1 keeps "an empty `sources` list behaves the
    same" (skills plan item 3.6).
  - **6.1.4** SPEC item 14.6 gains: "The names `builtin` and `phronesis`
    are reserved. `builtin` belongs to `builtin://`, and `phronesis`
    belongs to the phronesis-skills ref. Adding another ref whose feed
    declares either name exits 2 with
    `source name '<name>' is reserved for <ref>`." Re-adding the
    phronesis-skills ref after removing it is allowed and registers
    `phronesis`.
  - **6.1.5** SPEC item 14.8: the bootstrap message names both default
    sources.
  - **6.1.6** SPEC item 14.4: the builtin source still wins collisions.
    Then `phronesis`, as the second default row, wins over sources the
    user added later. This follows from registration order, with no
    special case.
- **6.2** Code:
  - **6.2.1** `sources.py`:

    ```python
    PHRONESIS_NAME = "phronesis"
    PHRONESIS_SKILLS_REF = "https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git"
    # Missing or empty sources.json: builtin plus phronesis-skills (SPEC 14.1.1, 14.1.3).
    DEFAULT_SOURCES = [{"name": "builtin", "ref": BUILTIN_REF},
                       {"name": PHRONESIS_NAME, "ref": PHRONESIS_SKILLS_REF}]
    RESERVED_NAMES = {"builtin": BUILTIN_REF, PHRONESIS_NAME: PHRONESIS_SKILLS_REF}
    ```

  - **6.2.2** `add_source()` (`sources.py:724`): after `parse_feed`, if
    `name in RESERVED_NAMES` and `ref != RESERVED_NAMES[name]`, raise
    `SourcesError` with the 6.1.4 message before taking the lock.
  - **6.2.3** `load_feeds()` (`sources.py:463`): a registered row whose
    feed declares a reserved name from the wrong ref (a hand edit of
    `sources.json`) is skipped with a stderr warning, the same message
    as 6.2.2.
  - **6.2.4** `cli.py` `edit_source_file()`: change the message to
    `bootstrapped <path> with the default sources (builtin, phronesis);`.
    The detection condition at `cli.py:993` compares with
    `DEFAULT_SOURCES` and still works. Re-check it against the new
    list: a file holding exactly the two default rows must not be
    rewritten on every `source edit`. Add a test for that case.
  - **6.2.5** `completions.py:23`: use every default name,
    `[row["name"] for row in sources.DEFAULT_SOURCES]`.
  - **6.2.6** `structure.md` item 3 diagram, node B: change "missing or
    empty = builtin default" to "missing or empty = builtin +
    phronesis default".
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
  - **6.4.1** A missing `sources.json` gives `[builtin, phronesis]`, and
    the `phronesis` ref is `PHRONESIS_SKILLS_REF`.
  - **6.4.2** An empty `sources` list gives the same two rows (item 14.1).
  - **6.4.3** A file holding only the builtin row stays builtin only
    (item 14.1.3).
  - **6.4.4** `source edit` on a missing file writes both rows.
  - **6.4.5** `source add` of the phronesis-skills URL on a fresh home
    exits 2 with `source 'phronesis' is already registered`. Stub
    `feed_text` to return a fixture feed with `"source": "phronesis"`.
  - **6.4.6** `source add` of another ref whose feed declares
    `"source": "phronesis"` (or `"builtin"`) exits 2 with the reserved
    message, even when the default row was removed first.
  - **6.4.7** After `source remove phronesis`, `source add` of the
    phronesis-skills URL registers `phronesis` again.
  - **6.4.8** `catalog`: stub `feed_text` for `PHRONESIS_SKILLS_REF`
    to return a copy of the Phase 1 feed. The catalog then lists
    `phronesis.linux-server-hardening` with source `phronesis` and
    version `-` (SPEC item 14.3), and nothing is installed.
  - **6.4.9** With `--offline` and nothing cached, `catalog` prints the
    source-skipped warning for `phronesis`, still lists builtin, and
    exits 0 (SPEC items 14.3, 15.2).
- **6.5** Acceptance: autotest passes with no network. To check, run
  the suite with `git` removed from `PATH`, or block outbound traffic.

## 7. Phase 4: migrate the nolivaldez source and id

Three tables in `sources.py` drive the migration, all keyed by the old
value (an excerpt of `sources.py`, where `PHRONESIS_SKILLS_REF` and
`PHRONESIS_NAME` are defined above it, skills plan item 6.2.1):

```text
RETIRED_REFS = {
    "https://gitea.nolivaldeziii.com/nvaldez/linux-server-hardening.git":
        PHRONESIS_SKILLS_REF,
}
RETIRED_SOURCES = {"nolivaldez": PHRONESIS_NAME}
MOVED_IDS = {
    "nolivaldez.linux-server-hardening": "phronesis.linux-server-hardening",
}
```

- **7.1** SPEC: add item 14.12, "Retired sources and moved ids", with
  three children, items 7.2 to 7.4 below. Each table entry stays for at
  least two minor releases (0.20 and 0.21), and its removal is a
  CHANGELOG entry.
- **7.2** `sources.json` rows (SPEC item 14.12.1):
  - **7.2.1** When `registered()` reads a row whose `ref` is a key of
    `RETIRED_REFS`, it replaces the row with
    `{"name": "phronesis", "ref": PHRONESIS_SKILLS_REF}` in the same
    position.
  - **7.2.2** If a `phronesis` row or a row with that ref already exists,
    the retired row is dropped instead, so no duplicate remains.
  - **7.2.3** The file is written back under the lock, atomically (SPEC
    item 15.6), and the run prints once to stderr:
    `phronesis: source 'nolivaldez' is now the default 'phronesis' source; sources.json updated`.
    Nothing else in the file changes.
  - **7.2.4** A read-only config dir (`OSError` on write) still returns
    the rewritten rows in memory and warns that the file could not be
    updated. The run is not aborted.
  - **7.2.5** Code: in `registered()`, after validating the rows,
    collect the retired ones. If there are any, take
    `state.locked(path)`, re-read the file, apply 7.2.1 and 7.2.2, call
    `state.atomic_write`, warn through `_warn`, and return the result.
- **7.3** `installed.json` rows (SPEC item 14.12.2):
  - **7.3.1** A state row whose `id` is a key of `MOVED_IDS` gets the new
    id. A row whose `source` is a key of `RETIRED_SOURCES` gets the new
    source. `name`, `version`, `harness`, `scope`, `path`, `files`,
    `content_sha256`, `resolved_commit`, `protected`, and `installed`
    are untouched.
  - **7.3.2** The rewrite runs once, under the lock, with
    `state.save`. It prints one line per migrated row:
    `phronesis: <name> (<harness>, <scope>) moved from nolivaldez.<name> to phronesis.<name>`.
  - **7.3.3** Code: add `state.migrate(path, moved_ids, retired_sources)
    -> int`. Call it from `cli.main` before dispatching any verb that
    reads state (`list`, `update`, `uninstall`, `verify`, `outdated`,
    `export`, `install`, `import`). Pass the tables from `sources` so `state.py`
    keeps no knowledge of sources (SPEC section 11 layering). It
    returns the number of migrated rows, and with zero it writes
    nothing.
  - **7.3.4** A read-only `installed.json` warns and continues. Then
    `resolve_tracked` (`cli.py:592`) applies the same two tables in
    memory before it resolves, so `update` still works.
- **7.4** Old ids typed by the user (SPEC item 14.12.3):
  - **7.4.1** In `sources.resolve()` (`sources.py:505`), a word that is a
    key of `MOVED_IDS` and matches no entry is retried as its new id.
    On a hit, print
    `phronesis: id 'nolivaldez.linux-server-hardening' moved to 'phronesis.linux-server-hardening'`.
  - **7.4.2** `--source nolivaldez` is mapped through
    `RETIRED_SOURCES` the same way, with the same kind of note.
  - **7.4.3** `phronesis import` maps each lock row's `id` and `source`
    through the tables before resolving. The commit check of SPEC item
    15.11 still applies (skills plan item 11.3).
- **7.5** Why the installed copies then just work: after 7.3 the rows
  record `source: phronesis` and `id: phronesis.linux-server-hardening`,
  which resolve in the phronesis-skills feed. The version stays 1.2.0,
  so `update` reports them up to date. The files are byte-identical
  (skills plan item 4.1.1), so `verify` stays `ok`. The next real
  update records the new `resolved_commit`.
- **7.6** Tests, in a new `test/test_migration.py`. Use the 6.3.1
  fixture, and stub `feed_text` or use a local bare repository standing
  in for phronesis-skills.
  - **7.6.1** A sources file with builtin plus `nolivaldez` → old URL
    becomes builtin plus `phronesis` → new URL on the first
    `registered()`. The warning is printed once, and a second call
    neither warns nor writes.
  - **7.6.2** Other rows and their order are untouched.
  - **7.6.3** A file with both the retired row and a `phronesis` row
    ends with one `phronesis` row.
  - **7.6.4** A read-only `sources.json` returns the new rows and warns,
    with no exception.
  - **7.6.5** An `installed.json` with the owner's two rows (claude-code
    and hermes, both `nolivaldez`) is rewritten to `phronesis` ids and
    source. Every other field is byte-for-byte equal, and other rows
    are untouched.
  - **7.6.6** After migration, `update` reports up to date, `verify`
    reports `ok`, and `list` shows source `phronesis`.
  - **7.6.7** `install nolivaldez.linux-server-hardening` installs
    `phronesis.linux-server-hardening` and prints the moved note.
    `install --source nolivaldez linux-server-hardening` does the same.
  - **7.6.8** `import` of a lock file whose rows carry the old id and
    source resolves them to the new ones.
  - **7.6.9** A state file with no retired values is not rewritten
    (check that its mtime is unchanged).

## 8. Phase 5: documentation

- **8.1** `README.md`:
  - **8.1.1** Replace the "moved to its own repository" paragraph (line
    142) with a "Default source skills" section. phronesis 0.20.0
    registers the `phronesis` source (phronesis-skills) by default.
    List its skills in a table: skill, id, category, link to
    `https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills/src/branch/main/<skill>/SKILL.md`.
    Absolute links, as SPEC item 12.7 requires. Install with
    `phronesis install phronesis.linux-server-hardening`. Remove the
    source with `phronesis source remove phronesis`.
  - **8.1.2** In the sources section, say that a new home starts with
    `builtin` and `phronesis`, that the default fetches the feed but
    installs nothing, and that both names are reserved.
  - **8.1.3** Add one line on the migration: the `nolivaldez` source and
    ids are renamed to `phronesis` automatically.
- **8.2** `CONTRIBUTING.md`: in "Adding a skill", add a note that a skill
  that need not ship in the wheel goes to phronesis-skills with id
  `phronesis.<name>`, with a link to its README section on adding a
  skill.
- **8.3** `CHANGELOG.md`: add a 0.20.0 entry with these items:
  - **8.3.1** Added: the phronesis-skills repository is the default
    `phronesis` source. It installs nothing by itself (SPEC 14.1.1,
    14.1.3).
  - **8.3.2** Added: git installs take `subdir` (SPEC 14.2.2.3.1). An
    archive `subdir` must now be a safe relative path.
  - **8.3.3** Added: the source names `builtin` and `phronesis` are
    reserved (SPEC 14.6).
  - **8.3.4** Changed: `linux-server-hardening` is now
    `phronesis.linux-server-hardening`. The `nolivaldez` source row and
    installed rows are migrated automatically, and the old id still
    resolves with a note (SPEC 14.12). Re-export lock files after the
    upgrade.
- **8.4** `SPEC.md`: bump the front matter `version`. Check that the
  1.2 usage block and item 3.1.1 still read correctly; `catalog` now
  lists the default source too.
- **8.5** `structure.md`: the item 6.2.6 change, and a bump of its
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
  `uv tool upgrade phronesis`. Run `phronesis source list`: there is a
  `phronesis` row with the phronesis-skills ref, and no `nolivaldez`
  row.
- **10.2** Run `phronesis list`: both the claude-code and hermes
  installs of `linux-server-hardening` show source `phronesis`. Then
  run `phronesis update` (reports up to date) and `phronesis verify`
  (all `ok`).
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
  `resolved_commit` `c2f9db3`. `phronesis import` maps the id (skills
  plan item 7.4.3), but it still refuses a commit that no longer
  matches its pin (SPEC item 15.11), and the phronesis-skills tag
  points at a new commit. Re-export lock files after the upgrade, as
  the CHANGELOG says (skills plan item 8.3.4).
- **11.4** Trust posture. A default source is a publisher that every
  user trusts by default (SPEC item 14.9). Only the owner pushes to
  phronesis-skills, and pinned tags mean a push to `main` changes no
  installed skill until the feed's `ref` moves. The reserved name
  (skills plan item 3.2) stops another feed from posing as the
  default publisher.
- **11.5** State rewrite. Phase 4 writes `installed.json` without being
  asked. It touches only rows that carry a retired value, under the
  lock, atomically, and prints every row it changes. Test 7.6.9
  guards against rewrites when nothing matches.
- **11.6** Tests reaching the network. This is guarded by skills plan
  items 6.3.1 and 6.3.2, and CI has no special network access.

## 12. Verification checklist

- [ ] **12.1** phronesis-skills: `python autotest.py` passes. The tag
  `linux-server-hardening/v1.2.0` exists on the remote, the `*.md`
  sha256 values match `c2f9db3`, and `grep -rn nolivaldez` outside
  `.git` finds nothing.
- [ ] **12.2** phronesis: `uv run python autotest.py` passes, with
  coverage of `cli.py` and `sources.py` at 90 percent or more.
- [ ] **12.3** Fresh home:
  `PHRONESIS_CONFIG=$(mktemp -d) phronesis catalog` lists
  `phronesis.linux-server-hardening` with source `phronesis`.
- [ ] **12.4** Fresh home: `phronesis install linux-server-hardening
  --harness claude-code` installs only `SKILL.md` and `MEMORIES.md`,
  and `installed.json` records `source: phronesis`,
  `id: phronesis.linux-server-hardening`, and a `resolved_commit`
  equal to the tag's commit.
- [ ] **12.5** Fresh home: `phronesis source remove phronesis`, then
  `catalog` shows builtin only and the file holds one row. Adding a
  third-party feed that declares `"source": "phronesis"` exits 2.
- [ ] **12.6** Migrated home: a copy of the owner's
  `~/.config/phronesis` gets its `nolivaldez` row and both installed
  rows renamed to `phronesis` on the first run. `update` reports up
  to date and `verify` reports all `ok`.
- [ ] **12.7** `phronesis install nolivaldez.linux-server-hardening`
  resolves to the new id with the moved note.
- [ ] **12.8** Offline fresh home: `phronesis --offline catalog` warns
  once and exits 0.
- [ ] **12.9** 0.20.0 is on PyPI before the linux-server-hardening
  repository is deleted (skills plan items 9.3, 10.4).

## 13. Follow-up: tab completion in Windows PowerShell

Not part of the phronesis-skills release above; it is its own change
after 0.20.0. The same work is daedalus plan item 29.

- **13.1** Problem: `phronesis --init` only registers bash
  completion. On Windows it prints that completion is bash/zsh only
  and writes nothing (SPEC item 13.8), so tab completion does not
  work in PowerShell. Reported by the owner on 2026-11-30.
- **13.2** Goal: on Windows, `phronesis --init` registers argcomplete
  completion in the PowerShell profile, so that `phronesis <Tab>`
  completes in a new PowerShell session. Linux behavior stays the
  same.
- **13.3** Approach to confirm in the spec step:
  - **13.3.1** argcomplete 3 has PowerShell support:
    `register-python-argcomplete --shell powershell phronesis`
    prints a `Register-ArgumentCompleter` script. The managed block
    in the profile runs it, for example
    `& '<path to register-python-argcomplete>' --shell powershell phronesis | Out-String | Invoke-Expression`,
    between the same `BEGIN` / `END phronesis init: argcomplete`
    markers as on bash.
  - **13.3.2** Target: `$PROFILE` (CurrentUserCurrentHost), found by
    asking PowerShell (`pwsh`, falling back to `powershell`) for
    `$PROFILE`, not by building the path by hand, because OneDrive
    can redirect Documents. Create the file and its folder when they
    are missing. A new `--profile <path>` flag overrides the target,
    the counterpart of `--bashrc`; SPEC item 13.9 applies to it too.
  - **13.3.3** Find `register-python-argcomplete` on Windows the way
    SPEC item 13.3 does: `register-python-argcomplete.exe` in the
    interpreter's `Scripts` folder under a `uv tool` venv, then
    `PATH`.
  - **13.3.4** Idempotence, `--dry-run`, and exit 3 work as in SPEC
    items 13.5 to 13.7. The hint to activate is `. $PROFILE` or a new
    PowerShell window.
  - **13.3.5** Check that the generated completer finds the
    `phronesis.exe` shim that `uv tool install` puts on `PATH`. If an
    execution policy of `Restricted` stops the profile from loading,
    print a hint (`Set-ExecutionPolicy -Scope CurrentUser
    RemoteSigned`) and do not change the policy.
  - **13.3.6** Keep the behavior and the block format the same as
    daedalus plan item 29, so both tools share one design.
- **13.4** Order of work: SPEC section 13 first (replace item 13.8
  with a PowerShell section, add `--profile` to item 13.1, the usage
  line, and the help text), then failing tests in `test/test_cli.py`
  with `os.name`, the `$PROFILE` lookup, and the
  register-python-argcomplete path faked, then the code in
  `init_shell_completion` (`src/phronesis/cli.py`), then README, then
  a minor version bump and a CHANGELOG entry.
- **13.5** Done when: `uv run python autotest.py` passes, and on a
  Windows machine after `uv tool install phronesis`, `phronesis
  --init` in PowerShell writes the block, a new PowerShell window
  completes `phronesis <Tab>`, and a second `--init` reports
  `already enabled`.

## 14. Follow-up: self-update with phronesis --update

Requested by the owner on 2026-12-01. Not part of the phronesis-skills
release above; it is its own change. The same work is daedalus plan
item 31, which is the reference design; this section only lists what
differs for phronesis.

Status (2026-12-01): 14.2 to 14.5 implemented in 0.22.0 (SPEC item 3.12,
`src/phronesis/self_update.py`, `test/test_self_update.py`), with the final
daedalus 0.39.11 Windows behavior: the run stays in the foreground, the
`--system-certs` retry, and the locked-launcher note. Open: the by-hand
checks of 14.6.

- **14.1** Problem: updating phronesis means knowing how it was
  installed and typing `uv tool upgrade phronesis` or `pipx upgrade
  phronesis` (SPEC item 1.3, README). `phronesis source update`
  refreshes feeds only, not phronesis.
- **14.2** Goal: `phronesis --update [--dry-run]` finds the install
  method and runs the matching upgrade, with the detection, output,
  `--dry-run`, and exit codes of daedalus plan items 31.3 to 31.5,
  for the distribution `phronesis`.
- **14.3** Conflict with SPEC item 3.2: `--update` is listed there as
  a retired flag form that exits 2. The spec step takes `--update`
  out of that list and says it now means a self-update, takes no
  skill name, and is a usage error (exit 2) when a skill or a
  subcommand follows it, so the old `<skill> --update` form still
  exits 2. A test keeps that.
- **14.4** After a successful update, print one hint line:
  `installed skills are not updated; run 'phronesis update'` (SPEC
  item 7.1), so `--update` and `update` are not confused. The help
  text of both says which one updates what.
- **14.5** Order of work: SPEC section 3 (item 3.2, the usage block of
  item 3.10, and a new item for `--update`) and section 10
  (packaging: `phronesis --update` as the normal way to update), then
  failing tests in `test/test_cli.py` (the daedalus plan item 31.7.2
  cases), then the code in a new `src/phronesis/self_update.py` and
  the flag in `src/phronesis/cli.py`, then README, then a minor
  version bump and a CHANGELOG entry.
- **14.6** Done when: `uv run python autotest.py` passes, and with
  `uv tool install phronesis` one release behind, `phronesis
  --update` installs the newest release and prints both versions,
  and a second run reports `already up to date`, on the Raspberry Pi
  and on Windows in PowerShell. `phronesis linux-server-hardening
  --update` still exits 2.

## 15. Review 2026-12-02: architecture, UX, and libraries

A review of phronesis 0.22.0 (`d36a855`). The test suite was green when
it ran (368 passed). Each item says what is wrong, how it was seen,
and the proposed fix. Items marked *confirmed* were reproduced or read
directly in the code. Like the rest of this plan, nothing here is
behavior yet: SPEC changes first.

### 15.1 What to keep

- **15.1.1** These parts are sound and should stay: the uniform
  source-feed pipeline (bundled skills are just the `builtin` source),
  the mandatory `files` whitelist, protected files, hashed installs
  with `verify`, lock files, `yaml.safe_load` everywhere, https-only
  git with a `-` guard, and the tar data filter.
- **15.1.2** The usage block when phronesis runs with no verb is a good
  first screen. The fiona plan (item 4.1) borrows it.

### 15.2 Flaws

- **15.2.1** *Confirmed.* `install` and `uninstall` pick different
  harnesses. With no `--harness`, `install` writes to every detected
  harness (`harnesses.default_targets()`, `cli.py:1240`), but
  `uninstall` removes from the first detected one only
  (`harnesses.default_name()`, `cli.py:1254`).
  - **15.2.1.1** On a machine with both `~/.vibe` and `~/.claude`,
    `phronesis install x` followed by `phronesis uninstall x` leaves
    the Claude Code copy behind.
  - **15.2.1.2** The README still says the default is "the first one
    whose config directory exists".
  - **15.2.1.3** Fix: give `uninstall` the same default as `install`
    (every harness that has the skill recorded), and update the
    README.
- **15.2.2** Remote installs default to yes. The prompt is
  `proceed? [Y/n]` (`cli.py:487`), so pressing Enter installs. A skill
  is a set of instructions that an agent with shell access will
  follow, so a skill from a third-party feed deserves the same caution
  as a script. daedalus defaults to **No** for the same action. Fix:
  default to No whenever the plan includes a skill from a source other
  than `builtin`, and keep `[Y/n]` for builtin-only plans.
- **15.2.3** The confirmation flags mean something different from the
  sibling tools. `-f`/`--force` skips the question, while `-y`/`--yes`
  confirms but fails on a protected-file conflict. In daedalus, `-y`
  means "yes" and `--force` means "take a republished version", so
  someone who uses both tools will reach for the wrong flag.
  - **15.2.3.1** Fix: `-y` answers yes to the plan.
  - **15.2.3.2** A protected-file conflict needs an explicit
    `--keep-protected` or `--overwrite-protected`.
  - **15.2.3.3** Deprecate `-f` as a way to skip the prompt.
- **15.2.4** On Windows, the cache roams. `config_home` puts both state
  and the git and archive cache under `%APPDATA%` (Roaming), so on a
  domain machine every cached clone travels with the user profile.
  Item 15.4.1 proposes the fix.
- **15.2.5** The hand-written lock and zip checks are weaker than
  daedalus.
  - **15.2.5.1** `state.locked` (`state.py:75`) uses `fcntl.flock` or
    `msvcrt.locking`. On Windows, `LK_LOCK` gives up after about 10
    seconds and raises a bare `OSError`, with no friendly message.
  - **15.2.5.2** `_extract_zip_safe` (`sources.py:788`) checks only for
    a leading `/`, not `\` or a drive letter. Python's `zipfile`
    already sanitizes those, so this is not exploitable, but the check
    is misleading.
  - **15.2.5.3** The size cap trusts the archive's declared
    `file_size` (daedalus plan item 33.2.3).
  - **15.2.5.4** Fix: use `filelock` with a timeout and a message, and
    the shared safe-extract helper (item 15.3.1).
- **15.2.6** *Confirmed.* A checkout reports the wrong version.
  `.venv/bin/phronesis` prints `phronesis 0.19.0`, while
  `pyproject.toml` says `0.22.0`: the editable install's metadata is
  stale. Run development commands through `uv run`, which syncs first,
  or read the version from `pyproject.toml` when running from a
  checkout (daedalus plan item 33.2.1).
- **15.2.7** User-facing text cites SPEC and audit items. Error
  messages such as `... (audit item 2.4.3)` and `(SPEC item 14.2.2.3)`
  reach users, who have neither document. Keep those citations in
  comments.

### 15.3 Architecture

- **15.3.1** phronesis duplicates daedalus plumbing.
  - **15.3.1.1** After renaming, `self_update.py` differs from
    daedalus's by 42 diff lines.
  - **15.3.1.2** `publish.py`, the completion setup, the feed cache,
    the git fetch with protocol allow-list, the archive extraction,
    atomic writes, and the lock all exist in both projects, and they
    are already drifting apart (daedalus plan item 33.4.1).
  - **15.3.1.3** Proposal: a small shared package that all three tools
    depend on. Start with `self_update`, completion, and `publish`.
- **15.3.2** `cli.py` is 1302 lines and mixes the parser, install and
  update logic, protected-file prompts, completion setup for bash and
  PowerShell, table rendering, and the `source` verbs. Split it the way
  daedalus did: `cli.py` (parser and dispatch), `install.py`,
  `completion.py` (or the shared package), and `render.py`.

### 15.4 Third-party libraries

- **15.4.1** Use `platformdirs` (from the tox-dev organization, widely
  used, pure Python): `user_config_dir("phronesis")` for
  `sources.json` and `installed.json`, and `user_cache_dir` (Local, not
  Roaming, on Windows) for the cache. Keep `PHRONESIS_CONFIG` as the
  override, and read the old location once so existing installs
  migrate.
- **15.4.2** Use `filelock`, which daedalus already depends on, in
  place of `state.locked`.
- **15.4.3** Keep `pyyaml` and `argcomplete`. A small runtime
  dependency list is a feature for a tool installed with
  `uv tool install`.

### 15.5 Consistency with daedalus and fiona-assistant

- **15.5.1** daedalus plan item 33.6 compares the three tools'
  confirmation defaults, prompt flags, self-update, data folders, and
  local-git opt-in.
- **15.5.2** One convention for all three: `-y`/`--yes` answers yes;
  remote content defaults to **No**; `phronesis self update` and
  `phronesis self completion` act on the tool itself. Keep `--update`
  and `--init` as hidden aliases for one minor release. A
  `self update` verb also ends the near-collision between
  `phronesis --update` (the tool) and `phronesis update` (the skills).

## 16. Follow-up: skill dependencies

Requested by the owner on 2026-12-06. Its own change, released as
0.23.0. SPEC section 16 is the behavior; this section is the why and
the order of work.

Status (2026-12-06): implemented in 0.23.0 and committed in `801d98e`
(`src/phronesis/dependencies.py`, `test/test_dependencies.py`). The
owner accepted that a multi-harness install is not undone when a later
harness is refused (SPEC item 16.5.7). The lint failures of the
`review_*.md` files were resolved by moving them to `reviews/`. Open:
the `--json` row schemas for `catalog`, `search`, and `list`, the tag,
and the release.

- **16.1** Problem: some skills only work well alongside another one.
  `specification-writer` tells the agent to "always apply
  sectionize-markdown conventions" and links to
  `../sectionize-markdown/SKILL.md`, but `phronesis install
  specification-writer` installs only that one skill, so the link is
  dead on a fresh machine.
- **16.2** Goal: a skill declares the skills it needs. Installing it
  plans those skills too, in the same harness and scope, and in the
  same draft and confirmation.
  - **16.2.1** `phronesis install specification-writer` drafts
    `sectionize-markdown` first, then `specification-writer`. Both lines
    are confirmed with one answer.
- **16.3** Decisions:
  - **16.3.1** Dependencies are declared in the skill's own `SKILL.md`
    front matter, under the key `dependencies`, and not in the feed.
    Like the version (SPEC item 14.2), they travel with the skill and
    cannot go stale in a feed. The cost is that archive and git skills
    reveal their dependencies only after they are fetched, which the
    planner already does before drafting.
  - **16.3.2** Each dependency is a requirement string in the style of
    pip's `requirements.txt`: an id, then an optional comma-separated
    list of version specifiers, for example
    `builtin.sectionize-markdown>=1.0.0` or
    `builtin.memory>=1.0.0,<2.0.0`. With no specifier, any version
    satisfies it, and the planner installs the latest version the
    source offers.
  - **16.3.3** A dependency names a skill by its full id
    (`<group>.<name>`), not by a bare name. An id is unique across
    feeds, and a bare name could silently resolve to a different skill
    as sources are added (SPEC item 14.4).
  - **16.3.4** Operators: `==`, `!=`, `>=`, `<=`, `>`, `<`, and `~=`
    (compatible release, as in PEP 440). Versions are `x.y.z`, as in
    SPEC item 4.3. phronesis compares them as integer tuples, so no new
    runtime dependency is needed (skills plan item 15.4.3 keeps the
    list short). `packaging` was considered and rejected for that
    reason.
  - **16.3.5** A source offers one live version per skill (SPEC item
    14.2), not a version history. So "the latest version that
    satisfies" means either that live version or the version already
    installed, whichever satisfies the constraint (SPEC item 16.4).
    When neither does, the whole install is refused and nothing is
    written.
  - **16.3.6** Dependencies install before the skills that need them,
    in dependency order. A cycle is refused. Two skills that need the
    same dependency get one plan line, and that line must satisfy both
    constraints.
  - **16.3.7** `--no-deps` on `install` and `update` skips dependency
    resolution, like `pip install --no-deps`.
  - **16.3.8** `uninstall` never removes dependencies. It warns when an
    installed skill still needs the one being removed, and removes it
    anyway, as asked.
  - **16.3.9** `update` re-reads each updated skill's dependencies, so
    a new version that adds one installs it too. It holds back an
    update that would break another installed skill's constraint, and
    says why.
  - **16.3.10** The state entry records the `dependencies` list it was
    installed with, so `uninstall` and `update` can check constraints
    without parsing installed files. The schema number stays 2, because
    the key is optional.
  - **16.3.11** A skill may have any number of dependencies, one list
    element each, and every one is resolved (transitively).
  - **16.3.12** Dependencies are visible before anything installs.
    Every table (`catalog`, `search`, `show`, `list`) prints a
    `requires:` line under the description of a skill that has
    dependencies, and `--json` rows carry a `dependencies` list. `show`
    also names everything the install would add. Git and archive
    entries that are not cached show `requires: -`, like their `-`
    version cell, because reading them would cost a fetch (SPEC items
    3.3.6, 3.3.7, 3.6).
- **16.4** First use: `specification-writer` 1.2.0 declares
  `dependencies: ["builtin.sectionize-markdown>=1.0.0"]`.
- **16.5** Order of work: SPEC (section 16, and items 3.3.6, 3.3.7,
  3.6, 3.8, 4.9, 15.12,
  6.2, 6.6, 7.1, 7.10, 8.2, 9.3), then failing tests, then code, then
  `skill/specification-writer/SKILL.md`, then the JSON schemas, README,
  CHANGELOG, and the 0.23.0 version bump.
  - **16.5.1** The tests go in `test/test_dependencies.py`: requirement
    parsing, version matching, planning (order, diamond, cycle,
    missing, unsatisfiable, already satisfied, update needed),
    `--no-deps`, the uninstall warning, the update hold-back, the
    `requires:` line and `--json` field in every table, and the
    autotest check.
  - **16.5.2** The code goes in a new `src/phronesis/dependencies.py`
    (parsing, matching, planning), wired into `cli.py`'s install and
    update planners. This follows skills plan item 15.3.2, which says
    not to grow `cli.py`.
- **16.6** Done when:
  - **16.6.1** `uv run python autotest.py` passes.
  - **16.6.2** On a clean `PHRONESIS_CONFIG`, `phronesis install
    specification-writer -f` installs `sectionize-markdown` and then
    `specification-writer`.
  - **16.6.3** `phronesis install specification-writer --no-deps -f`
    installs one skill.
  - **16.6.4** `phronesis uninstall sectionize-markdown` prints the
    `warning: specification-writer requires
    builtin.sectionize-markdown>=1.0.0` warning (SPEC item 16.7).
  - **16.6.5** `phronesis catalog`, `phronesis show
    specification-writer`, and `phronesis list` show
    `requires: builtin.sectionize-markdown>=1.0.0`. A test skill with
    two dependencies shows both and installs both.

## 17. Follow-up: code-architect and code-developer skills

Requested by the owner on 2026-12-06. Two new bundled skills split
feature work between a planner who owns the commit and a developer
who executes the plan. Ships in 0.23.0, beside skill dependencies
(section 16), which the architect uses.

### 17.1 The workflow

- **17.1.1** Two roles, two files at the project root:
  - **17.1.1.1** `specification.md`: what the project or feature does,
    written and kept by the architect through the
    specification-writer skill. It stays after the work is done.
  - **17.1.1.2** `implementation-spec.md`: how to build it, a
    checklist of tasks for the developer. It exists only while work
    is in progress, and its remaining tasks are the progress record.
- **17.1.2** The loop:
  1. The architect plans: it updates `specification.md` and writes
     or extends `implementation-spec.md`.
  2. The developer executes: it implements the open tasks in order
     and checks each box when that task is done.
  3. The architect reviews every checked task. It removes each
     accepted task from `implementation-spec.md`, and unchecks each
     rejected one with a review note.
  4. The architect commits the accepted work, then the loop repeats
     until no task remains.
- **17.1.3** Only the architect commits. The developer never runs
  `git commit`, `git push`, or anything that writes history.
- **17.1.4** One commit per accepted review. It holds the accepted code
  and tests, the `specification.md` changes, and the edited
  `implementation-spec.md`. When the last task is accepted, the commit
  deletes `implementation-spec.md` instead. The plan is never
  committed alone, so history never shows a plan without its code.

### 17.2 The implementation-spec.md format

The format is defined once, in code-architect, and quoted in
code-developer, so each skill is self-contained (CONTRIBUTING skill
contract).

- **17.2.1** Front matter: `name: implementation-spec`, `version`,
  `description` (the feature in one line), `specification` (the
  `specification.md` items it implements), and `updated`.
- **17.2.2** Body, sectionized (sectionize-markdown):
  - **17.2.2.1** `## 1. Goal`: one paragraph, citing specification
    items.
  - **17.2.2.2** `## 2. Decisions`: the strategy the developer must not
    re-decide, such as module layout, libraries, data shapes, and
    error handling.
  - **17.2.2.3** `## 3. Tasks`: each task is one checkbox list item,
    `- [ ] **3.N** <imperative title>`, with these sub-items:
    - **17.2.2.3.1** `files:` the paths to create or change.
    - **17.2.2.3.2** `spec:` the specification items the task
      satisfies.
    - **17.2.2.3.3** `steps:` the concrete steps, tests first.
    - **17.2.2.3.4** `done when:` checks the architect can run, such as
      tests or commands.
    - **17.2.2.3.5** `depends on:` earlier task ids, when any.
  - **17.2.2.4** `## 4. Questions`: the developer adds a question here
    instead of guessing, and the architect answers it by changing the
    plan.
- **17.2.3** Tasks are small enough to review in one sitting and are
  ordered so that each one leaves the tests passing.
- **17.2.4** Task ids are never renumbered. An accepted task disappears
  and the others keep their ids, so citations in notes and commit
  messages stay valid.

### 17.3 code-architect

- **17.3.1** Front matter: category `development`, and
  `dependencies: ["builtin.specification-writer>=2.0.0"]`.
- **17.3.2** Triggers: a feature request, a new project, or a review
  of developer work.
- **17.3.3** Plan:
  - **17.3.3.1** Read the codebase and the existing
    `specification.md`.
  - **17.3.3.2** Ask the user only what changes the design.
  - **17.3.3.3** Update `specification.md` (behavior, not
    implementation).
  - **17.3.3.4** Write `implementation-spec.md` in the item 17.2
    format. When the file already exists, append new tasks with the
    next free ids and leave the open ones alone.
  - **17.3.3.5** Do not write production code.
- **17.3.4** Review, for each checked task:
  - **17.3.4.1** Read the diff, run its `done when` checks and the
    project's full test gate, and compare the result with the
    specification.
  - **17.3.4.2** Accepted: delete the task item.
  - **17.3.4.3** Rejected: uncheck it and add a sub-item
    `review: <what is wrong, what done looks like>`.
  - **17.3.4.4** Unchecked tasks are not reviewed.
- **17.3.5** Commit, after the review:
  - **17.3.5.1** When at least one task was accepted and the gate
    passes, make the single commit of item 17.1.4.
  - **17.3.5.2** The message names the accepted task ids and their
    specification items, and follows the project's commit convention.
  - **17.3.5.3** When accepted and rejected changes share files and
    cannot be staged apart, do not commit. Send the rejected tasks back
    first.
  - **17.3.5.4** Never commit with a failing gate.
- **17.3.6** Done: when no task remains, the commit of item 17.1.4
  deletes `implementation-spec.md`.

### 17.4 code-developer

- **17.4.1** Front matter: category `development`, no dependencies.
  It reads whatever language skill the project uses, such as
  python-tdd, but does not require one.
- **17.4.2** Trigger: an `implementation-spec.md` exists at the project
  root, or the user asks to implement the plan.
- **17.4.3** Start by reading `implementation-spec.md` and the
  `specification.md` items it cites. When either file is missing, stop
  and say so; do not invent a plan.
- **17.4.4** Work through the open tasks (unchecked, including rejected
  ones that carry a `review:` note) in order, respecting `depends on`.
  - **17.4.4.1** For each task, follow its steps with tests first and
    run its `done when` checks.
  - **17.4.4.2** Then check the box (`- [x]`). Checking it is the
    progress report, so check each task as it is finished, not all at
    the end.
  - **17.4.4.3** A task that cannot be done as written stays
    unchecked, with a question in section 4.
- **17.4.5** It may only touch the files a task names, plus the
  checkboxes and the section 4 questions of `implementation-spec.md`.
  It never edits `specification.md`, the `## 2. Decisions` section, or
  task text.
- **17.4.6** It never commits, pushes, amends, rebases, or stashes. It
  leaves the changes in the working tree for the architect.
- **17.4.7** It stops after the last open task and reports which task
  ids it checked and which it left open, with the reason for each.

### 17.5 specification-writer 2.0.0

- **17.5.1** The file it writes is `specification.md` at the project
  root, not `SPEC.md`. The skill text, its description, its template
  heading, and its checklists all say `specification.md`. It is a
  major version, because the output file changes.
- **17.5.2** Existing projects: when the root holds `SPEC.md` and no
  `specification.md`, ask the user before renaming it (`git mv SPEC.md
  specification.md`, then fix the links to it). Never keep both
  files.
- **17.5.3** The description, `skill/builtin.json` row, and README row
  change to match.

### 17.6 Order of work and done when

- **17.6.1** Add `skill/code-architect/` and `skill/code-developer/`:
  - `SKILL.md`, sectionized, with front matter per SPEC item 4.2 and
    the dependencies of items 17.3.1 and 17.4.1.
  - `MEMORIES.md` from the memory template.
  - The feed rows (`files` pattern `*.md` with `MEMORIES.md`
    protected), the README rows, and a CHANGELOG 0.23.0 entry.
- **17.6.2** Bump specification-writer to 2.0.0 per item 17.5.
- **17.6.3** `uv run python autotest.py` passes. The builtin feed
  check, the version-row gate (SPEC item 9.3.1), and the bundled
  dependency check (SPEC item 16.10) cover the new rows.
- **17.6.4** On a clean `PHRONESIS_CONFIG`, `phronesis install
  code-architect -f` installs sectionize-markdown,
  specification-writer, and code-architect, in that order.
- **17.6.5** This repository keeps its own `SPEC.md`: renaming it is a
  separate decision, and the owner is asked first (item 17.5.2).
