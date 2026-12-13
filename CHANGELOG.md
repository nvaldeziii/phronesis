---
name: phronesis-changelog
version: 0.29.0
description: Release history for phronesis.
title: phronesis changelog
---

# Changelog

All notable changes to phronesis. The SPEC describes current behavior
only; this file holds the history (audit item 5.2.2).

## 0.29.0

### Added

- A progress line on stderr while sources are read and skills are
  fetched: `reading sources [####----] 1/2 name`, then `fetching skills
  [...]`. It is drawn only when stderr is a terminal, at most 10 times a
  second, with no ANSI codes, and erased when the phase ends; warnings
  start on a clean line. `catalog`, `search`, `show`, `install`,
  `update`, `list`, `outdated`, `import`, and `source update` take
  `--no-progress` to turn it off (SPEC item 3.13).

### Changed

- One git clone per URL and ref per run: `phronesis update` no longer
  clones the same checkout again for a second skill, harness, or scope
  (SPEC item 15.16). A draft-only run with 14 skills in 3 harnesses ran
  34 clones in 17.5 seconds before.

## 0.28.1

### Changed

- Tables: the indented detail lines under a row (the description, and
  the install lines of `list`) are gray (`ESC[90m`) when colors are on,
  so the rows stand out (SPEC item 3.3.5).

## 0.28.0

### Removed

- Bundled skills `code-architect` and `code-developer`. They live in
  the phronesis source as `phronesis.code-architect` 1.1.0 and
  `phronesis.code-developer` 1.2.0 (`phronesis.code-reviewer` 0.3.0 is
  there too). All three depend on `phronesis.test-driven-development`,
  `phronesis.python-developer` and `phronesis.rust-developer`, and load
  only the language skill the project uses. A bundled skill cannot
  depend on a source skill (SPEC 16.10), so they had to leave the wheel.

### Changed

- `MOVED_IDS`: `builtin.code-architect` and `builtin.code-developer`
  move to their `phronesis.` ids on the next run, as `builtin.fiona` did.

## 0.27.0

### Removed

- Removed: bundled skill python-tdd; use phronesis.python-developer
  (requires phronesis.test-driven-development) from the phronesis
  source. Existing installs: `phronesis uninstall python-tdd`, then
  `phronesis install phronesis.python-developer`.

### Changed

- `code-developer` 1.0.1: its example language skills are
  python-developer and rust-developer.
- Tests use `specification-writer` as their sample bundled skill.

## 0.26.0

### Changed

- The `fiona` skill left the wheel. It now lives in the
  fiona-assistant repository, beside the CLI it describes, and the
  phronesis-skills feed lists it as `phronesis.fiona`. An installed
  `builtin.fiona` migrates to `phronesis.fiona` with source
  `phronesis` on the next run, and `builtin.fiona` typed to
  `install` resolves to the new id with a note. `phronesis update`
  then tracks the new source; this needs network access, as any git
  source does. The installed files are not touched by the migration.
- The README links to the bundled skills point at the `main` branch.
- The 0.20 migration entries are removed from `RETIRED_REFS`,
  `RETIRED_SOURCES`, and `MOVED_IDS` (SPEC item 14.12.0); the mechanism
  stays. A machine that has not run phronesis since before 0.20.0 is
  repaired with `phronesis source remove <old name>` followed by
  `phronesis install phronesis.linux-server-hardening`.

## 0.25.0

### Changed

- The table columns of `catalog`, `search`, `show`, and `list`
  (from the 2026-12-06 table-columns UX review): the `skill` and
  `source` columns are gone - the id's group is the source name,
  so `builtin.python-tdd` already names the skill and its origin,
  and the skill-name part of the id cell is green when colors are
  on. Dependencies moved from a wrapped `requires:` line into a
  `requires` column of dependency names (`specification-writer`),
  sized to the width left after the other columns, wrapping under
  the row when long; the full, pinned requirement strings stay in
  `show` (which keeps its `requires:` line) and the `--json` rows.
  A `source` column appears only when a row's source differs from
  its id's group, so `untracked`, `unknown`, and `mixed` rows keep
  their marker. No row line carries trailing spaces anymore.
- Feeds must serve ids under their own name: `<source>.<name>` is
  now enforced at feed validation (SPEC item 14.2.1); an id from
  another group is refused and the entry skipped.
- `list` rows whose installs disagree about the id (a tracked
  `builtin.memory` beside an untracked `memory`) show the bare
  skill name instead of `mixed`: the row must name its skill.

## 0.24.0

### Fixed

