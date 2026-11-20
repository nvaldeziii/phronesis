# phronesis specification

How this repository is laid out, what the CLI does, and the rules for
maintaining it. This file alone is enough to rebuild the tool: it
states every observable behavior. Change this file first when the
behavior changes, then change the code and the tests to match.

<!-- toc-start: headings 2..6 -->

- [1. Purpose](#1-purpose)
- [2. Layout](#2-layout)
- [3. Command line](#3-command-line)
- [4. Skill registry and front matter](#4-skill-registry-and-front-matter)
- [5. Harnesses](#5-harnesses)
- [6. Install and project](#6-install-and-project)
- [7. Update](#7-update)
- [8. State file](#8-state-file)
- [9. Quality gates](#9-quality-gates)
- [10. Packaging](#10-packaging)
- [11. Implementation plan](#11-implementation-plan)
- [12. Release](#12-release)
- [13. Tab-completion init](#13-tab-completion-init)
- [14. Sources](#14-sources-planned---not-implemented)

<!-- toc-end -->

## 1. Purpose

- **1.1** Every heading and list item has a stable id. Cite an item as
  `SPEC item 3.7.1`. New items get the next free number; numbers of
  removed items are not reused.
- **1.2** phronesis is a repository of skills: self-contained
  `SKILL.md` instruction packages. The CLI lists them, and installs
  them into an agent harness such as Vibe:

```text
phronesis                     apt-style usage block (SPEC item 3.10)
phronesis catalog             list every bundled (builtin) skill
phronesis search <regex>      regex search over name, description, category
phronesis show <skill>        one skill card plus an install hint
phronesis install <skill>     install the skill globally
phronesis uninstall <skill>   remove the skill again
phronesis update [skill]      update every installed skill, or one
phronesis list                list every installed skill, tracked or not
phronesis source add <ref>    add a source feed (SPEC section 14, planned)
phronesis source edit         edit the sources file in your editor
phronesis --init              register tab completion (section 13)
```

- **1.3** The tool is a pip or pipx package (section 10); after
  `pipx install phronesis` the command `phronesis` is on `PATH` with the
  skills bundled inside the wheel.
- **1.4** Harnesses are modular: the CLI knows only the harness
  interface (section 5); each harness knows where that agent keeps its
  skills. Adding a harness adds one class and one registry entry; no
  other file changes.
- **1.5** The software may crash on bad input; no broad except hiding
  defects (python-tdd skill item 0). The one dependency policy: reuse
  first (daedalus SPEC item 1.5); today the dependencies are PyYAML
  (front matter) and argcomplete (completion, guarded import).

## 2. Layout

- **2.1** Repository tree:

```text
phronesis/
├── src/
│   └── phronesis/            # The CLI package
│       ├── __init__.py        # Package version, REPO_ROOT
│       ├── __main__.py        # python -m phronesis
│       ├── cli.py             # Parser, list, install, update, dispatch
│       ├── registry.py        # Skill dataclass, bundled SKILLS, front matter
│       ├── harnesses.py       # Harness interface, HARNESS_REGISTRY, vibe harness
│       ├── state.py           # installed.json load, save, record
│       ├── completions.py     # Completion candidates for argcomplete
│       └── formatting.py      # Table cells, wrapping, colors
├── test/                      # pytest suite, one module per source module
├── skill/                     # One directory per skill; ships as package data
│   └── <name>/
│       ├── SKILL.md           # required front matter file
│       └── <support files>    # templates, rules, scripts (optional; all ship)
├── publish.py                 # Release guards, build, twine check/upload (section 12)
├── MANIFEST.in                # Ships skill/ in the sdist
├── autotest.py                 # Every repo check, single entry point
├── SPEC.md                     # This file
├── README.md, CONTRIBUTING.md, LICENSE
├── pyproject.toml, requirements.txt
└── dist/                      # Build artifacts, gitignored
```

- **2.2** The skills ship through the package as
  `phronesis._skills` mapped to the repository folder `skill/`
  (SPEC item 10.3), so the registry resolves the same paths from a
  checkout and from an installed package (daedalus `_library` pattern).

## 3. Command line

- **3.1** The grammar is the package-manager style of winget/apt: a
  subcommand verb followed by its arguments; the `source` verb
  nests one level deeper (SPEC item 3.1.2). Available verbs:
  `catalog`, `search`, `show`, `install`, `uninstall`, `update`,
  `list`, `source`. A bare `phronesis` with no verb prints
  the apt-style usage block and exits 0 (SPEC item 3.10); the
  catalog listing lives in the `catalog` verb (SPEC item 3.1.1).
  Any other first word is an unknown command: exit 2 with the
  known verbs on stderr.
  - **3.1.2** `phronesis source <sub>` manages the source feeds
    (the winget `winget source ...` grammar): `source add <ref>`
    (SPEC item 14.6, planned) and `source edit` (SPEC item 14.8,
    shipped). The flat 0.9.x forms `edit-source` and `add-source`
    are retired, and like the SPEC item 3.2 flag forms not
    aliases: they exit 2 as unknown commands.
  - **3.1.1** `phronesis catalog` lists every bundled (builtin)
    skill with the SPEC item 3.3 table; it takes no arguments.
- **3.2** The old flag forms (`<skill> --install`, `--update`,
  `--uninstall`, `-l` / `--list`, bare `<category>` filtering) were
  removed with the package-manager refactor and are not aliases:
  they exit 2 as unknown commands.
- **3.3** Listing format (`catalog`, `search`, `show`):
  - **3.3.1** First line `Phronesis Version: <version>`. When at
    least one skill is listed, a blank line and the table follow.
  - **3.3.2** The table has a header row `skill`, `id`,
    `version`, `category`, `source`, then a rule row of `-` per
    column.
    Columns are left-aligned, padded to the widest cell (header
    included), and separated by two spaces. The `version` column
    is at least 7 wide.
  - **3.3.3** One row per skill, sorted by name. `id` is the
    skill's unique id `<group>.<name>`, a namespace that is NOT
    the source (the winget `mozilla.firefox` pattern; SPEC items
    3.11.1, 6.17.1); bundled skills use the group `builtin`, a
    coincidence with the source name. `version` is the front
    matter version, `category` the front matter category,
    `source` the origin (where the skill came from: `builtin`;
    SPEC section 14 extends this).
  - **3.3.4** Under each row the description is wrapped to the
    terminal width (at least 40 columns; 80 when the width cannot
    be read), every line indented by 8 spaces. Long words and
    hyphenated words are not split.
  - **3.3.5** Color like daedalus: when enabled, the padded name
    cell is green (`ESC[32m`), the version cell yellow (`ESC[33m`),
    the category cell bright blue (`ESC[94m`), the source cell
    plain, each colored cell followed by `ESC[0m`. Enabled when
    `NO_COLOR` is unset or empty and either `FORCE_COLOR` is
    non-empty or stdout is a terminal; a non-empty `NO_COLOR`
    wins.

```text
Phronesis Version: 0.7.0

skill        id                 version  category     source
-----------  -----------------  -------  -----------  -------
python-tdd   builtin.python-tdd  1.2.0    development  builtin
        Minimalist TDD architect for Python work
```

- **3.4** `phronesis search <regex>`: a case-insensitive `re.search`
  over each bundled skill's concatenated name, id, description,
  and category; the matches render as the SPEC item 3.3 table. Without
  a pattern, every bundled skill matches (same as `catalog`).
  An invalid regex exits 2 with the compile error in the message.
  No match prints `no match` and exits 0.
- **3.5** In `install` and `show`, a word that names no bundled
  skill exits 2 with close matches on stderr (up to 3 candidates,
  similarity at least 0.6); the same holds for a word that names
  no tracked installation in `update` and `uninstall`.
- **3.6** `phronesis show <skill>` prints the one-row table for
  that skill, then a blank line and
  `install: phronesis install <skill>`.
- **3.7** `-h` / `--help` prints the argparse rendering of the
  parser; `--version` prints the installed distribution version;
  when the metadata is missing, the version falls back to the
  checkout `pyproject.toml`, else `unknown`. The installed command
  is the entry point `phronesis = phronesis.cli:main`;
  `python -m phronesis` works the same.
- **3.8** Shell completion uses argcomplete and is off when the
  package is not installed (guarded import). The completion
  candidates are the subcommand verbs, the `source` sub-verbs
  (`add`, `edit` - SPEC item 3.1.2), the `--harness` choices,
  and the flags (`--version`, `--init`, `--bashrc`, `--dry-run`,
  `-f` / `--force`, `--project`, `--source`; SPEC item 3.8.2 for
  its values).
  - **3.8.1** Skill names are deliberately not completed on any
    argument: the catalog can grow large once sources exist (SPEC
    section 14), and `search` is the discovery path (owner request
    2026-11-20). Typing `<verb><TAB>` completes verbs and flags
    only.
- **3.9** `phronesis list` (SPEC items 6.16 to 6.17) prints one row
  per installation; its table reuses the SPEC item 3.3 columns,
  and the line under each row is the installed skill directory
  path, wrapped and indented like a description.
- **3.10** A bare `phronesis` (no verb) prints the apt-style
  usage block on stdout and exits 0:
  the line `phronesis <version> (<N> skills)`, then
  `Usage: phronesis [options] <verb> [<args>]`, a blank line, a
  one-paragraph description of the tool, a blank line, and
  `Most used verbs:` followed by one indented line per verb in
  grammar order, each `<verb> - <one-line summary>`:
  `catalog`, `search`, `show`, `install`, `uninstall`, `update`,
  `list`, `source`. The block ends with the
  `phronesis <verb> --help` hint and the `phronesis --init` tab
  completion hint. The text is plain (no colors).
  - **3.8.2** The `--source` flag of `install` (SPEC item 3.11.2)
    completes the registered source names; until SPEC section 14
    ships the only candidate is `builtin`.
- **3.11** `install` takes one skill word and an optional
  source: `install <id-or-name> [--source <source>]`. The id
  identifies the skill; the source names its origin, and the two
  are independent (SPEC item 3.3.3).
  - **3.11.1** An id word (`builtin.memory`, the SPEC item 3.3.3
    `<group>.<name>`) splits at the first dot into group and
    name; a bare word is a plain skill name in the default
    group. Today the only group is `builtin`, so a bare word and
    its id resolve to the same bundled skill:
    `install memory` == `install builtin.memory`.
  - **3.11.2** `--source <name>` selects the origin source -
    where to look a bare name up - one of the registered source
    names (SPEC item 14.1); an unknown source exits 2 with
    `unknown source <name>`. Without it, a name resolves across
    every registered source, colliding names resolving by the
    SPEC item 14.4 registration order (builtin wins). An id word
    names the skill, not the source, so a group prefix never
    implies one: `install builtin.memory` and
    `install memory` name the same skill inside the builtin
    feed, and `install mozilla.firefox-skill` works once a
    registered feed carries that id.
  - **3.11.3** A word that names no catalog entry exits 2 with
    the SPEC item 3.5 close matches over the ids and names of
    every registered source.

## 4. Skill registry and front matter

- **4.1** A skill is one directory under `skill/` named after the
  skill, containing a single required file `SKILL.md`. Support files
  may follow later; the whole directory is copied on install.
- **4.2** `SKILL.md` starts with a `---` fenced YAML header with the
  required keys `name`, `version`, `description`, `category`.
- **4.3** `name` equals the directory name; `version` is `x.y.z`;
  `category` is a lowercase kebab label `^[a-z][a-z0-9-]*$`.
- **4.4** The registry loads every bundled skill at import time by
  scanning `phronesis._skills/*/SKILL.md` through
  `importlib.resources` and parsing the front matter; a malformed
  skill raises at import, so tests and CI catch it immediately.
- **4.5** Skills cached in `SKILLS: dict[str, Skill]` keyed by name;
  `Skill` carries name, version, description, category, and the source
  directory path.
- **4.6** Every category in use is offered by completion and by the
  `<category>` word (SPEC items 3.1, 3.8).
- **4.7** Every bundled skill ships a `MEMORIES.md` memory template
  beside its `SKILL.md` (the pattern of the `memory` skill, with the
  skill's name substituted). The installed `MEMORIES.md` is maintained
  locally; the bundle only provides the starting template, and its
  protection comes from the builtin feed's `protected` tag (SPEC
  items 6.8, 14.2.1) - nothing is hardcoded. autotest enforces the
  file's presence (SPEC item 9.3).
- **4.8** `lenient_frontmatter` is a reader for text that is not the
  CLI's own: a `---` fenced YAML mapping, and it returns that
  mapping (or `None` when the text is not one). No key is
  required and nothing is validated against SPEC item 4.3; only
  the untracked scan of `phronesis list` uses it (SPEC item
  6.16). Everything that writes or removes - `install`, `update`,
  `uninstall` - keeps the strict item 4.2 contract, so phronesis
  never overwrites or deletes a skill it cannot fully understand.

## 5. Harnesses

- **5.1** A harness is a class with `name` and two locations:
  `global_dir()` for the machine-level skill directory, and
  `project_dir(cwd)` for the project-level skill directory.
- **5.2** `HARNESS_REGISTRY: dict[str, Harness]` maps names to instances;
  `--harness <name>` picks from it. Unknown harness exits 2 with the
  available names on stderr.
- **5.3** `--harness` defaults to `vibe`; the default can change when
  more harnesses arrive, never silently in a patch release.
- **5.4** The `vibe` harness targets Mistral Vibe:
  - **5.4.1** `global_dir()` is `~/.vibe/skills`.
  - **5.4.2** `project_dir(cwd)` is `<cwd>/.vibe/skills`.
  - **5.4.3** Skills install as `<dir>/<name>/SKILL.md`; Vibe
    discovers global skills in `~/.vibe/skills` and project skills in
    the project's `.vibe/skills`.
- **5.5** A new harness adds one class and one `HARNESS_REGISTRY` entry;
  the CLI, table, tests, and state file do not change.

## 6. Install and project

- **6.1** `phronesis install <skill>` copies the whole skill
  directory from the bundle into `harness.global_dir()/<name>/`;
  `--project` copies into `harness.project_dir(cwd)/<name>/`. Parent
  directories are created. The word must name one bundled skill -
  as a bare name or as its id, with the optional `--source`
  of SPEC item 3.11 (SPEC item 3.1).
- **6.2** Every install drafts its plan before writing anything. One
  draft line to stdout for the selected skill:
  `would install <name> <version> (<harness>, <scope>) -> <path>`
  when the target `SKILL.md` does not exist;
  `would update <name> <installed> -> <version> (<harness>, <scope>)
  -> <path>` when it exists at a different version (the update
  path, detected instead of a blind overwrite); and
  `<name> <version> is already up to date (<harness>, <scope>)`
  when it exists at the bundled version - those skills are left
  untouched, do not count toward `<N>`, and are never asked about.
  Then the CLI asks once on stderr and reads the answer from stdin:
  `proceed with <N> install(s)? [Y/n]`
  - **6.2.1** `y`, `Y`, `yes`, or an empty answer (the default)
    runs the whole plan.
  - **6.2.2** Any other answer, or end of stdin, prints `aborted`
    and exits 0: no target, no state entry, nothing written.
  - **6.2.3** `--force` (or `-f`) skips the prompt and runs the
    plan; the draft is still printed. What the draft classifies as
    up to date stays untouched even with `--force` (SPEC item 6.8
    protects `MEMORIES.md` on the update path the same way).
- **6.3** After every confirmed install or overwrite the state file
  records the entry (section 8).
- **6.4** Success prints one line to stdout per planned skill: for a
  new plan
  `installed python-tdd 1.2.0 (vibe, global) -> /home/me/.vibe/skills/python-tdd/SKILL.md`,
  for the update path the SPEC item 7.2 line
  `updated python-tdd 1.0.0 -> 1.2.0 (vibe, global)`.
- **6.5** A skill that is not bundled exits 2 with close matches
  (SPEC item 3.5).
- **6.6** `phronesis uninstall <skill>` removes the harness
  target directory `harness.global_dir()/<name>/`, or the project one
  with `--project`. A safety guard runs first: the directory must hold
  a `SKILL.md` whose front matter parses and whose `name` equals the
  directory; anything else is refused with exit 2 and nothing is
  deleted. The skill does not need to still be bundled (SPEC item 8.3).
- **6.7** After a successful removal the matching state entry
  `(name, harness, scope)` is dropped (SPEC item 8.3), and one line is
  printed: `removed <name> <version> (<harness>, <scope>) -> <path>`.
  A missing state entry does not fail the removal.
- **6.8** Files are protected or unprotected by the feed entry,
  never by a hardcoded name: a protected file (SPEC item 14.2.1
  tag) is add-only on install and update both - copied when the
  target has none, left untouched when it has one, because the
  file is maintained locally and holds machine-specific entries.
  A differing incoming protected file goes through the one
  skip-or-overwrite prompt (SPEC item 6.18). `--force` does not
  change this. Unprotected files overwrite freely.
- **6.9** Uninstall removes the whole skill directory minus the
  protected files: when the target holds a file matching a
  `protected` pattern recorded in the state entry (SPEC item
  8.2), one skip-or-overwrite prompt (SPEC item 6.18) runs
  before anything is deleted. `skip` removes every other file,
  keeps each protected one behind in the (now untracked)
  directory, and prints `kept <relpath> -> <path>` after the
  removal line; `overwrite` removes the whole tree with the
  protected files in it. An install with no recorded patterns -
  untracked installs and state entries written before 0.16.0 -
  has nothing protected and removes whole. A kept directory
  reinstalls cleanly and dies on the next `overwrite` answer,
  or by hand.
- **6.13** When the selected skill is already up to date, the run
  prints the SPEC item 6.2 up-to-date line, then `nothing to
  install`, and exits 0 without prompting (install-side mirror of
  SPEC item 7.8).
- **6.14** Draft lines are colored when colors are enabled, with the
  SPEC item 3.3.5 enabling rules (a non-empty `NO_COLOR` wins over
  `FORCE_COLOR`; off for a non-terminal stdout): the skill name
  green (`ESC[32m`), the proposed version yellow (`ESC[33m`), the
  already installed version bright blue (`ESC[94m`) for emphasis.
  Off means plain text. The `installed`/`updated` success lines
  (SPEC items 6.4, 7.2) stay plain.
- **6.15** The `update` draft lines (SPEC item 7.1) are colored by
  the same rule: name green, recorded version bright blue,
  bundled version yellow.

- **6.16** `phronesis list` prints one row per installation (SPEC
  item 3.9): every entry from the state file (tracked), plus every
  untracked installation - each registered harness's
  `global_dir()` and `project_dir(cwd)` are scanned (SPEC item
  6.16.1) for directories whose `SKILL.md` holds a `---` fenced
  YAML mapping (a lenient read of the front matter: only a mapping
  with a `name` that equals the directory is required - harness
  skills written outside the phronesis contract, for example
  without `category`, are installations too), and whose
  `(name, harness, scope)` has no state entry. A missing
  `version` cell shows `unknown`, a missing `category` cell `-`.
  The table reuses the SPEC item 3.3 columns, with `id` per SPEC
  item 6.17.1; the line
  under each row is the installed skill directory path. With
  nothing installed it prints `nothing installed` and exits 0.
  - **6.16.1** The scan deduplicates by resolved directory path:
  when `project_dir(cwd)` resolves to the same directory as a
  earlier-scanned root - for example running `list` from the home
  directory, where the vibe harness's project and global skill
  directories coincide - that directory is scanned once, under the
  scope that saw it first (global), and cannot produce a duplicate
  row.
- **6.17** The `source` column: the recorded source of the state
  entry (SPEC item 14.5; `builtin` for legacy entries recorded
  before 0.11.0), `unknown` for a tracked entry whose skill is in
  no registered feed, `untracked` for an install found on disk
  with no state entry. The catalog tables (`catalog`, `search`,
  `show`) show each entry's feed name.
  - **6.17.1** The `id` column (SPEC item 3.3.3) of a list row:
  a bundled installation shows its `<group>.<name>` id
  (`builtin.python-tdd`); a tracked entry whose skill left the
  bundle, and an untracked install, have no known group, so
  their id is the bare skill name (`ghost`, `homemade`).
- **6.18** When an action would wipe a kept protected file -
  SPEC item 14.2.1 for the feed side, SPEC item 8.2 for the
  state side - the run asks once on stderr and reads the answer
  from stdin:
  `<name>: <context> [s]kip or [o]verwrite? (skip)`
  - **6.18.1** `o` / `overwrite` is the only wiping answer; every
    other answer, `--force`, and end of stdin keep the file. No
    unattended run ever wipes a protected file.
  - **6.18.2** On install and update the prompt fires only when
    the incoming protected file differs in content from the kept
    one (SPEC item 6.8); on uninstall it fires when the target
    holds any file matching the entry's recorded protected
    patterns (SPEC item 6.9).

## 7. Update

- **7.1** `phronesis update [skill] [-f]` loads the state file and drafts one
  line per record before writing anything: `would update <name>
  <old> -> <new> (<harness>, <scope>)`, or `would reinstall <name>
  <version> (<harness>, <scope>)` when the recorded path is missing
  (SPEC item 7.3). Then it asks once on stderr and reads the answer
  from stdin: `proceed with <N> update(s)? [Y/n]` with the same
  ruling as installs (SPEC items 6.2.1 to 6.2.3: the default is yes,
  anything else or end of stdin aborts with nothing written, and
  `-f` / `--force` skips the prompt; the draft is still printed).
- **7.2** After confirmation, per entry: copy the bundled directory
  over the recorded path, print
  `updated python-tdd 1.0.0 -> 1.2.0 (vibe, global)`, and record the
  new version in the state.
- **7.3** Entries whose local file is missing are reinstalled the same
  way, so `phronesis update` also repairs a broken tree.
- **7.4** Entries whose skill is no longer bundled print a warning to
  stderr and are kept; the exit code stays 0.
- **7.5** When the state file records nothing, `phronesis update` prints
  `nothing installed` and exits 0.
- **7.6** `phronesis update` never overwrites a kept protected
  file: it adds the incoming copy only when the file is missing,
  and prompts (SPEC item 6.18) when the two differ in content
  (SPEC item 6.8).
- **7.7** A copy also heals legacy state: a nested
  `<name>/<name>/` directory left inside the skill target by a
  pre-0.3.0 update that nested its copy is removed on the next
  install or update of that skill.
- **7.9** An entry whose recorded version equals the live version
  of its fetched skill, with its installed file present, prints
  `<name> <version> is already up to date (<harness>, <scope>)`
  and is skipped - like the SPEC item 6.2 up-to-date line, it is
  never copied and never asked about. When no entry remains to
  update or reinstall, the run prints `nothing to update` (the
  SPEC item 7.8 wording) and exits 0 without prompting.
- **7.8** When the state file records entries but none names a
  bundled skill, `phronesis update` prints the SPEC item 7.4 warnings, then
  `nothing to update`, and exits 0 without prompting: there is no
  plan to confirm.

## 8. State file

- **8.1** The CLI keeps one JSON state file per machine at
  `<config>/phronesis/installed.json`, where `<config>` is
  `%APPDATA%` on Windows and `$XDG_CONFIG_HOME` else `~/.config`
  elsewhere. `$PHRONESIS_CONFIG` overrides the location wholesale for
  tests and unusual setups.
- **8.2** The file is a JSON object holding a `skills` list; each
  entry has `name`, `version`, `harness`, `scope`, `path`, and
  `installed` (an ISO date), plus (since 0.11.0) the `source`
  feed name and the `id`, and (since 0.16.0) the `protected`
  pattern list copied from the feed entry (SPEC item 14.2.1) -
  the uninstall guard runs on the recorded patterns, not on
  any hardcoded name (SPEC item 6.9):

```json
{
  "skills": [
    {
      "name": "python-tdd",
      "version": "1.2.0",
      "harness": "vibe",
      "scope": "global",
      "path": "/home/me/.vibe/skills/python-tdd/SKILL.md",
      "source": "builtin",
      "id": "builtin.python-tdd",
      "protected": ["MEMORIES.md"],
      "installed": "2026-11-19"
    }
  ]
}
```

- **8.3** An entry is unique by `(name, harness, scope)`: reinstalling
  updates the entry instead of appending a new one. The `path` is the
  absolute `SKILL.md` path; `scope` is `global` or `project`.
- **8.4** `phronesis uninstall` drops the matching entry (SPEC item
  6.7);
  a state entry whose files were removed by hand is reinstalled by
  `phronesis update` (SPEC item 7.3).

## 9. Quality gates

- **9.1** `autotest.py` is the single entry point and runs every check
  in parallel; any check failing fails the run (exit 1).
- **9.2** `sanity`, `python_syntax`, `pycodestyle`, `shellcheck`,
  `frontmatter`, and `markdown` cover every script and markdown file
  in the repository as in the daedalus spec.
- **9.3** `frontmatter` requires the SPEC item 4.2 keys, checks the
  SPEC item 4.3 formats on every `skill/<name>/SKILL.md`, and fails
  when a skill directory lacks `MEMORIES.md` (SPEC item 4.7).
- **9.4** `pytest` runs the suite from `test/` in a subprocess with
  coverage over the `phronesis` package and fails under 75 percent.
- **9.5** `requirements.txt` pins the check dependencies and the test
  dependencies; the runtime dependencies live in `pyproject.toml`
  (SPEC item 10.2).
- **9.6** The markdown check configures md025's `front_matter_title`
  search with a pattern that never matches, so a `title` key in
  skill front matter is not an implicit second top-level heading;
  a genuine duplicate h1 still fails the check.

## 10. Packaging

- **10.1** src layout: the package lives at `src/phronesis/`, the
  console script is `phronesis = phronesis.cli:main`, the wheel
  requires Python 3.11 or newer.
- **10.2** Runtime dependencies: `pyyaml`, `argcomplete`.
- **10.3** The `skill/` folder ships as package data: the distribution
  maps the package `phronesis._skills` to the repository folder
  `skill/` with every file included, so the registry sees the packaged
  skills through `importlib.resources` (SPEC item 2.2).
- **10.4** Build backend is setuptools; a checkout can run
  `python -m pip install -e .` and the CLI stays identical to the
  installed one.

## 11. Implementation plan

- **11.1** `registry.py` first: front matter parsing, `Skill`, and the
  SKILLS scan; unit tested alone.
- **11.2** `state.py`: the JSON load, save, and record logic with
  roundtrip tests.
- **11.3** `harnesses.py`: the interface and the vibe harness, tested
  against empty temporary home and project directories.
- **11.4** `formatting.py` and `completions.py`: the table rendering
  and the completion candidate functions, tested as pure functions.
- **11.5** `cli.py` last: parser, dispatch, install, and update wiring
  the parts above; end to end tests through `main(argv)`.
- **11.6** The implementation order is bottom up so every layer has a
  test before its consumer exists.

## 12. Release

- **12.1** `publish.py` at the repository root releases the package to
  PyPI, ported from daedalus `python/src/publish/publish.py`: guards,
  a chained sdist to wheel build, `twine check`, and with `--upload`
  a twine upload of exactly this version's two artifacts. It is run
  from the checkout (`.venv/bin/python publish.py [--upload]`); the
  state of the tree is the source of truth.
- **12.2** Guards, each stopping before anything is built: no
  `pyproject.toml` beside the script is exit 2; a dirty working tree
  is exit 3; a HEAD whose tags do not include `v<version>` is exit 4
  with the tags it actually carries printed; missing
  `python -m build` or `python -m twine` is exit 5 with the
  `pipx inject phronesis build twine` hint; a version already on PyPI,
  or a PyPI that cannot be reached, is exit 6 (never publish blind).
- **12.3** The tag guard lists the tags on HEAD and accepts
  `v<version>` among them, so the `stable` and `latest` roller tags
  on the same commit never trip it.
- **12.4** Build failure is exit 7; a `twine check` complaint (for
  example a README that will not render) is exit 8. Without
  `--upload` the run ends there with exit 0 and prints the command
  that would upload.
- **12.5** `--upload` runs `python -m twine upload` over exactly
  `dist/<name>-<version>.tar.gz` and the matching wheel, never
  `dist/*`: upload failure is exit 9. Credentials are never handled
  by the script: twine prompts or reads `~/.pypirc` (username
  `__token__` with a PyPI API token).
- **12.6** A published version is immutable (guard item 12.2, exit 6).
  To change anything, including the README that PyPI renders, bump
  the version in `pyproject.toml`, commit, tag, and release again
  (daedalus SPEC item 9.8 practice).
- **12.7** The README that ships must use absolute links to the
  repository web UI: PyPI resolves relative links against the
  project page and they break (`pypi.org/project/phronesis/<v>/...`),
  found at 0.1.0. Links target `src/branch/master` on the repository
  server; markdown anchors (`#...`) stay relative and keep working.
- **12.8** `MANIFEST.in` ships `skill/` in the sdist; the wheel
  carries the skills as `phronesis._skills` package data (SPEC item
  10.3); `dist/` is build output, gitignored, and never committed.
- **12.9** Release tags: `v<version>` on the release commit, and the
  `stable` and `latest` roller tags moved onto the same commit
  (`git tag -f ...` plus `git push -f origin stable latest`).
- **12.10** Release tooling dependencies (`build`, `twine`) live in
  `requirements.txt` (SPEC item 9.5); the wheel's runtime
  dependencies stay minimal (SPEC item 10.2).

## 13. Tab-completion init

- **13.1** `phronesis --init [--bashrc <path>] [--dry-run]` enables
  argcomplete tab completion for the phronesis command in the user's
  shell (daedalus `init` pattern). Installing phronesis (pipx, pip,
  editable) never touches the shell: completion stays dormant until
  the shell evaluates `register-python-argcomplete phronesis`, and
  this command performs that registration so the one-time setup is
  one command (SPEC item 3.8).
- **13.2** The hook is one managed block appended to the target file:

```text
# BEGIN phronesis init: argcomplete
eval "$('<path to register-python-argcomplete>' phronesis)"
# END phronesis init: argcomplete
```

- **13.3** `register-python-argcomplete` is located first in the
  directory of the running interpreter (`sys.executable`'s folder: a
  pipx venv, a checkout `.venv`, and a system install all put it
  beside python), then on `PATH` via `shutil.which`. Neither is
  found: an error is logged with the interpreter path and the run
  exits 3 (argcomplete is a declared dependency, SPEC item 10.2).
- **13.4** Target file: `--bashrc <path>`, default `~/.bashrc`.
  Existing content is preserved verbatim; the block is appended at
  the end with a blank line before it when the file is non-empty.
- **13.5** Idempotent: when the target already holds the begin
  marker, the run prints `already enabled`, writes nothing, and
  exits 0.
- **13.6** On registering, the command prints the target file and
  how to activate it now (`exec bash` or a new shell); it never
  re-executes the shell itself.
- **13.7** `--dry-run` prints the block and the target, creating or
  appending nothing, and exits 0; an already-enabled dry run prints
  that instead.
- **13.8** On Windows (`os.name` not `posix`), nothing applies: a
  notice is printed (completion is bash/zsh only) and the run exits
  0 without touching any file. When `$SHELL` names zsh and
  `--bashrc` was not passed, a warning logs the two `bashcompinit`
  lines bash compatibility needs; the target is still written as
  asked.
- **13.9** `--bashrc` or `--dry-run` without `--init` exits 2 with a
  usage error on stderr; the flags have no meaning on any other
  form. `--init` runs and exits before any other dispatch, after
  `--version`.
- **13.10** Only the target file is ever written (SPEC item 13.2
  block, SPEC item 13.4 target). No package installs, no system
  files.

## 14. Sources (planned - not implemented)

This section shipped with 0.11.0 (2026-11-20, owner request):
one uniform source-feed pipeline serves every verb, builtin
included (the winget model, where the community repository is
itself just a source the client can remove). `source remove`
(SPEC item 14.6) stays planned, and feed entries may not carry a
`version` key (14.2.1). Everything else described here is real
behavior with tests.

- **14.1** One pipeline: every skill comes from a source feed.
  phronesis never reads the packaged `phronesis._skills` tree
  directly; it reads feeds, and the bundle is a feed - the
  `builtin` source, packaged inside the wheel and registered by
  default. A machine whose sources file is missing behaves as if
  it held exactly the default of SPEC item 14.1.1 (the implicit
  default; `source edit` materializes it, SPEC item 14.8); an
  empty `sources` list behaves the same - turning builtin off
  means deleting its row, not emptying the file.
  Registered sources live in `sources.json` under the phronesis
  config directory (SPEC item 8.1):
  - **14.1.1** Default content, materialized by `source edit`
    when it creates the file (since 0.11.0):
    `{"sources": [{"name": "builtin", "ref": "builtin://"}]}`
  - **14.1.2** A source `ref` is one of:
    `builtin://` (reserved: the packaged builtin feed); an
    `https` URL of a feed file; a local path of a feed file; a
    directory path; or an `https://...git` repository URL. A
    directory and a git URL both resolve the conventional feed
    document inside - `phronesis_feed.json` at the root: the
    directory is read in place, the repository is cloned fresh
    into the `cache/` directory every run (its default branch),
    so a source can be registered with the bare clone URL and
    phronesis finds its feed. Nothing else is a ref; an
    unparseable ref is refused at registration and warned about
    at read time. The packaged builtin feed is
    `phronesis._skills/builtin.json` (the repository's
    `skill/builtin.json`, shipped in the wheel): its `local`
    paths are the sibling skill directories.
- **14.2** The standard feed document: one JSON file per
  source, named `phronesis_feed.json` when a source names no
  file (a bare repository or directory ref, SPEC item 14.1.2).
  No version key exists in a feed (owner decision 2026-11-20): the
  version is read live from the fetched `SKILL.md` at
  install/update time, so it can never go stale - winget's index
  instead carries `PackageVersion` per manifest version, at the
  cost of a full publisher workflow per release.

  ```json
  {
    "source": "builtin",
    "skills": [
      {
        "id": "builtin.python-tdd",
        "name": "python-tdd",
        "description": "One line, shown in the catalog table",
        "category": "development",
        "install": {"type": "local", "path": "_skills/python-tdd"}
      },
      {
        "id": "acme.parser",
        "name": "parser",
        "description": "Parse logs into structured events",
        "category": "development",
        "install": {"type": "archive",
                    "url": "https://acme.example/parser-1.0.0.zip",
                    "sha256": "<64 lowercase hex>",
                    "subdir": "parser"}
      },
      {
        "id": "acme.frobnicate",
        "name": "frobnicate",
        "description": "Frobnicate a widget",
        "category": "productivity",
        "install": {"type": "git",
                    "url": "https://git.acme.example/frobnicate.git",
                    "ref": "v1.0.0"}
      }
    ]
  }
  ```

  - **14.2.1** Entry keys: `id` required and unique, the SPEC item
    3.3.3 `<group>.<name>` namespace (the group is NOT the source;
    a feed named `acme` may ship `mozilla.firefox`); `name`,
    `description`, `category` required, the same contract as the
    front matter of SPEC items 4.2 and 4.3 (`name` equals the
    fetched skill's directory and `SKILL.md` name, `category` is
    a kebab label); `files` required, a non-empty list of glob
    patterns (fnmatch rules on the path relative to the skill
    root - `*` crosses `/`, so `*.md` sweeps the whole tree).
    A fetched file installs into the harness only when its path
    matches at least one pattern; anything else in the fetched
    tree stays behind. Paths inside `.git` never install, and
    no pattern may exclude `SKILL.md` - such a fetch refuses
    rather than install a broken skill. A `version` key MUST NOT appear: an entry that
    carries one is skipped for the run with a stderr warning - the
    live `SKILL.md` is the only version source. Unknown keys are
    ignored, so feeds may grow.
  - **14.2.2** `install.type` is one of `local`, `archive`, or
    `git`:
    - **14.2.2.1** `local`: `path` names one skill directory
      holding `SKILL.md`. Relative paths resolve against the feed
      file's own directory - that is how the packaged builtin feed
      reaches `phronesis/_skills/`, and how a USB stick or an
      unpublished checkout works offline. The 0.8-era `builtin`
      install type is gone: the bundle is a `local` feed.
    - **14.2.2.2** `archive`: `url` is `https://` (or a `file://`
      URI for offline archives), `sha256` is
      required (the winget `InstallerSha256` pattern: verified
      after the download, a mismatch aborts with nothing written),
      the archive is extracted refusing absolute paths, `..`, and
      symlink escapes; the archive root - or `subdir` when the
      entry gives one - must hold the `SKILL.md`.
    - **14.2.2.3** `git`: `url` plus an optional `ref`, a tag or
      a full commit hash; an explicit ref materializes exactly
      that pinned tree (saved ref checked out git-way), and the
      `.git` metadata never installs into a harness. Without a
      `ref` the resolution order is: the `latest` tag when the
      repository has one, else the `stable` tag, else the
      repository's default branch (`main` or `master`) - the
      owner's roller-tag convention, fetch-fresh per run
      (owner request 2026-11-20).
  - **14.2.3** Whatever the type, the fetched skill must pass the
    strict front matter contract (SPEC items 4.2, 4.3) before
    anything is installed, and its `name` must equal the entry's
    `name` and the entry id's name part. A skill that fails is
    refused - phronesis never installs a skill it cannot fully
    understand. The protected-file rules (SPEC items 6.8, 6.18)
    apply to every install type.
- **14.3** Every `search`, `install`, `show`, and `update` run
  loads `sources.json` first (defaulting to SPEC item 14.1.1
  when missing or empty) and reads every registered feed - a URL
  feed is downloaded into the `cache/` directory under the
  config home, overwritten on every fetch; a path feed is read from disk; `builtin://`
  resolves to the packaged feed. A source that cannot be read or
  does not parse produces a stderr warning and is skipped for that
  run; the exit code stays 0 unless no source survives (exit 2).
  Tables show one row per entry: entries from `local` feeds show
  the live version read from their `SKILL.md` (a local read is
  cheap), entries from `archive` and `git` feeds show `-` in the
  version cell until installed - the price of version-free feeds
  (winget indexes the version instead).
- **14.4** Name collisions across sources resolve by registration
  order: the builtin source wins over every external source;
  otherwise earlier registered sources win over later ones. A
  collision shows the winning source in the source column; an
  install can disambiguate with `--source` (SPEC item 3.11.2) or
  by its unique id.
- **14.5** A skill installed from a source records `source` and
  `id` in its state entry (SPEC item 8.2 gains both keys); the
  list table and `update` use the recorded source, and re-fetch
  from that source's feed on update. An installed skill whose
  source vanished shows `unknown` (SPEC item 6.17) and update
  keeps it as is (SPEC item 7.4).
- **14.6** `phronesis source add <path-or-url>` validates that
  the referenced feed exists and parses at the feed level
  (14.2) - a bare repository URL, a directory, a feed file path,
  an https feed URL, and `builtin://` are all accepted refs -
  downloads nothing
  but stores the reference, and prints the source name. The
  feed's own `source` key names the registered row; a name
  that is already registered exits 2 with
  `source '<name>' is already registered`. A `source remove`
  counterpart is planned. Removal of a source never uninstalls
  the skills that came from it.
- **14.7** Autotest gains a drift check: the packaged builtin feed
  lists exactly the `skill/` directories of the checkout, with
  matching names, categories, descriptions, and ids
  `builtin.<name>`; a bundled skill without a feed row, or a feed
  row without a skill, fails the gate (SPEC section 9).
- **14.8** `phronesis source edit` (shipped 0.9.0 as the flat
  `edit-source`, retired 0.10.0 per SPEC item 3.1.2) opens the
  sources file in the
  user's editor: `$VISUAL`, else `$EDITOR`, else `vi`; the editor
  command may carry arguments and is split on whitespace, the
  file path appended. The run creates `sources.json` when it does
  not exist (materializing the SPEC item 14.1.1 default since
  0.11.0; 0.9.x and 0.10.x created `{"sources": []}` instead),
  or replaces such an old empty placeholder with the default,
  then launches the editor and exits with
  the editor's exit code; an editor that cannot launch exits 2.
- **14.9** Trust posture: a skill is an instruction package for an
  agent with the user's powers - a source feed is only as
  trustworthy as its publisher (winget warns the same about its
  sources). `sha256` pins downloads, `ref` pins git trees, and
  phronesis itself never executes anything from a feed; the user
  still decides which sources to register.
