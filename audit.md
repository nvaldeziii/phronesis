# phronesis audit

<!-- toc-start: headings 2..6 -->

- [1. About this file](#1-about-this-file)
- [2. Scalability and robustness](#2-scalability-and-robustness)
- [3. Security and trust](#3-security-and-trust)
- [4. Distribution readiness](#4-distribution-readiness)
- [5. Spec document quality](#5-spec-document-quality)
- [6. Strengths to keep](#6-strengths-to-keep)
- [7. Suggested order of work](#7-suggested-order-of-work)
- [8. Status at 0.17.0](#8-status-at-0170)

<!-- toc-end -->

## 1. About this file

- **1.1** A review of [SPEC](./SPEC.md) at phronesis 0.16.0 (commit
  `4e16539`), checked against `src/phronesis/`; the diagrams are in
  [structure](./structure.md).
- **1.2** Every heading and list item has a stable id. Cite an item
  as `audit item 2.3`; new items take the next free number, and a
  finding that changes an entry becomes its `OVERRIDE:` child.
- **1.3** Each finding names its severity in the title: blocker,
  flaw, hardening, gap, or note.
- **1.4** Verdict: the core is well built, but it is not ready for
  public release yet.
  - **1.4.1** The spec-first workflow, the harness abstraction, the
    strict front-matter checks, and the protected-file model are
    solid; the 170 tests pass.
  - **1.4.2** Four things block a public release: every command
    re-fetches every source (item 2.1), installs are not atomic
    (item 2.2), nothing records what was installed (item 3.1), and
    only one harness exists (item 4.1).

## 2. Scalability and robustness

- **2.1** [code+spec] "Blocker: every command re-fetches every source"
  - **2.1.1** A git source is deleted and fully cloned again on
    every `search`, `show`, `install`, and `update`.
  - **2.1.2** HTTPS feeds are downloaded again each time, and
    `update` fully clones every installed git skill to read its
    version.
  - **2.1.3** The network cost per command grows with sources times
    installed skills, and nothing works offline.
  - **2.1.4** Fix: a feed cache with a TTL plus ETag or `git fetch`
    instead of a fresh clone; `git clone --depth 1
    --filter=blob:none`, or `git ls-remote` to resolve a ref without
    cloning.
  - **2.1.5** Fix: an explicit `phronesis source update` step (the
    apt and winget model) and an `--offline` flag; read-only verbs
    use the cache.
  - **2.1.6** Ref: SPEC items 14.1.2, 14.3; `sources.py`
    `_repo_ref_dir`, `feed_text`, `_fetch_git`; added 2026-11-27.
- **2.2** [code] "Blocker: updates merge into the old tree and are not atomic"
  - **2.2.1** `copy_skill` uses `copytree(dirs_exist_ok=True)`, so
    files that a new version removed or renamed stay behind and
    agents can still load them.
  - **2.2.2** A crash or Ctrl-C partway through leaves a
    half-updated skill.
  - **2.2.3** The state file is saved only after the whole loop, so
    after an interruption, installed skills can be missing from the
    state.
  - **2.2.4** Fix: build the result in a staging directory next to
    the target, carry the protected files over, then `os.replace`
    the old directory with the new one.
  - **2.2.5** Fix: save the state after each skill, through
    write-to-temp plus rename.
  - **2.2.6** Spec it as an invariant: the installed tree equals the
    materialized whitelist plus the kept protected files.
  - **2.2.7** Ref: SPEC items 6.1, 7.2; `cli.py` `copy_skill`,
    `install_skills`, `update_all`; added 2026-11-27.
- **2.3** [code] "Blocker: no locking and no atomic writes on shared files"
  - **2.3.1** `installed.json` and `sources.json` are written with
    plain `write_text`.
  - **2.3.2** Two concurrent runs (two terminals, or an agent and a
    person) can lose entries or leave a truncated file.
  - **2.3.3** Every archive download goes to the same fixed path,
    `cache/fetched.archive`, so parallel installs overwrite each
    other's download.
  - **2.3.4** Fix: a lock file on the config directory, atomic
    writes, and a unique temp name per download.
  - **2.3.5** Ref: SPEC section 8; `state.save`,
    `sources.add_source`, `sources._fetch_archive`; added
    2026-11-27.
- **2.4** [code+spec] "Flaw: the id namespace does not survive install"
  - **2.4.1** `acme.parser` and `foo.parser` both install to
    `<dir>/parser` and share one state key, so the second silently
    replaces the first.
  - **2.4.2** `update` looks a skill up by `name` inside the
    recorded source instead of by the recorded `id`; a feed that
    renames or regroups a skill can make update switch to a
    different skill.
  - **2.4.3** Fix: resolve updates by `id`, and either make `name`
    unique across all registered sources and refuse collisions at
    install, or key the state by `id`; the spec states the rule.
  - **2.4.4** Ref: SPEC items 3.3.3, 8.3, 14.4; `state.record`;
    `cli.update_all`; added 2026-11-27.
- **2.5** [code+spec] "Flaw: import-time registry scan"
  - **2.5.1** SPEC item 14.1 says phronesis never reads the
    packaged tree directly, yet `registry.SKILLS` still scans it at
    import and raises if any bundled skill is malformed.
  - **2.5.2** One bad file breaks every command, including
    `--version`; the spec contradicts itself here.
  - **2.5.3** Fix: remove `SKILLS` and SPEC items 4.4 to 4.6, and
    leave the bundle check to the autotest `builtin_feed` and
    `frontmatter` checks.
  - **2.5.4** Ref: SPEC items 4.4, 4.5, 14.1; `registry.py`
    `SKILLS = load_skills()`; added 2026-11-27.
- **2.6** [code] "Flaw: unused timeout and no size limits"
  - **2.6.1** `DOWNLOAD_TIMEOUT = 20` is defined but never used, and
    `urlretrieve` has no timeout, so a slow server hangs the CLI
    indefinitely.
  - **2.6.2** Archives have no size limit or file-count limit, so a
    zip bomb can fill the disk; git clones have no size limit either.
  - **2.6.3** Fix: `urlopen(timeout=DOWNLOAD_TIMEOUT)` with a byte
    cap, and caps on extracted size and member count.
  - **2.6.4** Ref: `sources.py` line 36 and both `urlretrieve`
    calls; added 2026-11-27.

## 3. Security and trust

- **3.1** [code+spec] "Blocker: no record of what was installed"
  - **3.1.1** SPEC item 14.9 says "ref pins git trees", but tags are
    mutable, and by design the default ref is the moving `latest` or
    `stable` tag or the default branch.
  - **3.1.2** The state file records a version string, not the
    commit or content hash that was installed.
  - **3.1.3** That means you cannot reproduce an install on a second
    machine, detect a re-pointed tag, or check whether installed
    files were tampered with.
  - **3.1.4** For an archive, the URL and its sha256 come from the
    same unsigned feed, so the hash only protects against a bad
    mirror, not against a compromised feed.
  - **3.1.5** Fix: record `resolved_commit` or `content_sha256` (a
    hash of the materialized tree) in each state entry; add
    `phronesis export` and `import` lockfiles and a `verify` verb.
  - **3.1.6** Fix: optionally sign feeds later (minisign or
    sigstore), and warn when a git entry has no pinned commit.
  - **3.1.7** Ref: SPEC items 8.2, 14.2.2.3, 14.9; added 2026-11-27.
- **3.2** [code] "Hardening: git URLs are not restricted"
  - **3.2.1** A source counts as a git ref if it ends in `.git`, and
    a git entry only needs a non-empty URL.
  - **3.2.2** That lets in `ssh://`, `file://`, local paths, and
    strings that begin with `-`, while the spec only describes
    `https://...git`.
  - **3.2.3** The URL and the ref go to `git clone` and `git
    checkout` with no `--` separator; no working exploit was found,
    but the code allows more than the spec does.
  - **3.2.4** Fix: allow only `https://` (plus `file://` behind an
    explicit flag), reject values that begin with `-`, and pass `--`
    before positional arguments.
  - **3.2.5** Fix: set `GIT_TERMINAL_PROMPT=0` and `-c
    protocol.allow=never -c protocol.https.allow=always`.
  - **3.2.6** Ref: `sources.py` `feed_text`, `_valid_entry`,
    `_git_run`, `_repo_ref_dir`; added 2026-11-27.
- **3.3** [spec] "Flaw: shadowing across sources"
  - **3.3.1** A bare name resolves to the first registered source
    that has it.
  - **3.3.2** When a new external source adds a name that a later
    source already uses, a bare `install` or a reinstall quietly
    switches origin; this is the dependency-confusion pattern from
    package managers.
  - **3.3.3** Fix: when a bare name appears in more than one source,
    require an id or `--source`, and show every candidate.
  - **3.3.4** Ref: SPEC item 14.4; `sources.resolve`; added
    2026-11-27.
- **3.4** [spec] "Note: unprotected local edits are overwritten silently"
  - **3.4.1** Only files marked `protected` trigger a prompt;
    anything else a user changed in an installed skill is
    overwritten on update without warning.
  - **3.4.2** Fix: with the per-file hashes of item 3.1, detect
    files modified since install and show them in the draft.
  - **3.4.3** Ref: SPEC item 6.8; added 2026-11-27.

## 4. Distribution readiness

- **4.1** [code+spec] "Blocker: only one harness, and the interface only knows paths"
  - **4.1.1** The only harness is Mistral Vibe, and it is the
    default.
  - **4.1.2** Most potential users run Claude Code
    (`~/.claude/skills`), Codex, Cursor, Gemini CLI, or OpenCode.
  - **4.1.3** The `Harness` interface has only `global_dir` and
    `project_dir`, so a harness cannot declare a different
    front-matter layout, file naming, or a check that the agent is
    installed.
  - **4.1.4** Fix: add a `claude-code` harness first, and extend the
    interface with `detect()`, an optional `transform(skill)`, and an
    optional per-harness memory convention.
  - **4.1.5** Fix: auto-pick the default from what `detect()` finds,
    and allow `--harness all`.
  - **4.1.6** Ref: SPEC section 5; `harnesses.py`; added 2026-11-27.
- **4.2** [repo] "Blocker: the release pipeline has stalled"
  - **4.2.1** `pyproject.toml` says 0.16.0, but the newest tag is
    `v0.4.0` and `dist/` holds 0.4.0.
  - **4.2.2** SPEC item 12.9 calls for a tag on every release, so
    either the releases stopped or the spec is out of date.
  - **4.2.3** There is no CI config, no CHANGELOG, and the README
    links point to a self-hosted Gitea that outsiders may not reach.
  - **4.2.4** Whether the name `phronesis` is free on PyPI was not
    checked; check it before committing to the name.
  - **4.2.5** Fix: CI that runs `autotest.py` on Linux, macOS, and
    Windows with Python 3.11 to 3.13; PyPI trusted publishing; a
    CHANGELOG; a public mirror.
  - **4.2.6** Ref: SPEC section 12; `git tag`; `dist/`; added
    2026-11-27.
- **4.3** [code+spec] "Flaw: undeclared and fragile platform needs"
  - **4.3.1** `git` is a runtime requirement, but neither the spec
    nor the README says so.
  - **4.3.2** `tarfile.extractall(filter="data")` needs Python
    3.11.4 or newer, while the floor is 3.11.
  - **4.3.3** The fallback editor `vi` does not exist on Windows;
    Windows paths are specified for the config directory, but the
    code is not tested on Windows.
  - **4.3.4** Ref: SPEC items 1.5, 10.1, 14.8; added 2026-11-27.
- **4.4** [spec] "Gap: verbs that users of a package manager expect"
  - **4.4.1** `source list`, `source remove` (still planned), and
    `source update`.
  - **4.4.2** `outdated` (check for updates without installing) and
    `verify` or `doctor`.
  - **4.4.3** `--json` output on every listing, so scripts and
    agents can read results without parsing tables.
  - **4.4.4** `export` and `import` of the installed set (a
    lockfile) for setting up a new machine.
  - **4.4.5** A `--yes` or non-interactive mode where a
    protected-file prompt fails the run instead of silently choosing
    skip.
  - **4.4.6** A `schema` version in the state file, so later
    migrations do not rely on "since 0.11.0" guesswork.
  - **4.4.7** Ref: SPEC sections 3, 8, 14; added 2026-11-27.

## 5. Spec document quality

- **5.1** [spec] "Drift between the spec, the code, and itself"
  - **5.1.1** The section 14 heading says "planned - not
    implemented" and item 1.2 marks `source add` as planned; both
    shipped in 0.11.0.
  - **5.1.2** Items 3.4 and 3.1.1 and the CLI help say `search` and
    `catalog` cover "bundled (builtin)" skills, but the code lists
    every registered source.
  - **5.1.3** Item 6.8 depends on the `protected` tag, but the
    object form `{"pattern", "protected"}` is defined only in the
    README; the claim that the spec alone is enough to rebuild the
    tool fails here.
  - **5.1.4** Items 4.4 to 4.6 describe the import-time `SKILLS`
    scan and the `<category>` word that item 3.2 removed.
  - **5.1.5** The `state.py` docstring still refers to `phronesis
    --update`, a form removed in the package-manager refactor.
  - **5.1.6** Ref: SPEC items 1.2, 3.1.1, 3.4, 4.4 to 4.6, 6.8,
    14.2.1; `state.py`; added 2026-11-27.
- **5.2** [spec] "Structure and scope"
  - **5.2.1** Item 3.8.2 sits under 3.10, 3.1.2 comes before 3.1.1,
    and 7.9 comes before 7.8, which makes citations harder to
    follow.
  - **5.2.2** History is mixed into the rules ("since 0.11.0",
    "owner request 2026-11-20", "found at 0.1.0"); move it to a
    CHANGELOG or decision log and keep the spec to current behavior.
  - **5.2.3** Section 11 describes how the code was built, not how
    it behaves; it can move to CONTRIBUTING.
  - **5.2.4** Missing: JSON Schemas for the feed, `sources.json`,
    and `installed.json`; one table of all exit codes; failure and
    concurrency invariants.
  - **5.2.5** A 75 percent coverage floor (item 9.4) is low for a
    tool that runs `rmtree` on user directories; raise it to 90
    percent or more for `cli.py` and `sources.py`.
  - **5.2.6** Ref: SPEC sections 3, 7, 9, 11, 14; added 2026-11-27.

## 6. Strengths to keep

- **6.1** [code+spec] "Design choices worth keeping"
  - **6.1.1** The spec comes first, every rule has a citable number,
    and tests map to modules.
  - **6.1.2** Front matter is strict for anything that writes and
    lenient only for `list`, so phronesis never deletes a skill it
    cannot fully read.
  - **6.1.3** The uninstall guard checks `SKILL.md` and its `name`
    before running `rmtree`.
  - **6.1.4** The protected-file tag is declared by each feed
    instead of a hardcoded `MEMORIES.md` rule.
  - **6.1.5** Archives require sha256; zip extraction refuses
    absolute paths, `..`, and symlinks; tar uses the `data` filter;
    symlinks are skipped during copy.
  - **6.1.6** The `files` whitelist means a fetched repository's
    whole tree never lands in an agent's skill directory.
  - **6.1.7** Feeds carry no version, so publishers have nothing
    extra to update per release; a sound trade as long as the cache
    of item 2.1 keeps it cheap.
  - **6.1.8** Ref: SPEC items 4.8, 6.6, 6.8, 14.2; added 2026-11-27.

## 7. Suggested order of work

- **7.1** Spec cleanup: the section 14 heading, the search and
  catalog scope, the `protected` object form, dropping items 4.4 to
  4.6, and moving history to a CHANGELOG (section 5).
- **7.2** Staged atomic install, per-skill atomic state save, a lock
  file, download timeout and size caps (items 2.2, 2.3, 2.6).
- **7.3** A `claude-code` harness and `detect()` (item 4.1).
- **7.4** Feed cache with a TTL, `source update`, shallow clones,
  and `--offline` (item 2.1).
- **7.5** Record the commit and tree hash, resolve by id, error on
  ambiguous names, and restrict git URLs (items 2.4, 3.1 to 3.3).
- **7.6** CI matrix, tag and publish the current version, a
  CHANGELOG, and a public mirror (items 4.2, 4.3).
- **7.7** `outdated`, `--json`, `source list` and `remove`, and
  export and import (item 4.4).

## 8. Status at 0.17.0

Each finding, as resolved in the 0.17.0 change. Items marked open
need a decision or an outward action from the owner.

| Item | Status | Where |
| --- | --- | --- |
| 2.1 re-fetch on every command | Done: 24 h feed and checkout cache, `--offline`, `source update`, blob-less clones | SPEC 15.1, 15.2 |
| 2.2 non-atomic updates | Done: staged tree, rename swap, per-skill record | SPEC 15.7 |
| 2.3 no locking or atomic writes | Done: `installed.lock`, temp-and-rename writes, unique download names | SPEC 15.4, 15.6 |
| 2.4 id namespace | Done: one id per name and scope, update by recorded id | SPEC 15.10 |
| 2.5 import-time scan | Done: `load_skills()` on demand | SPEC 4.4 to 4.6 |
| 2.6 timeouts and caps | Done: 20 s timeout, byte and member caps | SPEC 15.4 |
| 3.1 no record of installs | Done: `files`, `content_sha256`, `resolved_commit`, `verify`, lock files | SPEC 15.8, 15.9, 15.11 |
| 3.1.6 signed feeds | Partly: git installs without a pinned ref now warn. Signing deferred by the owner's decision | `sources.fetch` |
| 3.2 git URLs | Done: https only, local behind an opt-in, `--` and prompts off | SPEC 15.5 |
| 3.3 shadowing | Done: a bare name shared by two sources is an error listing candidates | SPEC 14.4 |
| 3.4 silent overwrites | Done: local edits listed before an update | SPEC 15.9 |
| 4.1 one harness | Done: claude-code, `detect()`, `--harness all`, optional `transform()` and `memory_file()` hooks (both no-ops by default; no harness uses the memory hook yet) | SPEC 5.3, 5.6, 5.7 |
| 4.2 release pipeline | Partly: CHANGELOG added; CI prepared for Gitea (`.gitea/workflows/ci.yml`, first) and GitHub (`.github/workflows/ci.yml`), neither run yet. Local tag v0.17.0 on the release commit. Open: pushing, the GitHub mirror, and the PyPI upload (owner's decision: no upload yet) | CHANGELOG.md, workflows |
| 4.2.4 PyPI name | Checked: `phronesis` is already published on PyPI as 0.16.0 with this project's summary, so the name is this project's own. Confirm that the owner account is yours | none |
| 4.3 platform needs | Partly: git documented, Python 3.11.4 floor, `notepad` fallback. Open: Windows has not been tested | README, pyproject |
| 4.4 expected verbs | Done: `source list`, `remove`, `update`, `outdated`, `verify`, `export`, `import`, `--json`, `--yes`, schema version | SPEC 3.1, 15.12 to 15.14 |
| 5.1 spec drift | Done | SPEC 3.1.2, 4.4 to 4.6, 6.8, 14 heading, 14.5, 14.10 |
| 5.2.1 numbering | Done: items reordered | SPEC 3.1.1, 3.8.2, 7.8, 7.9 |
| 5.2.2 history in the spec | Done: history moved to CHANGELOG.md | CHANGELOG.md |
| 5.2.3 build notes in the spec | Done: moved to CONTRIBUTING.md | CONTRIBUTING.md |
| 5.2.4 missing schemas and tables | Done: four JSON Schemas, exit-code table, invariants | `schemas/`, SPEC 15.13 |
| 5.2.5 coverage floor | Done: 90 percent total, 90 percent for `cli.py` and `sources.py` | autotest.py, SPEC 15.15 |

Verified after the change: 246 tests pass, and `autotest.py` passes every
check, including the per-module coverage floors.
