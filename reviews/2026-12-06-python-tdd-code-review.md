---
name: phronesis-python-tdd-code-review
version: 1.0.0
description: Code review of python-tdd 2.0.0 (062ad20..05ced0c), with the
  outcome of each finding.
title: Code review of python-tdd 2.0.0
---

# Code review: phronesis python-tdd 2.0.0 (062ad20..05ced0c)

<!-- toc-start: headings 2..6 -->

- [1. Summary](#1-summary)
- [2. Scope and method](#2-scope-and-method)
  - [2.1 What was reviewed](#21-what-was-reviewed)
  - [2.2 Out of scope](#22-out-of-scope)
  - [2.3 Commands run and their results](#23-commands-run-and-their-results)
- [3. Findings](#3-findings)
  - [3.1 Medium](#31-medium)
  - [3.2 Low](#32-low)
  - [3.3 Nits](#33-nits)
- [4. Checked with no issue](#4-checked-with-no-issue)
- [5. Open questions](#5-open-questions)
- [6. Outcome (2026-12-06)](#6-outcome-2026-12-06)

<!-- toc-end -->

## 1. Summary

- **1.1** Verdict: **approve with changes**. The 2.0.0 rework of the
  python-tdd instruction package is internally consistent almost
  everywhere, its front matter, feed row, and README/SPEC rows agree
  exactly, the committed tree passes the full gate (368 tests, linter
  clean), and the harness copy under `~/.vibe/skills/python-tdd` is in
  sync. One contradiction inside the skill text (Medium) should be
  fixed before it misleads the agents that load the skill, and the
  release record (CHANGELOG, version rows) has gaps.
- **1.2** Counts by severity: **0 High, 1 Medium, 2 Low, 2 Nits**.
- **1.3** Basis: the committed range `062ad20..05ced0c` on `main`
  (2 commits, 7 files, ~370 insertions): `652c39d` (tests read the
  bundled python-tdd version from SKILL.md) and `05ced0c`
  (python-tdd 2.0.0, a stricter TDD loop and modern tooling). The
  changed files are `skill/python-tdd/SKILL.md` (the rework itself),
  `skill/builtin.json`, `README.md`, `SPEC.md` (version rows), and
  `test/test_cli.py`, `test/test_registry.py`, `test/test_state.py`.
  Project rules read and applied: `CONTRIBUTING.md` 0.18.0 (skill
  contract, changing-a-skill, releasing, check list), `SPEC.md` items
  1.5, 3.3, 6.4, 14.x, and `plan.md` section 15 (the previous review
  round, 2026-12-02). Skill method: code-reviewer 0.2.0 items 2 to 7.
- **1.4** Review date: 2026-12-06.
- **1.5** Working-tree note, reported as found: the checkout is not
  clean and the task briefing understated it. At the start of this
  review only `README.md` and `skill/fiona/SKILL.md` were modified
  (a fiona 2.3.0 WIP, as announced). During the review **another
  agent kept working in the same tree**: `SPEC.md`, `plan.md`,
  `src/phronesis/{cli,formatting,registry,sources,state}.py` became
  modified, a new `src/phronesis/dependencies.py` and an untracked
  `review_ux.md` appeared, and the first gate run's lint errors
  changed between runs. Nothing in that WIP was touched; every
  range-level claim below was read from the committed state
  (`git show` / `git archive HEAD`), and the gate was additionally
  re-run on a pristine `git archive` extraction (item 2.3).

## 2. Scope and method

### 2.1 What was reviewed

- **2.1.1** `skill/python-tdd/SKILL.md` 2.0.0 in full (326 lines) as
  an instruction package: front matter against the code that reads
  it (`src/phronesis/registry.py`, `autotest.py`'s frontmatter and
  `builtin_feed` checks), the TOC and its anchors, the numbering claim
  ("every heading and list item is numbered") against the
  sectionize-markdown conventions in this same repository, internal
  cross-references (`item 0.2`, `rule 1.3.1`, `rule 0.2`), the
  feasibility of the prescribed workflow (TDD loop, pytest config,
  uv/ruff/mypy tooling), and the technical claims it teaches
  (Python version lifetimes, typing features by version).
- **2.1.2** The version plumbing: `skill/builtin.json` row,
  README (HEAD) table row and catalog sample, SPEC item 3.3 catalog
  sample, the `test_registry.py` front-matter-reading assertion, and
  the `TDD_VERSION` refactor (the version read from the registry's
  `load_skills()` mapping)
  across `test_cli.py` and `test_state.py`.
- **2.1.3** The bundled copy against the installed harness copy
  `~/.vibe/skills/python-tdd/` (read-only `diff`), because that is
  the text agents actually load.

### 2.2 Out of scope

- **2.2.1** All uncommitted working-tree content (fiona 2.3.0 WIP,
  the later `src/`, `SPEC.md`, `plan.md` edits, `dependencies.py`,
  `review_ux.md`): another agent's in-flight work. It is the reason
  the live-tree gate run is contaminated (item 2.3); it is not part
  of the reviewed range and was not judged.
- **2.2.2** `plan.md` section 15's proposed refactors (install vs
  uninstall harness defaults, prompt flags, platformdirs, cli split):
  proposals, not behavior; the range does not implement them.
- **2.2.3** No installs or updates were run against any harness;
  no skill was installed, updated, or removed from `~/.vibe`,
  `~/.hermes`, or `~/.claude` (host boundary). The comparison in
  item 2.1.3 was read-only.

### 2.3 Commands run and their results

- **2.3.1** Live-tree gate, first run: `.venv/bin/python autotest.py`
  → exit 1. `pytest`: **"1 failed, 367 passed in 9.18s"**, coverage
  93.12% (floor 90% reached); the failure is
  `test/test_formatting.py::test_long_descriptions_wrap_indented`
  (`assert 117 <= 80`). `linter`: markdown FAIL (1 file, 2 errors at
  that moment). `sanity`, `frontmatter`, `builtin_feed`: PASS. Both
  failures are **not from the reviewed range**: the markdown errors
  moved between runs with the other agent's WIP (`review_ux.md` and
  `SPEC.md` mid-edit were failing files in later snapshots), and the
  pytest failure is a pre-existing width-dependent test (finding
  3.2.2).
- **2.3.2** Probe of that test (code-reviewer 0.2.0 item 3.4.2):
  `COLUMNS=80 .venv/bin/python -m pytest test/test_formatting.py -q`
  → **"9 passed in 0.05s"**; with `COLUMNS=200` the single test fails
  (`assert 117 <= 80`, wrapping at the live terminal width). The
  failure in item 2.3.1 happened because the background process ran
  on a 117-column pty.
- **2.3.3** Committed-range gate, faithful to HEAD: `git archive
  HEAD | tar -x -C /tmp/phronesis-head` (read-only, no branch, no
  checkout changes), then two runs against that extraction:
  - **2.3.3.1** The repo's linter over the whole committed tree
    (`daedalus.linter.api.run("all", [that dir])`, the same engine
    `autotest.py` uses): **"failing checks: []"** — all 8 checks
    (markdown, frontmatter, ruff, pycustom, json, fences, htmljs,
    shellcheck) with **zero violations**, including
    `skill/python-tdd/SKILL.md` and the range's README/SPEC rows.
  - **2.3.3.2** The committed suite: the venv python with
    `/tmp/phronesis-head/src` imported first (verified: `phronesis`
    resolves to `/tmp/phronesis-head/src/phronesis/__init__.py`),
    `COLUMNS=80`, `pytest -q` → **"368 passed in 6.12s"**. This
    matches plan.md 15's green baseline (368) and covers the range's
    own test changes (`test_cli.py`, `test_registry.py`,
    `test_state.py`).
- **2.3.4** Version-agreement probe (venv python, yaml + json):
  SKILL.md front matter = `version 2.0.0`, `category development`;
  front-matter description `==` the `builtin.json` row's description
  (True) and `==` the README (HEAD) table description (True); README
  row version `2.0.0`/`development`. The `builtin_feed` gate check
  (autotest.py:230-236) enforces exactly the description/category
  match, and it passed.
- **2.3.5** Bundled-vs-installed probe: `diff skill/python-tdd/SKILL.md
  ~/.vibe/skills/python-tdd/SKILL.md` → identical; `diff` of
  `MEMORIES.md` → identical except line 56, where the installed copy's
  relative link is `../../skills/sectionize-markdown/SKILL.md`
  (the installer's path rewrite of the bundled
  `../sectionize-markdown/SKILL.md`; both resolve). No drift.

## 3. Findings

### 3.1 Medium

- **3.1.1** The skill's rule for a valid "red" contradicts its own
  worked example on the very first step of the loop.
  - **Location:** `skill/python-tdd/SKILL.md:78-80` (item 1.1.1) vs
    `skill/python-tdd/SKILL.md:250-252` (item 6.1).
  - **Evidence:** item 1.1.1 says a new failing test "must fail for
    the expected reason (an assertion about the missing behavior),
    **not an `ImportError`**, a typo, or a broken fixture". Item 6.1,
    the worked example that anchors the whole loop, starts "Red: the
    first test, run and seen failing with **`ModuleNotFoundError`**
    for `bank`, then with the missing method" — and
    `ModuleNotFoundError` is an `ImportError` subclass. Both quotes
    re-read at the cited lines. An agent that cites items literally
    (the file itself invites this: "cite a rule as `python-tdd item
    1.1.1`") is told the example's first step is an invalid red.
  - **Impact:** the package's core workflow disagrees with itself at
    its first step; agents following 1.1.1 strictly will either
    reject the example's sequence or learn to ignore the rule.
  - **Severity / confidence:** Medium / **Confirmed** (both lines
    read; the tension needs no runtime to exist).
  - **Fix:** one sentence reconciles them, and more than one fix is
    reasonable. Either relax 1.1.1 ("... not an `ImportError` from a
    module that should already exist, a typo, or a broken fixture —
    the import error of a module you are about to create is the
    expected first red"), or make 6.1 state that the import failure
    is a stepping stone and the red that counts is the
    missing-method failure. The second reads closer to what 6.1
    already shows.

### 3.2 Low

- **3.2.1** python-tdd 2.0.0 shipped with no CHANGELOG entry, no
  CLI version bump, and no gate that would catch either.
  - **Location:** `CHANGELOG.md` (no python-tdd mention in the
    0.22.0 section or anywhere — grep, run); `pyproject.toml:7`
    still `version = "0.22.0"` (untouched by the range);
    `CONTRIBUTING.md:230` ("Bump `version` in `pyproject.toml`,
    commit, then tag the release") and `CHANGELOG.md:10` ("All
    notable changes to phronesis").
  - **Evidence:** the range reworks a bundled skill 1.2.0 → 2.0.0 —
    a major change to content the wheel ships (`pyproject.toml`
    maps `phronesis._skills` to `skill/`) — but the CHANGELOG's
    0.22.0 section lists only the `--update` feature, and no
    `v0.22.0` tag exists yet (latest tag is `v0.20.0`), so 0.22.0 is
    still unreleased. Nothing in the gate pins the README/SPEC
    version rows to the front matter either: `autotest.py`'s
    `builtin_feed` check compares only id, description, category,
    and install/files (version is forbidden in the feed by design),
    so a future bump that forgets README and SPEC rows passes the
    gate. This range updated those rows correctly by hand.
  - **Impact:** if 0.22.0 is tagged as it stands, the release notes
    never mention that python-tdd changed majors, and users
    upgrading the tool get a silently different installed-skill
    prompt. Today it is fixable with two edits before the tag.
  - **Severity / confidence:** Low / **Confirmed**.
  - **Fix:** add a `### Changed` entry under 0.22.0 ("python-tdd 2.0.0:
    the skill is renumbered (sectionize ids), a stricter red/green
    loop, uv/ruff/mypy defaults; installed copies update via
    `phronesis update`"), and add a gate check that the README and
    SPEC sample rows' version equals each bundled skill's front
    matter (the same shape daedalus's registry test uses), so the
    rows stop relying on hand edits.
- **3.2.2** Pre-existing (outside the range, surfaced by the gate):
  the suite fails on any terminal wider than 80 columns.
  - **Location:** `test/test_formatting.py:63-66`
    (`test_long_descriptions_wrap_indented`), depending on
    `src/phronesis/formatting.py:34-36` (`wrap_width()` reads the
    live terminal size). The test last changed in v0.9.0 (`git log`
    on the file), before the reviewed range.
  - **Evidence:** the test asserts every wrapped description line is
    `<= 80` but never fixes the width (`forces_plain` only sets
    `NO_COLOR`), while `wrap_width()` returns the actual terminal
    width. Probes: `COLUMNS=80` → "9 passed"; `COLUMNS=200` → the
    test fails with `assert 117 <= 80` (the line wrapped at the
    200-column width). The first gate run failed exactly this way
    on a 117-column pty.
  - **Impact:** a spurious red gate for anyone running
    `python autotest.py` in a wide terminal — including this review
    and any CI that allocates a wide pty.
  - **Severity / confidence:** Low / **Confirmed** (probe above);
    noted as out of range, reported because it is what made the
    live gate run red.
  - **Fix:** pin the width in the test
    (`monkeypatch.setattr(fmt, "wrap_width", lambda: 80)`, or assert
    against `fmt.wrap_width()` instead of the literal 80).

### 3.3 Nits

- **3.3.1** SPEC's cross-reference to the skill is now imprecise,
  and its message examples kept the old version. `SPEC.md:75` (item
  1.5) cites "python-tdd skill item 0" for the no-broad-except rule;
  under 2.0.0's numbering that rule is item 0.2 (and before 2.0.0 the
  skill had no numbered items at all, so the citation only became
  almost-true with this change). `SPEC.md:461-463` and `:573` still
  show `installed python-tdd 1.2.0 ...` / `updated python-tdd
  1.0.0 -> 1.2.0` examples while the catalog sample at `SPEC.md:173`
  was updated to 2.0.0 in the same range. Fix: cite item 0.2 and use
  a version-free or current-version example.
- **3.3.2** `skill/python-tdd/SKILL.md:45` (item 0.1.2) illustrates
  a long import path with `from daedalus.linter import api as
  linter_api` — a private project of the owner's that a reader of
  the published skill cannot know. CONTRIBUTING's skill contract
  ("anyone (or any agent) reading only that file should be able to
  follow the skill") argues for a neutral example, e.g.
  `from somepackage.submodule import api as pkg_api`. The rule itself
  is clear without it.

## 4. Checked with no issue

- **4.1** Front matter vs the code that reads it: `name` equals the
  directory, `version 2.0.0` matches `^x.y.z$`, `category
  development` is kebab-case, and the folded multi-line
  `description` parses (yaml probe) to exactly the `builtin.json`
  and README (HEAD) strings. `registry.py`'s `FRONTMATTER_KEYS`,
  `VERSION`, and `CATEGORY` all accept it; the gate's `frontmatter`
  and `builtin_feed` checks pass on the committed tree.
- **4.2** The numbering claim holds: every heading (`## 0.` …
  `## 8.`) and every list item (`**N.N**`, nested `**N.N.N**`) is
  numbered with no gaps or duplicates found while reading all 326
  lines; the done-checklist uses `- [ ] **8.x**`, which is exactly
  the form `skill/sectionize-markdown/SKILL.md` item 2.4 prescribes.
  Internal citations resolve (`item 0.2`, `rule 0.2`, `rule 1.3.1`,
  `rule 0.4` at item 5's header, `items 13.2.6/13.2.7` in
  status-layout terms borrowed in the checklist's neighbors).
- **4.3** The TOC: all nine `##` sections are listed, and the
  anchors match the headings; the committed-tree lint run includes
  the MD051 link-fragment check (it fires on broken fragments, as
  seen on another file), and `SKILL.md` produced zero violations.
- **4.4** Technical claims the skill teaches, checked: Python 3.10
  end of life October 2026 and 3.11 as the oldest maintained line
  (item 4.1) is correct as of the review date; `typing.Self` (3.11),
  `typing.override`, the `type` statement and `def f[T]` generics
  (3.12), and lazy annotation evaluation from 3.14 (item 4.2.3/4.2.4)
  all match reality; the recommended pytest options
  (`--strict-markers`, `--strict-config`, `xfail_strict`,
  `filterwarnings = ["error"]`) and the ruff rule set (`E F I UP B
  SIM BLE PTH`, item 5.4 tying `BLE` back to rule 0.2) are valid and
  consistent with each other.
- **4.5** Feasibility of the prescribed workflow: the red/green/
  refactor loop, the bug-fix rule (1.4), the never-loosen rule
  (1.5), and the worked example's arithmetic (parametrize `[0, -1]`
  against `match="positive"` and the `ValueError` message) are all
  internally consistent apart from finding 3.1.1; nothing asks an
  agent for a tool that does not exist or contradicts the
  project-first rule (0.4), which correctly subordinates section
  5's defaults.
- **4.6** Test quality of the range's test changes (code-reviewer
  0.2.0 item 4.5.1): `test_registry.py:43-51` now parses the
  bundled SKILL.md front matter itself (yaml, not via the registry)
  and compares the registry's values against it, still pinning
  `category == "development"` — a meaningful contract test. The
  `TDD_VERSION` refactor (version read from `load_skills()`) in
  `test_cli.py`/`test_state.py` keeps ~30 assertions meaningful
  (exact messages, exit codes, state contents) while removing the
  hard-coded `1.2.0`; the tradeoff — nothing would catch a forgotten
  version bump — is covered by finding 3.2.1's proposed gate check.
- **4.7** Bundled vs installed: the harness copy at
  `~/.vibe/skills/python-tdd/` is byte-identical on `SKILL.md` and
  differs on `MEMORIES.md` only in one installer-rewritten relative
  link that resolves correctly in the installed layout. No drift.
- **4.8** Security review of the range: the change is markdown
  content plus test constants; no code, no network, no credentials,
  no secrets, nothing executed at load. The skill text teaches
  narrow exception handling and no shell-out patterns that could be
  quoted into agent behavior unsafely.
- **4.9** Docs claims vs code: the README (HEAD) table row and the
  SPEC item 3.3 sample both say 2.0.0/development with the new
  description and match the front matter exactly; the H1 brand
  ("Minimalist TDD Architect") is retained consistently; no
  leftover of the old description ("Minimalist TDD architect for
  Python work") remains in README, SPEC, or the feed (grep at HEAD).

## 5. Open questions

- **5.1** Whether the owner wants the CHANGELOG entry and the
  version-row gate check of finding 3.2.1 before tagging 0.22.0, or
  accepts shipping the skill rework unannounced. The tag does not
  exist yet, so the question is open by exactly one release.
- **5.2** The live working tree changed under this review (item
  1.5); when that WIP lands, the version rows it touches (SPEC,
  README) should be re-checked against the front matter, since
  nothing in the gate enforces that today (finding 3.2.1).
- **5.3** Nothing else is open for the range: the one contradiction
  (3.1.1) is decidable by the owner's preference between the two
  one-sentence fixes offered there.

## 6. Outcome (2026-12-06)

The owner decided every finding; the fixes landed in the 0.23.0 tree
(see its CHANGELOG entry).

- **6.1** Finding 3.1.1 (red rule against the worked example): done.
  `skill/python-tdd/SKILL.md` item 1.1.1 now allows the
  `ModuleNotFoundError`, `ImportError`, or `AttributeError` of a
  module, function, or method that does not exist yet, and names the
  invalid reds (a typo, a wrong import path to something that
  exists, a broken fixture, any unrelated error). Item 6.1 cites
  rule 1.1.1. This is the first of the two fixes offered in 3.1.1.
  python-tdd 2.1.0. A test now keeps the two from drifting apart
  again (SPEC item 9.3.2).
- **6.2** Finding 3.2.1 (no CHANGELOG entry, no version-row gate):
  done.
  - **6.2.1** CHANGELOG 0.23.0 now records python-tdd 2.0.0 (commit
    05ced0c), fiona 2.3.0 (commit 8d5758a), and this round. The
    release is 0.23.0, so no 0.22.0 edit was needed.
  - **6.2.2** SPEC item 9.3.1 and `autotest.py`'s `builtin_feed`
    check (`doc_version_problems`) fail when the README table's
    Version column or a README or SPEC sample row naming a bundled
    skill differs from the front matter version. Tests are in
    `test/test_dependencies.py`.
- **6.3** Finding 3.2.2 (width-dependent test): done.
  `test_long_descriptions_wrap_indented` pins `wrap_width` to 80. The
  full suite passes with `COLUMNS=200` and `COLUMNS=60`.
- **6.4** Finding 3.3.1 (SPEC citation and stale examples): done.
  SPEC item 1.5 cites python-tdd item 0.2. The message examples in
  SPEC items 6.4 and 7.2 and the state sample use the made-up skill
  `parser`.
- **6.5** Finding 3.3.2 (private example in item 0.1.2): done. The
  example is now `from somepackage.submodule import api as pkg_api`.
- **6.6** Open question 5.1: both the CHANGELOG entry and the
  version-row gate were done before the tag (items 6.2.1, 6.2.2).
  Open question 5.2: the new gate re-checks the rows. Open question
  5.3: the first fix of 3.1.1 was chosen (item 6.1).
