---
name: review-ux
version: 0.2.0
title: UX review 2026-12-06 - the table columns of catalog, search, show, and list
created: 2026-12-06
updated: 2026-12-06
type: summary
---

# UX review: the table columns of catalog, search, show, and list

<!-- toc-start: headings 2..6 -->

- [1. Summary](#1-summary)
- [2. Users, tasks, and method](#2-users-tasks-and-method)
- [3. Findings](#3-findings)
  - [3.1 Major](#31-major)
  - [3.2 Minor](#32-minor)
  - [3.3 Polish](#33-polish)
- [4. Friction map](#4-friction-map)
- [5. What works](#5-what-works)
- [6. Open questions](#6-open-questions)

<!-- toc-end -->

## 1. Summary

- **1.1** Verdict on the two proposals: **both are right for the
  core scan task, and each needs one design decision before it
  ships.** Hiding the source column cuts the row from 91 to
  exactly 80 columns, but the id's group is only a coincidence of
  the source today — the contract allows them to differ, so the
  change should also pin the contract (or show the source only
  when it differs). A dependencies column must hold the
  requirement *names*, not the pinned strings, with a defined
  wrap rule at narrow widths; the full pins stay in `show` and
  `--json`.
- **1.2** Top three findings:
  - **1.2.1** The table row is 91 columns wide at an 80-column
    terminal (finding 3.1.1) — the core scan task already wraps
    mid-row on the Pi console.
  - **1.2.2** The source column duplicates the id's group in
    every registered feed today, but SPEC item 3.3.3 says the id
    is a namespace that is NOT the source, and the feed
    validator does not enforce group equals source (finding
    3.1.2).
  - **1.2.3** In `list`, the source column is the only visible
    `untracked` marker (finding 3.2.2) — hiding it there needs a
    replacement.
- **1.3** Counts: 2 major, 3 minor, 2 polish.

## 2. Users, tasks, and method

- **2.1** User: the developer-admin of the skill chest, working
  in a terminal on the Raspberry Pi (80-column console is the
  realistic width) and over SSH, reading `catalog` to pick a
  skill to install and `list` to survey what is installed.
- **2.2** Tasks walked, 2026-12-06:
  - **2.2.1** Scan `catalog` and decide what to install (steps:
    `catalog`, read a row, run `show`).
  - **2.2.2** Check what an install will pull in (`show`).
  - **2.2.3** Survey installed skills and their dependencies
    (`list`).
  - **2.2.4** Unhappy path: a skill directory that phronesis
    does not track (untracked copy on disk) and a dependency
    warning after a write; find the state again in `list`.
- **2.3** Method: walked the real interface with the checkout
  venv (`.venv/bin/phronesis`, 0.24.0 code; the `Phronesis
  Version:` label still reads 0.23.0 from the stale editable
  dist-info — known, plan item 15.2.6) against the real feeds
  (`builtin`, `phronesis`) at COLUMNS 80 and 120, plus an
  isolated probe world (temp config, temp vibe home,
  `--harness vibe`) that produced the tracked-with-dependencies
  and untracked rows; nothing outside /tmp was written.
- **2.4** Read the contract and the renderer: SPEC items 3.3.1
  to 3.3.7 and 6.16 to 6.17, `formatting.py` (`format_list`,
  `requires_lines`), `cli.py` (`entry_row`, `tracked_row`,
  `untracked_rows`), and the feed validator `_valid_entry`
  (`sources.py`).
- **2.5** Heuristic review only; no real users were observed.
  Findings that depend on how the user scans are marked
  **Likely**.

## 3. Findings

### 3.1 Major

- **3.1.1** The table row is 91 columns at an 80-column terminal
  - **3.1.1.1** Task and step: scan `catalog` (2.2.1), at the
    Pi's realistic width.
  - **3.1.1.2** What the user sees now: the header row measures
    91 characters at COLUMNS=80 (22 name + 2 + 32 id + 2 + 7
    version + 2 + 13 category + 2 + 11 source including
    padding). On a real 80-column terminal every data row wraps
    mid-cell or clips; the description block below wraps at 80,
    so the row and its block disagree.
  - **3.1.1.3** Why it is friction: the scan task reads the row
    as one unit; a row that wraps mid-cell breaks it
    (heuristics 4.1, 4.8; checklist 5.12, output that cannot be
    read).
  - **3.1.1.4** Better design: the user's proposal is the
    cheapest cut — the source column (11 characters) brings the
    row to exactly 80. Severity Major, Observed.
- **3.1.2** Hiding the source column loses the origin unless the
  contract says the id group is the source
  - **3.1.2.1** Task and step: scan `catalog` (2.2.1), decide
    where a skill comes from.
  - **3.1.2.2** What the user sees now: in both registered
    feeds the source column repeats the id's group
    (`builtin.code-architect | builtin`,
    `phronesis.code-reviewer | phronesis`) — pure duplication,
    which is the case for hiding it. But SPEC item 3.3.3
    deliberately says the id is a namespace that is NOT the
    source (the winget `mozilla.firefox` pattern), and
    `_valid_entry` accepts a feed whose ids carry a different
    group (`acme.parser` served by a feed named `my-feed`). For
    such a feed the source column is the only origin signal;
    hiding it removes the information silently.
  - **3.1.2.3** Why it is friction: the proposal's premise ("the
    id already shows it") is true of the data today but not of
    the contract; shipping the change on the coincidence stores
    up a silent gap (heuristic 4.6; checklist 5.8, hidden
    essentials).
  - **3.1.2.4** Better design, pick one: (a) enforce id group
    equals source name in feed validation (a SPEC item 14.2.1
    change) so the id becomes self-describing and the column is
    redundant by contract — this matches the user's mental
    model and simplifies every view; or (b) keep the rule
    "source appears only when it differs from the id's group",
    which for every current feed hides it everywhere and shows
    it exactly when it carries information. Recommendation: (a).
  - **3.1.2.5** Severity Major, Likely (no divergence feed
    exists today to walk).

### 3.2 Minor

- **3.2.1** A requirements column cannot hold the pinned
  strings; it must be names with a fit rule
  - **3.2.1.1** Task and step: survey dependencies across rows
    (2.2.3), the user's second proposal.
  - **3.2.1.2** What the user sees now: `requires:` is a
    wrapped sub-line inside the description block, one to three
    lines below the name, so "which skills need what" requires
    reading every block. A column holding the full strings
    cannot exist at 80 columns: the longest real requirement
    (`builtin.specification-writer>=2.0.0`) is 35 characters,
    and after the proposal (a) the fixed columns already fill
    all 80.
  - **3.2.1.3** Why it is friction: the horizontal scan the user
    asks for needs one line per row; full pins make that
    impossible at the realistic width (heuristics 4.6, 4.8).
  - **3.2.1.4** Better design: a last column `requires` holding
    the dependency *names* only (`specification-writer`),
    comma-separated, sized to the width left after the fixed
    columns; when the names do not fit they wrap under the row
    aligned to the column start (the existing wrap machinery),
    and `...` marks a cut. The pinned strings stay where the
    detail decision happens: `show <skill>` (which already
    prints `requires:` and `also installs:`) and the `--json`
    rows. In `show` keep today's full `requires:` line — it is
    the detail view for one skill, and a names-only cell there
    would lose the pins with nothing gained.
  - **3.2.1.5** Severity Minor, Observed (the widths are
    measured; the scan benefit is Likely).
- **3.2.2** `list` loses its only untracked marker if the
  source column goes
  - **3.2.2.1** Task and step: the unhappy path (2.2.4) — spot
    that a skill directory is not tracked, so `update` will
    never touch it.
  - **3.2.2.2** What the user sees now: in `list` the source
    column carries state, not just origin: `untracked`,
    `unknown`, `mixed`. An untracked row shows a bare id
    (`stray`, no group), which hints at the state only to a
    trained eye; the word `untracked` says it. Hiding the column
    in `list` as-is removes the explicit marker (heuristic 4.1;
    checklist 5.3).
  - **3.2.2.3** Better design: the same show-on-difference rule
    of finding 3.1.2.4 covers it — `untracked`, `unknown`, and
    `mixed` never equal an id group, so those rows keep the
    word and clean tracked rows lose the column. With option
    (a) instead, `list` needs its own narrow status word (for
    example in the id cell: `stray (untracked)`).
  - **3.2.2.4** Severity Minor, Observed (walked in the probe
    world).
- **3.2.3** The `requires:` line sits in a different place in
  each table
  - **3.2.3.1** Task and step: compare a dependency in
    `catalog` (after the description) with the same skill in
    `list` (after the per-harness install lines).
  - **3.2.3.2** Why it is friction: the same fact appears at a
    different offset in each view (heuristic 4.4). The column
    of finding 3.2.1 unifies both, so this finding is folded
    into that change rather than fixed alone.
  - **3.2.3.3** Severity Minor, Observed.

### 3.3 Polish

- **3.3.1** Every table row ends in trailing whitespace
  - **3.3.1.1** `cat -A` shows `builtin  $`: the last cell is
    padded to the column width and never stripped. Copying a
    row into an editor or a script keeps the spaces.
  - **3.3.1.2** Better design: rstrip each row line when the
    row is assembled; nothing is lost because the column
    layout is per-render.
  - **3.3.1.3** Severity Polish, Observed.
- **3.3.2** The name column restates the id's tail
  - **3.3.2.1** Every row shows `code-architect |
    builtin.code-architect`: the name is a substring of the id,
    24 of the 91 characters restate it. Not a defect — the name
    is what the user reads first — but it is the widest cut
    left after the source column if the row must shrink
    further. Listed here so it is a decision, not an
    accident; see the open question 6.3.
  - **3.3.2.2** Severity Polish, Observed.

## 4. Friction map

- **4.1** Scan catalog (2.2.1): `catalog` -> read rows ->
  `show` the candidate.
  - **4.1.1** Breaks at "read rows": the 91-column row at
    COLUMNS=80 (3.1.1), the duplicated source (3.1.2), the
    hidden dependencies inside the description block
    (3.2.1).
- **4.2** Check what an install pulls in (2.2.2): `show` ->
  read `requires:` and `also installs:`.
  - **4.2.1** Clean today; keep the full `requires:` line in
    this verb (3.2.1.4).
- **4.3** Survey installed skills (2.2.3): `list` -> read rows
  and install lines -> find the dependencies.
  - **4.3.1** Breaks at "find the dependencies": sub-line
    offset differs from `catalog` (3.2.3), and the source
    column spend (3.1.1).
- **4.4** Unhappy path, untracked copy (2.2.4): notice the row
  -> understand phronesis will not update it.
  - **4.4.1** Works today only through the source column's
    word `untracked` (3.2.2); do not remove it without the
    replacement in 3.2.2.3.

## 5. What works

- **5.1** One table shape across `catalog`, `search`, `show`,
  and `list`: the columns, the 8-space detail block, and the
  wrap rules are identical, so learning one verb transfers to
  all (heuristic 4.4).
- **5.2** `NO_COLOR` is honored and color never carries the
  only signal: the `requires:` ids are green and the label dim,
  but the text is complete without them (checklist 5.9).
- **5.3** Every human view has a machine twin: the `--json`
  rows of `catalog` and `list` already carry `dependencies`,
  so truncating the human column loses nothing downstream
  (checklist 5.12).
- **5.4** `show` answers the install decision in one screen:
  table row, `requires:`, `installed:` lines, `also installs:`
  with the `--no-deps` escape, and the copy-pasteable install
  command (heuristics 4.6, 4.10).
- **5.5** The version column never wraps and the `-` for
  unknown (uncached) dependencies is an honest unknown, not a
  fake zero.

## 6. Open questions

- **6.1** Contract decision for 3.1.2: enforce id group equals
  source name (option a), or show the source only on
  difference (option b)? Option a is the recommendation; it
  is a SPEC change that touches feed validation and two SPEC
  items (3.3.3, 14.2.1), so it is the owner's call.
- **6.2** Do the pinned versions need a home in the many-row
  views (`catalog`, `list`), or is `show` plus `--json`
  enough? The recommendation assumes enough; a user study
  would watch whether anyone debugs a pin from `catalog`
  alone.
- **6.3** If the row must shrink further after 3.1.1 (say a
  future column), does the name column go, or the category?
  Not needed for this change; noted so the next cut is a
  decision (3.3.2).
- **6.4** Should `search` also gain a `--requires <id>`
  filter (find every skill that needs `sectionize-markdown`)?
  The column makes the question natural; today only `--json`
  plus a script answers it.