- The update hold-back now covers the dependencies a run plans, not
  only the entries named on the command line: a planned dependency
  version that would break another installed skill's recorded
  requirement is held back, and an entry whose own requirement a
  hold-back leaves unsatisfied is held back with it, repeatedly until
  the plan is stable (SPEC items 16.8.2.1, 16.8.2.2; found in the
  2026-12-06 code review of the 0.23.0 dependency feature).

### Added

- After `install` or `update` writes, each recorded requirement the
  run left unsatisfied prints `warning: <name> requires
  <requirement>` to stderr; the exit code does not change (SPEC item
  16.11). This covers a dependency that breaks another installed
  skill's pin, and a `--no-deps` install or update that skips a needed
  dependency.

### Skills

- `code-architect` 1.0.1: item 4.5 no longer reads as rejecting the
  developer's own `implementation-spec.md` progress edits (checked
  boxes and section 4 questions); they are the progress record, not
  the work.

## 0.23.0

### Added

- `code-architect` 1.0.0 and `code-developer` 1.0.0, two bundled skills that
  split feature work: the architect plans in `specification.md` and
  `implementation-spec.md`, reviews, and makes the only commit; the
  developer executes the tasks, checks each box, and never commits.
  `code-architect` depends on `builtin.specification-writer>=2.0.0`.
- `show <skill>` prints the installed state after the table: one
  `installed: <version> (<harness>, <scope>)` line per matching state
  entry, with `- update available` after it when the version differs, or
  `installed: no` (SPEC item 3.6.1). `outdated [skill]` takes an optional
  name or id and shows only that skill's installs; an unknown word exits 2
  with close matches and fetches nothing (SPEC item 15.9.1). A test keeps
  python-tdd's worked example 6.1 consistent with rule 1.1.1 (SPEC item
  9.3.2).
- Skill dependencies. A `SKILL.md` may declare `dependencies:
  ["builtin.sectionize-markdown>=1.0.0", ...]`, any number of requirement
  strings `<group>.<name>[<op>x.y.z[,<op>x.y.z...]]` with `==`, `!=`, `>=`,
  `<=`, `>`, `<`, and `~=` (SPEC section 16, skills plan section 16).
  `install` and `update` plan them first, in the same harness and scope,
  in one draft and one prompt, each line ending in `(required by <name>)`.
  A cycle, a missing id, or an unsatisfiable version refuses the whole run
  with exit 2 and writes nothing. `--no-deps` on `install` and `update`
  skips the resolution.
- `uninstall` warns `warning: <other> requires <requirement>` when another
  installed skill needs the one being removed, and removes it as asked.
  `update` holds back an entry whose new version would break another
  installed skill's requirement. `import` warns about unmet requirements and
  does not resolve them.
- The state file records each entry's `dependencies` (schema stays 2).
- Every table (`catalog`, `search`, `show`, `list`) prints a
  `requires:` line under a skill that has dependencies, `show` adds `also
  installs: ...`, and the `--json` rows carry `dependencies` (SPEC items
  3.3.6, 3.3.7, 3.6, 15.12).
- `autotest.py`'s `builtin_feed` check validates the bundled dependencies.
- `autotest.py`'s `builtin_feed` check fails when the Version column of the
  README skills table, or a README or SPEC sample row naming a bundled
  skill, differs from that skill's front matter version (SPEC item 9.3.1).

### Changed

- Breaking: `specification-writer` 2.0.0 writes `specification.md` at the
  project root instead of `SPEC.md`. For a project that has `SPEC.md`, the
  skill asks before renaming it.
- `specification-writer` 1.2.0 declares `builtin.sectionize-markdown>=1.0.0`,
  so its link to that skill is no longer dead on a fresh machine.
- `python-tdd` 2.0.0 (shipped in commit 05ced0c without a note): the skill
  is sectionized, with a stricter red/green loop and uv/ruff/mypy defaults.
  Installed copies update with `phronesis update`.
- `fiona` 2.3.0 (commit 8d5758a): commands for fiona-assistant 2.0.0.
- `python-tdd` 2.1.0 (review of 2.0.0, `reviews/`): the red rule allows the
  `ModuleNotFoundError`, `ImportError`, or `AttributeError` of a module,
  function, or method that does not exist yet (items 1.1.1, 6.1); section 5
  adds `pytest-cov` to the dev tools and item 2.10.1 says to add it when
  `--cov` is refused; item 0.1.2 uses a neutral import example; the
  description adds property-based testing (hypothesis) and coverage so
  `phronesis search` finds the skill by those words; it declares
  `builtin.sectionize-markdown>=1.0.0`.
- `memory` 1.1.0 and its `MEMORIES.md` template are project-neutral: they
  point to the project's or harness's own memory file, keep the change
  record in the file's own `version` and `updated`, and no longer mention
  `wiki/log.md` or `fiona-assistant git save`. `memory` declares
  `builtin.sectionize-markdown>=1.0.0`, as does `python-tdd`.
  `sectionize-markdown` 1.2.1 and `specification-writer` get the
  regenerated template. `fiona` keeps its wiki wording. `MEMORIES.md` is
  protected on install, so an existing install keeps its old copy.
