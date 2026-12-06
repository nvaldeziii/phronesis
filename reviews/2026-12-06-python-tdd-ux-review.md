---
name: phronesis-python-tdd-ux-review
version: 1.0.0
description: UX review of phronesis 0.22.0 and python-tdd 2.0.0, with the
  outcome of each finding.
title: UX review of python-tdd 2.0.0
---

# UX review: phronesis 0.22.0, python-tdd 2.0.0

Review date: 2026-12-06. Scope: the new work since the last review
round (plan.md section 15, commit `062ad20`, 2026-12-02), that is the
range `062ad20..05ced0c`: the python-tdd 2.0.0 instruction package
(`skill/python-tdd/SKILL.md`, ~370 insertions), its catalog rows
(`skill/builtin.json`, `README.md`, `SPEC.md`), and the tests that now
read the bundled version from the SKILL.md front matter
(`test/test_cli.py`, `test/test_registry.py`, `test/test_state.py`).
Reviewed at HEAD `05ced0c`.

<!-- toc-start: headings 2..6 -->

- [1. Summary](#1-summary)
- [2. Users, tasks, and method](#2-users-tasks-and-method)
- [3. Findings](#3-findings)
  - [3.1 Minor](#31-minor)
  - [3.2 Polish](#32-polish)
- [4. Friction map](#4-friction-map)
  - [4.1 Task 1: the python-tdd 2.0.0 skill text as the agent's interface](#41-task-1-the-python-tdd-200-skill-text-as-the-agents-interface)
  - [4.2 Task 2: how the CLI surfaces the new version](#42-task-2-how-the-cli-surfaces-the-new-version)
  - [4.3 Task 3: the installed CLI and the repo disagree](#43-task-3-the-installed-cli-and-the-repo-disagree)
  - [4.4 Task 4: first-time user path, README and SPEC promises](#44-task-4-first-time-user-path-readme-and-spec-promises)
- [5. What works](#5-what-works)
- [6. Open questions](#6-open-questions)
- [7. Outcome (2026-12-06)](#7-outcome-2026-12-06)

<!-- toc-end -->

## 1. Summary

- **1.1** Top findings:
  - **1.1.1** The skill contradicts itself about what a red test may
    fail with: rule 1.1.1 forbids an `ImportError` as the red failure,
    while the worked example (item 6.1) accepts `ModuleNotFoundError`
    as the first red — the exact failure the rule excludes
    (finding 3.1.1).
  - **1.1.2** The coverage rule assumes a tool the setup section never
    installs: item 2.10.1 says run `pytest --cov --cov-branch`, but
    section 5's `uv add --dev` flow never adds `pytest-cov`
    (finding 3.1.2).
  - **1.1.3** The new "read MEMORIES.md first" instruction points every
    Python session at a memory file whose boilerplate speaks wiki
    workflow (`wiki/log.md`, `fiona-assistant git save`), not Python
    work (finding 3.1.3).
- **1.2** Counts by severity: **0 blocker, 0 major, 3 minor, 2 polish**.
  Confidence: 4 observed, 1 likely.
- **1.3** Verdict: the core paths succeed. python-tdd 2.0.0 is a large
  improvement over 1.2.0 for its real user — the agent that must follow
  it: numbered, citable rules, an explicit red-green-refactor loop, a
  worked example, a done checklist, and "the project before this skill"
  precedence. The CLI surfaces the new version consistently in every
  read-only view (catalog, show, list, outdated, `--json`), the docs
  match the output, and the new test guard removes version drift
  between SKILL.md and the code. The findings are wording and
  completeness gaps inside the instruction text, none of which stops
  an agent from running the loop.

## 2. Users, tasks, and method

- **2.1** Users (stated as assumption from the task context; not
  verified by research):
  - **2.1.1** Primary (a): the owner, a developer running the
    phronesis CLI on this Raspberry Pi 5 (Europe/Berlin).
  - **2.1.2** Primary (b): the coding agent that loads the python-tdd
    skill and follows its TDD loop — the skill text IS the interface
    for this user.
  - **2.1.3** Secondary: anyone reading CLI output in a log (JSON
    output, exit codes).
- **2.2** Core tasks walked:
  - **2.2.1** The python-tdd 2.0.0 skill text end to end as the agent
    who must follow it: the loop's order, ambiguity, contradiction, and
    recall burden; friction counted against the shortest reasonable
    loop.
  - **2.2.2** How the CLI surfaces the new version: catalog, show,
    list, outdated, `--json` (all read-only).
  - **2.2.3** An unhappy path: the installed CLI (0.17.0) and the repo
    (0.22.0) disagreeing, and version/lookup errors around the bundled
    version.
  - **2.2.4** The first-time user path: README and SPEC promises about
    python-tdd versus what catalog, show, and search actually print.
- **2.3** Method: cognitive walkthrough of each task (skill items 3.1
  to 3.5), then a heuristic pass against skill section 4 and the
  friction checklist of skill section 5. This is a heuristic review by
  one reviewer (skill item 9.1): it finds likely problems, it does not
  measure real behaviour. The agent-facing task was walked as a
  read-through of the text; no agent session was run, so where a
  finding rests on this reviewer's reading of the design, that is said
  in the finding (skill item 9.2).
- **2.4** Interface used: the checkout's venv CLI
  (`.venv/bin/phronesis`, prints `phronesis 0.22.0`, verified) for
  repo-HEAD behavior, and the installed `~/.local/bin/phronesis`
  (0.17.0) for the disagreement task. Exit codes captured unpiped.
  Only read-only verbs were run (catalog, search, show, list,
  outdated, `--version`, `--help`); nothing was installed or updated
  into any harness, and no network operation was started (catalog and
  search answered from the cached feeds; no firewall prompt appeared).
- **2.5** Dirty tree: the checkout holds another agent's uncommitted
  WIP (`README.md`, `skill/fiona/SKILL.md`, a fiona 2.3.0 bump). It was
  not touched, and README was read at HEAD (`git show HEAD:README.md`)
  so the review covers what is committed. This review file is the only
  change made.
- **2.6** What could not be walked:
  - **2.6.1** An agent actually executing the 2.0.0 loop in a live
    session; the agent-facing findings are text-observed, and their
    behavioural effect is judgment marked per finding.
  - **2.6.2** `install` and `update` (they write live harness setup;
    host rule). Their draft/confirm output is covered by the tests
    changed in range, which were read instead.
  - **2.6.3** The `phronesis` remote source beyond its cached feed
    (no network; the cached rows print version `-` by design,
    CONTRIBUTING "live version for local feeds, `-` for remote").

## 3. Findings

### 3.1 Minor

- **3.1.1** Rule 1.1.1 forbids the failure the worked example calls red
  - **3.1.1.1** Task and step: task 1, the agent's first red test in a
    new module, deciding whether the observed failure counts as a
    valid red.
  - **3.1.1.2** What the user sees: rule 1.1.1
    (`skill/python-tdd/SKILL.md:79-80`) says the failing test "must
    fail for the expected reason (an assertion about the missing
    behavior), not an `ImportError`, a typo, or a broken fixture".
    The worked example, item 6.1 (`SKILL.md:252`), says: "Red: the
    first test, run and seen failing with `ModuleNotFoundError` for
    `bank`, then with the missing method" — `ModuleNotFoundError` is a
    subclass of `ImportError`, and "the missing method" is an
    `AttributeError`, so both red states the example walks through are
    exactly what 1.1.1 excludes.
  - **3.1.1.3** Why it is friction: the skill contradicts itself
    (skill item 4.4). A literal agent must either rewrite its first
    test until it fails with an assertion (impossible before the
    module exists) or quietly exempt the example — two rules of equal
    weight and no ruling between them (skill item 5.3). The rule's
    real intent — do not accept a broken fixture or a typo as your
    red — is sound; the wording over-reaches.
  - **3.1.1.4** Severity: minor. Confidence: observed (both texts read
    at HEAD; no agent run, so the behavioral cost is judgment).
  - **3.1.1.5** Better design: scope 1.1.1 to modules that exist ("once
    the module imports, the failure must be the missing behavior, not
    an `ImportError`, a typo, or a broken fixture; the very first test
    of a new module legitimately starts as the import error"), or have
    6.1 note that the `ModuleNotFoundError` red is the expected first
    red of a new module and 1.1.1 applies from the second red on. A
    doc-consistency check in the test gate (the example may not
    normalize what a rule forbids) would keep it from drifting back;
    the observation would be fewer agent questions about the first red.
- **3.1.2** The coverage rule assumes a tool the setup never installs
  - **3.1.2.1** Task and step: task 1, the agent bootstraps a new
    project per section 5, then follows item 2.10.1 to read coverage.
  - **3.1.2.2** What the user sees: item 2.10.1 (`SKILL.md:134`) says
    "Run `pytest --cov --cov-branch` and read the missed lines", and
    2.10.2 says to aim for full branch coverage. Section 5's project
    setup (`SKILL.md:218-231`) never adds `pytest-cov`: `uv add --dev
    <pkg>` is the only dev-tools line (`SKILL.md:223`), and the
    recommended pytest config of item 2.12 has no coverage options.
    In a project built exactly by section 5, `pytest --cov` fails
    with `unrecognized arguments: --cov`.
  - **3.1.2.3** Why it is friction: a needed setting buried where the
    user would not think to look (skill item 5.8) and no error
    prevention for a predictable failure (skill item 4.5). Rule 0.4
    saves existing projects (they already have their coverage tool);
    the gap hits exactly the case section 5 claims to cover: new
    projects.
  - **3.1.2.4** Severity: minor. Confidence: observed (the omission is
    in the text; the failure itself was not run).
  - **3.1.2.5** Better design: one clause in item 5.1.1 ("`uv add
    --dev pytest pytest-cov`" as the dev starter) or in 2.10.1 ("when
    `--cov` is refused, add pytest-cov first: `uv add --dev pytest-cov`").
    Metric: fewer sessions where coverage is skipped after the first
    `--cov` error.
- **3.1.3** The mandatory MEMORIES.md read leads into wiki-only
  workflow text
  - **3.1.3.1** Task and step: task 1, the agent's first step — the
    2.0.0 text says "Read MEMORIES.md (a relative link) once before the
    first step; an entry there overrides a default here"
    (`SKILL.md:32-33`).
  - **3.1.3.2** What the user sees: `skill/python-tdd/MEMORIES.md`
    (v1.0.1, shipped and protected by the `builtin.json` files
    whitelist) is the wiki skill's template: it instructs appending to
    `wiki/log.md` (`MEMORIES.md:110`), saving with
    `fiona-assistant git save` (`MEMORIES.md:114`), and deferring to
    "the wiki's `AGENTS.md`" (`MEMORIES.md:48-50`) — vocabulary of
    fiona wiki sessions, not Python TDD. Its sections 2 to 5 hold no
    entries today, so nothing overrides anything yet; the cost now is
    a mandatory read of ~170 lines of irrelevant workflow in every
    Python session, and the risk later is an agent in a plain Python
    repo following wiki steps because an entry told it to.
  - **3.1.3.3** Why it is friction: the same job called different
    names on different screens (skill item 5.11) and text that does
    not match this user's world (skill item 4.2). The read-the-memory
    design itself is the memory skill's architecture and works; the
    defect is that python-tdd's copy was instantiated from the wiki
    template without adapting the boilerplate.
  - **3.1.3.4** Severity: minor. Confidence: observed (both files
    read; the future-entry risk is judgment).
  - **3.1.3.5** Better design: keep the memory architecture, rewrite
    the boilerplate examples in python-tdd's own terms (a log line in
    the project's changelog, a plain `git commit` as the save), and
    drop the wiki-specific items for this skill — or state in SKILL.md
    that MEMORIES.md's wiki items apply only in wiki projects. Metric:
    shorter first-step reads; no wiki commands run from Python
    sessions.

### 3.2 Polish

- **3.2.1** The skill cannot be found by what it teaches
  - **3.2.1.1** Task and step: task 4, a user looks for a skill that
    covers property-based testing: `phronesis search hypothesis`.
  - **3.2.1.2** What the user sees (observed): `no match`, exit 0 —
    although item 2.9 (`SKILL.md:131`) teaches exactly that
    (it says to consider property-based tests with the `hypothesis`
    library). Search
    covers name, id, description, and category (SPEC item 3.4), and
    the new 2.0.0 description carries uv, pytest, ruff, and type
    hints — a search for `uv` does match — but not hypothesis or
    property-based.
  - **3.2.1.3** Why it is friction: recognition rather than recall
    (skill item 4.6): the catalog's discovery path cannot surface
    the skill by a technique it documents. The description was
    rewritten in this range, so the keyword set was a live decision.
  - **3.2.1.4** Severity: polish. Confidence: observed.
  - **3.2.1.5** Better design: either fold the teachable keywords into
    the description ("... property-based testing, coverage") or widen
    `search` to the SKILL.md body (a SPEC change; it changes every
    skill's discovery at once). Metric: search hit rate for technique
    words in a sample of owner queries.
- **3.2.2** The sectionize-markdown link breaks when the skill is
  installed alone
  - **3.2.2.1** Task and step: task 1, the agent follows the citation
    instruction and opens the linked convention
    (`SKILL.md:31`: `[sectionize-markdown](../sectionize-markdown/SKILL.md)`).
  - **3.2.2.2** What the user sees: the link is relative to a sibling
    skill folder. phronesis installs only the skill's own whitelisted
    files (the `builtin.json` `files` list: `*.md` under
    `python-tdd/`), so in a harness where sectionize-markdown is not
    installed the target does not exist. On this machine every layout
    I could inspect (~/.vibe/skills, ~/.claude/skills, and
    fiona-assistant's bundled `_skills/`) happens to hold both, so the
    break was not observed live.
  - **3.2.2.3** Why it is friction: a documentation link that dead-ends
    (skill item 5.4, item 4.10). The harm is small: the same sentence
    states the convention ("Every heading and list item is numbered"),
    so an agent does not need the target.
  - **3.2.2.4** Severity: polish. Confidence: likely (the layout gap is
    certain from the whitelist; the broken open was not reproduced).
  - **3.2.2.5** Better design: state the convention inline and cite
    the sibling skill by name rather than by relative path ("as the
    sectionize-markdown skill describes"), or ship the numbering
    convention in this skill's own text since it is three lines.

## 4. Friction map

### 4.1 Task 1: the python-tdd 2.0.0 skill text as the agent's interface

- **4.1.1** Steps before any code (the price of entry): read SKILL.md
  (326 lines), read MEMORIES.md once (173 lines, no entries —
  finding 3.1.3), read the project's `pyproject.toml`, lock file,
  and CI config (rule 0.4.1). Shortest reasonable path: the two skill
  reads are the design; the project reads are the "project before
  skill" rule working as intended — no finding.
- **4.1.2** The loop per behavior (rule 1.1 to 1.3): write one failing
  test → run it and read the failure → write the least code → run the
  whole suite → refactor → run the suite again. Three test runs per
  behavior at minimum; that is the discipline the skill sells, and it
  states it as steps, not prose. No finding.
- **4.1.3** Where the text breaks the walk:
  - **4.1.3.1** First red of a new module: rule 1.1.1 versus example
    6.1 — finding 3.1.1.
  - **4.1.3.2** Coverage read in a section-5 project: missing
    pytest-cov — finding 3.1.2.
  - **4.1.3.3** The citation link to sectionize-markdown may not
    resolve — finding 3.2.2.
- **4.1.4** Mandatory tools for a new project per the text: uv,
  pytest, ruff (rules E F I UP B SIM BLE PTH), mypy --strict or
  pyright, pre-commit or prek — plus, in practice, pytest-cov
  (finding 3.1.2). Every one is named with its command; none is
  hidden except that last.
- **4.1.5** Exit gate: the done checklist (8.1 to 8.5) is five
  checkable statements, each traceable to a numbered rule — a good
  contract between the skill and whoever reads the agent's report.

### 4.2 Task 2: how the CLI surfaces the new version

- **4.2.1** Shortest path: `phronesis show python-tdd` — one command
  prints the card with version 2.0.0, the wrapped new description, and
  an install hint (walked). `catalog`, `list`, `outdated`, and
  `catalog --json` all agree on 2.0.0 (walked; the JSON row carries
  `version: 2.0.0` with the full description).
- **4.2.2** Consistency of the written promises: README (HEAD) table
  row, SPEC item 3.3 sample table, and `skill/builtin.json` all show
  2.0.0 with the new description — they match the live output
  character for character. No finding.
- **4.2.3** The version source itself: the front matter is the only
  version (CONTRIBUTING: "no `version` anywhere: phronesis reads it
  live from the skill's SKILL.md"), and the tests changed in range
  now parse the bundled front matter directly, so a bump needs no
  test edits and drift is guarded — credit, section 5.

### 4.3 Task 3: the installed CLI and the repo disagree

- **4.3.1** What the user sees (observed): `~/.local/bin/phronesis
  --version` prints `phronesis 0.17.0` while the repo's `pyproject.toml`
  says 0.22.0 and the same command from the checkout venv prints
  0.22.0. The cause is that the pipx install is an editable install
  whose finder maps onto this checkout (`src/` and `skill/`), so the
  "installed" CLI serves HEAD behavior and HEAD skills under a stale
  version label — `phronesis show python-tdd` from the 0.17.0 command
  prints the 2.0.0 card.
- **4.3.2** This is plan.md item 15.2.6, filed on 2026-12-02 ("a
  checkout reports the wrong version... read the version from
  pyproject.toml when running from a checkout") and still live today.
  It predates the review range, so it is not counted in section 3;
  walked here because the task names it, and verified still
  reproducible.
- **4.3.3** Version-lookup errors (walked): `show python-ddd` → exit 2
  with `unknown skill 'python-ddd'; did you mean: python-tdd,
  builtin.python-tdd` (SPEC item 3.5, good recovery); `show '['` →
  exit 2 with `unknown skill '['; run 'phronesis search'`; search
  with no hits → `no match`, exit 0. No finding in range.
- **4.3.4** Out-of-scope observation, reported for the owner:
  `phronesis outdated python-tdd` → `phronesis: unrecognized arguments:
  python-tdd`, exit 2 — `outdated` takes no skill argument (SPEC
  section 7 gives `update [skill]` but none for `outdated`), and the
  argparse message does not say so. Pre-existing, unchanged in range.

### 4.4 Task 4: first-time user path, README and SPEC promises

- **4.4.1** Steps: read README's skill table (python-tdd 2.0.0, the new
  description) → `phronesis catalog` → `phronesis show python-tdd` →
  `install` hint at the bottom of the card. Every printed row matches
  the README promise (walked). No finding.
- **4.4.2** One gap the first-time user will hit, pre-existing and so
  not counted: `show` prints an install hint even when the skill is
  already installed (python-tdd is live in vibe and claude-code, not
  hermes — visible in `list` but not in `show`, SPEC item 3.6 as
  written). Open question 6.4.
- **4.4.3** Discovery by keyword: the new description matches `uv`,
  `pytest`, `ruff`, `type hints` — but not techniques the skill body
  teaches, like `hypothesis` — finding 3.2.1.

## 5. What works

- **5.1** The 2.0.0 rework is a step change for its real user. Against
  1.2.0's unnumbered prose ("No Inline imports allowed", emoji
  headers, no loop discipline), 2.0.0 gives numbered, citable rules
  (`python-tdd item 0.2`), a table of contents, an explicit
  red-green-refactor loop with "run it and read the failure", a
  worked example, an anti-patterns list, and a done checklist — the
  agent can be held to the text (skill items 4.6 and 4.10).
- **5.2** "The project before this skill" (rule 0.4): reading the
  project's own tooling first, with section 5 only as the default for
  gaps, is the right error prevention for a skill that will be loaded
  into other people's projects (skill item 4.5).
- **5.3** The loop's honesty rules: 1.1.2 (a test that never failed
  tests nothing), 1.5 (never loosen a test to pass code), and 1.7
  (report what you ran) target exactly the ways an agent cheats a TDD
  loop — the previous version had none of them.
- **5.4** Version surfacing is consistent end to end: catalog, show,
  list, outdated, and `catalog --json` all print 2.0.0, and the
  README/SPEC/builtin.json rows match the output (skill item 4.4).
- **5.5** The test guard from `652c39d`: `test_registry` parses the
  bundled SKILL.md front matter directly and checks the registry
  against it, so the next skill bump needs no test edits and
  SKILL.md-versus-code drift fails the gate — good hygiene for the
  "front matter is the only version" design.
- **5.6** The new description is written for discovery: it names the
  triggers ("any Python work — writing, changing, fixing, testing, or
  reviewing") and the tool keywords, and it wraps cleanly in the
  SPEC item 3.3 table at 80 columns (walked).
- **5.7** MEMORIES.md ships with the skill and is protected
  (`builtin.json` files entry), so the new read-first instruction has
  a real target after install, and a future update will not silently
  clobber owner entries (skill item 4.3).
- **5.8** Error paths behave: close matches for typos (did you mean:
  python-tdd), `no match` with exit 0, invalid regex rejected with
  the compile error, and the show card ends with a copy-paste
  install line (skill items 4.9 and 4.10).

## 6. Open questions

- **6.1** Findings 3.1.1 and 3.1.2 rest on this reviewer's reading,
  not on an observed agent session (skill item 9.2). One recorded
  session of an agent doing its first red in a new module, and one
  in a section-5-fresh project, would settle both; a doc-consistency
  check in the test gate would keep 3.1.1 settled.
- **6.2** When does python-tdd 2.0.0 reach released installs? The
  commit sits after the 0.22.0 release, and CONTRIBUTING keeps the
  skill version only in the front matter, so a pipx/uv-tool user
  sees 1.2.0 as `current` until the next phronesis release. The
  owner's live harnesses already hold 2.0.0 (installed from this
  checkout); the release cadence is his call, not a defect.
- **6.3** Plan item 15.2.6 (stale editable version label, verified
  still present in 4.3.1) is filed and awaiting its SPEC change; this
  round adds nothing to it.
- **6.4** Should `show` reveal installed state? Today the answer to
  "do I have it?" lives in `list`, one verb away, and `show`'s card is
  spec'd without it (SPEC item 3.6). A pre-existing design decision;
  worth revisiting only if the owner finds himself running install
  twice.
- **6.5** `outdated` takes no skill argument while `update` does
  (4.3.4) — a small asymmetry a user trips on once; a SPEC decision,
  not an accident.
- **6.6** The MEMORIES.md template issue (finding 3.1.3) is a
  memory-skill concern that likely affects every bundled skill
  instantiated from the wiki template, not python-tdd alone; the
  owner may prefer to fix the template once rather than each copy.

## 7. Outcome (2026-12-06)

The owner decided every finding; the fixes landed in the 0.23.0 tree
(see its CHANGELOG entry).

- **7.1** Finding 3.1.1 (red rule against the worked example): done.
  SKILL.md item 1.1.1 allows the missing-thing import or attribute
  error as the first red and lists the invalid reds; item 6.1 cites
  1.1.1. python-tdd 2.1.0.
- **7.2** Finding 3.1.2 (pytest-cov never installed): done. Item
  5.1.1 starts a new project with `uv add --dev pytest pytest-cov
  ruff mypy pre-commit`, and item 2.10.1 says to add pytest-cov when
  `--cov` is refused.
- **7.3** Finding 3.1.3 (wiki boilerplate in MEMORIES.md): done.
  - **7.3.1** The `memory` skill (1.1.0) and its template are
    project-neutral: they point to the project's or harness's own
    memory file, keep the change record in the file's own `version`
    and `updated`, and drop the wiki log and the save commands (the
    file lives in the harness's skill directory, not in a git repo).
  - **7.3.2** The copies for python-tdd, sectionize-markdown (1.2.1),
    and specification-writer were regenerated. `skill/fiona/` is
    untouched, because fiona is the wiki skill.
  - **7.3.3** `MEMORIES.md` is protected (add-only) on install, so an
    existing install keeps its old copy. The owner accepts this; it
    is noted in the CHANGELOG.
- **7.4** Finding 3.2.1 (not found by what it teaches): done for the
  description: "property-based testing (hypothesis), coverage" were
  added to the front matter, `skill/builtin.json`, the README table,
  and the SPEC sample row. Widening `search` to SKILL.md bodies:
  not done, owner decision: search stays catalog-only (SPEC item
  3.4.1).
- **7.5** Finding 3.2.2 (sibling link): done. python-tdd declares
  `dependencies: ["builtin.sectionize-markdown>=1.0.0"]` (SPEC
  section 16), as does memory, whose files also link to that skill.
  specification-writer already did. The relative links stay and now
  resolve. fiona is untouched.
- **7.6** The doc-consistency gate idea (3.1.1.5, open question
  6.1): done. A test checks that every exception class in example item
  6.1 is a valid red in rule 1.1.1 and that 6.1 cites 1.1.1 (SPEC item
  9.3.2). Open question 6.4 (`show` revealing installed state): done,
  `show` prints the `installed:` lines (SPEC item 3.6.1). Open question
  6.5 (`outdated` taking a skill argument): done, `outdated [skill]`
  (SPEC item 15.9.1).
- **7.7** Open question 6.6 (the template issue across skills): done
  once, in the template (item 7.3). Open questions 6.2 and 6.3 need no
  action.
