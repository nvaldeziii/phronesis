---
name: review-code
version: 0.2.0
title: Code review 2026-12-06 - dependencies feature and the architect/developer skills
created: 2026-12-06
updated: 2026-12-06
type: summary
---

# Code review: dependency feature and the architect/developer skills

<!-- toc-start: headings 2..6 -->

- [1. Summary](#1-summary)
- [2. Scope and method](#2-scope-and-method)
- [3. Findings](#3-findings)
  - [3.1 High](#31-high)
  - [3.2 Medium](#32-medium)
  - [3.3 Low](#33-low)
  - [3.4 Nit](#34-nit)
- [4. Checked with no issue](#4-checked-with-no-issue)
- [5. Open questions](#5-open-questions)

<!-- toc-end -->

## 1. Summary

- **1.1** Verdict: **approve with changes**. The dependency feature
  (commit `801d98e`) and the two new skills (commit `27bfdeb`) are
  solid, well-tested, and spec-faithful in every path exercised
  except one class of gap: a planned dependency version can silently
  break a requirement recorded by another installed skill.
- **1.2** Counts: 1 High, 1 Medium, 2 Low, 2 Nits.
- **1.3** Basis: range `05ced0c..27bfdeb` (HEAD) of the phronesis
  repo, reviewed at commit `27bfdeb` on 2026-12-06. The two reviewed
  commits are `801d98e` (feat(deps), 0.23.0) and `27bfdeb`
  (code-architect, code-developer, specification-writer 2.0.0).
- **1.4** Gate on the archived tree: all checks pass (sanity,
  linter, frontmatter, builtin_feed, pytest: 440 passed, coverage
  94.11%, floor 90%).

## 2. Scope and method

- **2.1** In scope, dependency feature (commit `801d98e`):
  `src/phronesis/dependencies.py` (full file), the wiring in
  `src/phronesis/cli.py` (`plan_graph`, `install_skills`,
  `uninstall_skill`, `_plan_dependencies`, `update_all`, import and
  list paths), `src/phronesis/sources.py` (`_live_version`,
  `cached_dependencies`, `fetch`, `_validate_fetched`),
  `src/phronesis/registry.py`, `src/phronesis/state.py`,
  `src/phronesis/formatting.py`, `schemas/installed.schema.json`,
  `autotest.py`, `SPEC.md` section 16, and
  `test/test_dependencies.py`.
- **2.2** In scope, skills (commit `27bfdeb`):
  `skill/code-architect/SKILL.md` and `MEMORIES.md`,
  `skill/code-developer/SKILL.md` and `MEMORIES.md`, their
  `skill/builtin.json` rows, and the `specification-writer` 2.0.0
  rename the architect skill depends on. The skills are reviewed as
  instruction text: front matter versus the feed row and the code
  that reads it, item-number consistency, TOC anchors, workflow
  feasibility, and bundled-versus-installed drift (read-only; neither
  skill is installed under `~/.vibe/skills/`).
- **2.3** Out of scope: commits `8d5758a` (fiona 2.3.0), `be1f771`
  (python-tdd review fixes), and `8e56a8e` (reports installed state,
  outdated word) were only covered by the gate run, not reviewed in
  depth.
- **2.4** Commands run and their results:
  - **2.4.1** `git archive HEAD` into `/tmp/phronesis-review`, then
    `COLUMNS=80 .venv/bin/python autotest.py` there: all five checks
    pass, 440 tests, coverage 94.11%.
  - **2.4.2** Two isolated probe scripts (temp config, temp vibe
    home, `--harness vibe`) driving `cli.main` end to end; both are
    quoted in findings 3.1.1 and 3.2.1.
  - **2.4.3** Read-only CLI probes: `phronesis show
    builtin.code-architect`, `builtin.code-developer`,
    `builtin.specification-writer`, and `phronesis catalog --json`.
  - **2.4.4** Grammar probes against `dependencies.parse` and
    `Requirement.satisfied_by` for boundary inputs.
- **2.5** Nothing was modified in the repo; the probes wrote only
  under `/tmp` (one earlier probe run also wrote throwaway `app`,
  `lib`, `tool` directories into `~/.claude/skills/` and
  `~/.hermes/skills/` before isolation was tightened; they were
  verified as probe artifacts and removed).

## 3. Findings

### 3.1 High

- **3.1.1** `update` does not hold back a planned dependency version
  that breaks another installed skill's recorded requirement
  - **3.1.1.1** Location: `src/phronesis/cli.py:885-899` (hold-back
    applies `dependencies.breaking` to the root `rows` only) and
    `src/phronesis/cli.py:785-823` (`_plan_dependencies` plans
    dependency rows without any `breaking` check).
  - **3.1.1.2** Evidence (probe, isolated world): `app 1.0.0`
    depends on `acme.lib<2.0.0` (installed with lib 1.0.0); the feed
    moves lib to 2.0.0 and tool to 2.0.0 depending on `acme.lib`;
    `phronesis update tool -f` prints
    `would update lib 1.0.0 -> 2.0.0 (vibe, global) (required by tool)`
    and installs lib 2.0.0. The state file afterwards holds
    `app 1.0.0 deps: ['acme.lib<2.0.0']` next to `lib 2.0.0`, and no
    warning is printed.
  - **3.1.1.3** Impact: SPEC item 16.8.2 promises that update holds
    back a version that would break a recorded requirement of another
    installed skill, and the commit message claims "update holds back
    a version that breaks a requirement". The guarantee holds for the
    typed skill's row but not for the dependency rows the same run
    plans, which is the more likely path (dependency moves faster
    than its dependent). The result is a silently broken, recorded
    requirement that no later command reports (see finding 3.2.1).
  - **3.1.1.4** Fix direction: in `_plan_dependencies`, run the same
    `dependencies.breaking` check for each planned dependency row
    (against `all_entries` minus the plan's own new requirements),
    and when a dependency version is held back, also hold back the
    dependent root rows whose new versions require it (their
    requirement is then unsatisfiable), printing the existing
    `held back ...` line for each. A regression test belongs beside
    `test_update_holds_back_an_entry_that_breaks_a_requirement`
    (`test/test_dependencies.py:381`), which covers only the root
    row.
  - **3.1.1.5** Severity: High. Confidence: Confirmed (probe).

### 3.2 Medium

- **3.2.1** `install` (and update-planned installs) can write a plan
  that leaves another installed skill's recorded requirement
  unsatisfied, silently
  - **3.2.1.1** Location: `src/phronesis/cli.py:1470-1482` (the
    install verb plans the graph without consulting recorded
    requirements of skills outside the plan);
    `src/phronesis/dependencies.py:210-230` (`decide` only sees the
    requirements inside the plan).
  - **3.2.1.2** Evidence (probe, isolated world): `app 1.0.0`
    installed with `acme.lib<2.0.0`; the feed offers lib 2.0.0 and a
    new `tool` depending on `acme.lib`; `phronesis install acme.tool
    --harness vibe -f` drafts `would update lib 1.0.0 -> 2.0.0 ...
    (required by tool)` and installs it. Exit 0, no warning.
  - **3.2.1.3** Impact: SPEC section 16 does not promise an
    install-time cross-skill check, so this is a spec gap rather
    than a spec violation, but the state file now holds a requirement
    nothing reports: `verify` and `outdated` do not check recorded
    requirements, and the unsatisfied warning exists only at
    uninstall (16.7) and import (16.9). The user finds out only by
    removing the dependency.
  - **3.2.1.4** Fix direction, pick one: (a) reuse
    `dependencies.unsatisfied` to print the same `warning: <name>
    requires <requirement>` after an install that leaves a recorded
    requirement unsatisfied, or (b) extend `verify` to report
    unsatisfied recorded requirements so the breakage is at least
    discoverable. Refusing the install outright would be a spec
    change and may be too strict (pip installs in the same
    situation).
  - **3.2.1.5** Severity: Medium. Confidence: Confirmed (probe).

### 3.3 Low

- **3.3.1** code-architect item 4.5 rejects the developer's own
  required progress edits
  - **3.3.1.1** Location: `skill/code-architect/SKILL.md` item 4.5
    ("A change outside the files the task names is a rejection")
    versus `skill/code-developer/SKILL.md` item 4.4 (the developer
    must edit `implementation-spec.md` checkboxes and section 4).
  - **3.3.1.2** Impact: taken literally, every submission includes a
    rejection trigger, because the checked boxes live outside the
    task-named files. An agent following the skill letter by letter
    can reject valid work.
  - **3.3.1.3** Fix: qualify item 4.5, for example "A change outside
    the files the task names and the `implementation-spec.md`
    progress edits is a rejection."
  - **3.3.1.4** Severity: Low. Confidence: Confirmed (the two items
    are quoted as-is).
- **3.3.2** A recorded requirement that becomes unsatisfiable is
  never surfaced by `verify` or `outdated`
  - **3.3.2.1** Location: `src/phronesis/cli.py`
    (`verify_installed`, `outdated_skills`); the helper
    `dependencies.unsatisfied` (`src/phronesis/dependencies.py`)
    exists but is wired only into `import_lock`.
  - **3.3.2.2** Impact: same root cause as findings 3.1.1 and
    3.2.1: after a requirement is broken, no read-only command
    reports it, so the state can drift indefinitely.
  - **3.3.2.3** Fix: a `verify` check (and an `outdated` note)
    built on `dependencies.unsatisfied`, with a SPEC item for the
    wording.
  - **3.3.2.4** Severity: Low. Confidence: Confirmed (code search;
    only `import_lock` calls `unsatisfied`).

### 3.4 Nit

- **3.4.1** MEMORIES.md `created:` dates predate the skills:
  `skill/code-architect/MEMORIES.md` and
  `skill/code-developer/MEMORIES.md` carry `created: 2026-11-18`
  (the memory-skill template's date) while the skills themselves are
  `created: 2026-12-06`. Harmless, but the provenance is wrong.
- **3.4.2** `dependencies.parse` accepts leading zeros in version
  specifiers: `acme.lib>=01.0.0` parses as `>=1.0.0`. PEP 440
  forbids the form; either is defensible, but the SPEC item 16.1
  grammar does not say which is intended.

## 4. Checked with no issue

- **4.1** Requirement grammar and matching: all seven operators,
  multi-specifier requirements, `~=` as PEP 440 compatible release,
  integer (not string) comparison, whitespace tolerance, and the
  boundary refusals (bad id, bare name, malformed specifiers)
  behave per SPEC items 16.1 to 16.2, verified by probes and the
  committed parametrized tests.
- **4.2** Front matter validation: non-list `dependencies`,
  non-string elements, duplicate ids, and self-requirements are
  refused with the SPEC item 16.2 wording, in the registry, at
  fetch, and in the autotest gate (SPEC item 16.10).
- **4.3** Planning: depth-first order with name ties, the typed
  skill last, diamond dependencies planned once with combined
  requirements, cycle refusal with the chain, missing-id refusal,
  and cleanup of fetched copies on every failure path including
  `BaseException` (SPEC items 16.3 to 16.5).
- **4.4** Version choice table (SPEC item 16.4): install, uptodate,
  update, kept, and the both-bad refusal all follow the table, and
  the kept line does not count toward the confirm `<N>`.
- **4.5** Multi-harness install: each harness is planned, confirmed,
  and written in turn; a refusal leaves earlier harnesses written
  (SPEC item 16.5.7), and dependency copies are fetched once and
  cleaned in `finally`.
- **4.6** `--no-deps` on install and update skips planning but
  still validates and records `dependencies` (SPEC item 16.6).
- **4.7** `uninstall` warns for every dependent entry in the same
  harness and scope, changes no exit code, and never removes the
  dependency (SPEC item 16.7); probe-adjacent committed test covers
  it.
- **4.8** Import warns for unsatisfied recorded requirements without
  resolving dependencies (SPEC item 16.9).
- **4.9** Display: `requires:` lines wrap under the description
  indent and are omitted when empty; `-` for unknown (uncached
  archive/git entries, never a network fetch) and `?` for unparseable
  untracked front matter; `also installs:` lists the transitive
  closure dependencies first; JSON rows carry `dependencies` as a
  list or null. Verified live against the builtin feed.
- **4.10** State and schema: `dependencies` is recorded per install
  and the schema addition is additive; `list` merges installs with
  unknown winning over `?` winning over the union.
- **4.11** The skills' text: front matter matches the feed rows and
  the strict contract (gate-verified); TOC anchors resolve; item
  numbering is internally consistent; the architect and developer
  documents describe the same `implementation-spec.md` format,
  review-note convention, and commit ownership without
  contradiction; the architect's `builtin.specification-writer
  >=2.0.0` requirement is met by the bundled 2.0.0 (gate-verified)
  and the two files reference each other's roles consistently.
- **4.12** The specification-writer 2.0.0 rename (SPEC.md to
  specification.md, with a user prompt before `git mv`) is consistent
  with the architect's item 1.1.1 and the developer's item 1.1.
- **4.13** Docs: CHANGELOG 0.23.0 and the README rows match the code
  (the gate's doc checks pass); SPEC section 16 matches the
  implemented behavior everywhere except the finding 3.1.1 gap.
- **4.14** No secrets, no injection surfaces (no shell calls with
  untrusted input; requirement strings never reach a shell), no
  unsafe deserialization; untrusted front matter is parsed with
  strict regexes and refused, not interpreted.

## 5. Open questions

- **5.1** Should the hold-back guarantee (SPEC item 16.8.2) extend
  to install-time, or is a warning (finding 3.2.1) the right
  strength? A refusal matches the feature's "nothing written"
  philosophy, but would also refuse installing a skill that is
  genuinely compatible with everything except one stale dependents'
  pin.
- **5.2** Should `verify` own the unsatisfied-requirement report
  (finding 3.3.2), or should `outdated` show it per row? Deciding
  this fixes the wording a SPEC item would need.
- **5.3** The reviewed skills live only in the phronesis repo; the
  phronesis-skills checkout (installed copies) has no
  code-architect or code-developer yet, and its working tree holds
  two untracked leftovers, `review_code.md` and `review_ux.md`,
  from an earlier round. Nothing to fix in this review, but the
  next feed pin round should pick the new skills up.