- SPEC items 1.5, 6.4, 7.2 and the state sample cite python-tdd item 0.2
  and use the made-up skill `parser` in message examples, so they cannot
  go stale.
- `test_long_descriptions_wrap_indented` pins the wrap width; the suite
  passes at any terminal width. Tests that install `python-tdd` or `memory`
  pass `--no-deps`.

## 0.22.0

### Added

- `phronesis --update [--dry-run]` upgrades phronesis itself with the tool
  that installed it: `uv tool upgrade phronesis`, `pipx upgrade phronesis`,
  or `pipx install --force <url>` for a pipx Git install. A checkout prints
  the `git pull` hint; a pip install prints the command (exit 3). It prints
  the old and new version and that installed skills are not updated
  (SPEC item 3.12, skills plan section 14).
- On Windows the upgrade runs in the same terminal; a uv TLS
  `invalid peer certificate` failure is retried once with
  `--system-certs`, and uv's failure to replace the running
  `phronesis.exe` (os error 32) after the package was upgraded counts as a
  success with a note (SPEC items 3.12.7, 3.12.8). Same design as daedalus
  0.39.11.

### Changed

- `--update` with no skill word is no longer a retired flag form; `<skill>
  --update` still exits 2 (SPEC item 3.2). `--dry-run` alone names both
  `--init` and `--update` in its usage error.

## 0.21.0

### Added

- `phronesis --init` registers tab completion in Windows PowerShell:
  the managed block runs `register-python-argcomplete.exe --shell
  powershell`, and the target is `$PROFILE` as PowerShell reports it
  (SPEC items 13.11 to 13.13, 13.15). `--profile <path>` overrides the
  target on Windows, the counterpart of `--bashrc` (SPEC item 13.16).
- On Windows, a `Restricted` execution policy prints the
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` hint; the policy
  is never changed (SPEC item 13.14).

### Changed

- On Windows `--init` no longer prints that completion is unavailable;
  it writes the PowerShell block (SPEC item 13.8). Linux and macOS
  behavior is unchanged.

## 0.20.0

### Added

- The phronesis-skills repository is the default `phronesis` source. A
  new home registers `builtin` and `phronesis`; the default installs
  nothing by itself (SPEC items 14.1.1, 14.1.3).
- Git installs take `subdir`, the skill folder inside the repository,
  so one repository can hold several skills (SPEC item 14.2.2.3.1). An
  archive `subdir` must now be a safe relative path: `..`, absolute
  paths, and backslashes are refused.
- The source names `builtin` and `phronesis` are reserved for their
  refs (SPEC item 14.6).

### Changed

- `linux-server-hardening` is now `phronesis.linux-server-hardening`.
  The old source row and the installed rows are migrated to
  `phronesis` automatically, and the old id still resolves with a note
  (SPEC item 14.12). Re-export lock files after the upgrade.
- `source edit` names both default sources when it bootstraps the file,
  and no longer rewrites a file that already holds the default rows
  (SPEC item 14.8).

## 0.19.0

### Changed

- uv is the recommended install and development tool (uv plan for
  phronesis, phases 1 to 4). `uv tool install phronesis` replaces
  `pipx install`; `uv sync` creates the locked dev environment in
  `.venv` from `uv.lock` (SPEC 1.3, 10.5).
- The development dependencies are the `dev` dependency group, and the
  daedalus linter moved there from the runtime dependencies (SPEC 10.6).
  Installing phronesis no longer installs `daedalus`, its linter stack,
  or the uv wheel that daedalus-tools declares. Anyone who used
  `pip install phronesis` to get the `daedalus` command installs
  `daedalus-tools` themselves. This is breaking for that use.
- `requirements.txt` is generated from the `dev` group with `uv export`
  and kept for one release (SPEC 9.5).
- Both CI workflows install uv at a pinned version and run
  `uv sync --locked` and `uv run python autotest.py` (SPEC 9.8).
- `publish.py` builds with `uv build`. A missing uv or twine is refused
  with the `uv sync` hint and never installed (SPEC 12.2, 12.4).

## 0.18.0

### Changed

- The lint checks of `autotest.py` (`python_syntax`, `pycodestyle`,
  `shellcheck`, `markdown`) are one `linter` check: `daedalus linter all`
  over the whole repository, through the imported `daedalus.linter` API.
  The daedalus linter is a dependency from PyPI, `daedalus-tools>=0.29.0,<1`
  (SPEC 9.6, 9.7).
- `publish.py` refuses a direct-reference dependency (`name @ url`) with
  exit 10 before building: PyPI rejects such an upload with
  `400 Bad Request` (SPEC 12.2).
- `daedalus-lint.json` allows repeated changelog headings (md024
  `siblings_only`).

## Unreleased

### Added

- The `chatgpt` harness (Codex, `~/.codex/skills`, detected from
  `~/.codex`), so `--harness chatgpt` and a bare install reach it.
- The `hermes` harness (Hermes Agent, `~/.hermes/skills`, detected from
  `~/.hermes`), so `--harness hermes` and a bare install reach it.
- The `gemini` harness (Gemini CLI, `~/.gemini/skills`) and the
  `antigravity` harness (`~/.gemini/config/skills`, project
  `.agents/skills`).
- The `copilot` harness (GitHub Copilot, `~/.copilot/skills`, project
  `.github/skills`).

### Changed

- A bare `install` (no `--harness`) targets every harness detected on
  the machine, not only the first one; `vibe` when none is detected.
- `list` shows one row per skill. Each install is a line under it with
  its harness and version (`claude-code 1.1.0 <path>`); a column that
  differs across installs reads `mixed`. `list --json` still lists one
  entry per install. A path too long for the terminal keeps its end
  and gets a leading `...`.

## 0.17.0

Fixes and implementations from `audit.md`, which reviewed 0.16.0.

### Changed

- Installs and updates are staged: the new tree is built beside the
  target and renamed into place, so a failed run leaves the old tree
  intact and no file a new version dropped survives (audit 2.2).
- The state file and `sources.json` are written atomically under an
  exclusive lock (`installed.lock`); each installed skill is recorded
  as soon as it lands (audit 2.2.3, 2.3). The state file is schema 2.
- A bare name that two sources share is an error that lists every
  candidate; the id or `--source` picks one (audit 3.3). `catalog`
  lists every source's entries rather than hiding collisions.
- A name holds one id per harness and scope; `update` resolves each
  installation by its recorded id (audit 2.4).
- The bundle is no longer scanned at import; `registry.load_skills()`
  scans on demand, so a bad bundled file cannot break every command
  (audit 2.5).
- Git URLs must be https. `file://` and local paths need
  `PHRONESIS_ALLOW_LOCAL_GIT=1`; `ssh`, `git@`, `http`, and refs that
  start with `-` are refused (audit 3.2).
- Downloads time out after 20 seconds and are capped at 200 MB;
  archives are capped at 10,000 members and 500 MB extracted (audit 2.6).
- The default harness is the first one detected on the machine, else
  `vibe` (audit 4.1.5).
- Python 3.11.4 or newer is required (audit 4.3.2).

### Added

- A feed cache with a 24-hour TTL, `--offline`, and `source update`
  (audit 2.1).
- Blob-less git clones and a checkout cache reused while fresh (2.1.4).
- Per-file hashes and a `content_sha256` for each install, the
  resolved git commit, `verify` (exit 1 on a modified or missing
  install), and local-edit warnings before an overwrite (audit 3.1,
  3.4).
- `export` and `import` for lock files (audit 4.4.4), `outdated`
  (4.4.2), `source list`, `source remove` (4.4.1), and `--json` on the
  listing verbs (4.4.3).
- `-y` / `--yes`: confirm the plan, but fail on any protected-file
  conflict instead of choosing (audit 4.4.5).
- The `claude-code` harness and `--harness all` (audit 4.1).
- JSON Schemas for the feed, `sources.json`, the state file, and the
  lock file, under `schemas/` (audit 5.2.4).
- Per-module coverage floors: 90 percent for `cli.py` and `sources.py`
  (audit 5.2.5).
- A GitHub Actions workflow that runs `autotest.py` on Linux, macOS,
  and Windows with Python 3.11 to 3.13 (audit 4.2.5).

### Fixed

- Ctrl-C or a crash partway through an update no longer leaves a
  half-updated skill (audit 2.2.2).
- Download timeouts were defined but unused; they are now applied
  (audit 2.6.1).
- The Windows editor fallback is `notepad`, not `vi` (audit 4.3.3).

## 0.16.0

- The `protected` tag of a feed replaces the hardcoded `MEMORIES.md` rule.

## 0.15.0

- A mandatory `files` whitelist per feed entry (SPEC 14.2.1).

## 0.14.0

- The `phronesis_feed.json` convention, bare-repository refs, and
  roller-tag ref defaults.

## 0.13.0

- `linux-server-hardening` moves to its own source repository.

## 0.12.0

- Source pipeline live-run fixes: `.git` stays out, and `update`
  respects current versions.

## 0.11.0

- Sources: `source add` and the uniform feed pipeline; the builtin
  bundle becomes the `builtin` source.
