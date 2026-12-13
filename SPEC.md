---
name: phronesis-spec
version: 0.25.0
description: The phronesis specification, covering behavior, rules, and invariants.
title: phronesis specification
---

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
- [11. Retired](#11-retired)
- [12. Release](#12-release)
- [13. Tab-completion init](#13-tab-completion-init)
- [14. Sources](#14-sources)
- [15. Caches, locks, and limits](#15-caches-locks-and-limits)
- [16. Dependencies](#16-dependencies)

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
phronesis catalog             list every skill of every registered source
phronesis search <regex>      regex search over name, description, category
phronesis show <skill>        one skill card plus an install hint
phronesis install <skill>     install the skill globally
phronesis uninstall <skill>   remove the skill again
phronesis update [skill]      update every installed skill, or one
phronesis list                list every installed skill, tracked or not
phronesis source add <ref>    add a source feed (SPEC section 14)
phronesis source list         list the registered sources
phronesis source update       re-read every source from its origin
phronesis source remove <name> unregister a source (installed skills stay)
phronesis source edit         edit the sources file in your editor
phronesis verify              check installed files against the state
phronesis outdated [skill]    compare installed versions with the origins
phronesis export <file>       write the installed set as a lock file
phronesis import <file>       install the set a lock file records
phronesis --init              register tab completion (section 13)
```

- **1.3** The tool is a uv, pipx, or pip package (section 10). After
  `uv tool install phronesis` (or `pipx install phronesis`) the command
  `phronesis` is on `PATH` with the skills bundled inside the wheel.
  uv is the recommended install; the pipx and pip paths stay valid.
- **1.4** Harnesses are modular: the CLI knows only the harness
  interface (section 5); each harness knows where that agent keeps its
  skills. Adding a harness adds one class and one registry entry; no
  other file changes.
- **1.5** The software may crash on bad input; no broad except hiding
  defects (the `phronesis.python-developer` skill). The one dependency
  policy: reuse first (daedalus SPEC item 1.5); today the dependencies
  are PyYAML (front matter) and argcomplete (completion, guarded
  import).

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
  `list`, `verify`, `outdated`, `export`, `import`, `source`. A bare
  `phronesis` with no verb prints
  the apt-style usage block and exits 0 (SPEC item 3.10); the
  catalog listing lives in the `catalog` verb (SPEC item 3.1.1).
  Any other first word is an unknown command: exit 2 with the
  known verbs on stderr.
  - **3.1.1** `phronesis catalog` lists every skill of every
    registered source (SPEC item 14.4) with the SPEC item 3.3 table;
    it takes no arguments.
  - **3.1.2** `phronesis source <sub>` manages the source feeds
    (the winget `winget source ...` grammar): `source add <ref>`
    (SPEC item 14.6), `source list`, `source update`, `source remove`
    (SPEC item 14.10), and `source edit` (SPEC item 14.8). The flat 0.9.x forms `edit-source` and `add-source`
    are retired, and like the SPEC item 3.2 flag forms not
    aliases: they exit 2 as unknown commands.
- **3.2** The old flag forms (`<skill> --install`, `<skill> --update`,
  `--uninstall`, `-l` / `--list`, bare `<category>` filtering) were
  removed with the package-manager refactor and are not aliases:
  they exit 2 as unknown commands. A top-level `--update` with no
  skill word is the self-update of item 3.12, not this retired form.
- **3.3** Listing format (`catalog`, `search`, `show`):
  - **3.3.1** First line `Phronesis Version: <version>`. When at
    least one skill is listed, a blank line and the table follow.
  - **3.3.2** The table has a header row `id`, `version`, `category`,
    `requires`, then a rule row of `-` per column.
    Columns are left-aligned, padded to the widest cell (header
    included), and separated by two spaces. The `version` column
    is at least 7 wide. A `source` column stands after `category`
    only when at least one row's source differs from its id's
    group (SPEC item 6.17), and a row fills it only then; no row
    line carries trailing spaces.
  - **3.3.3** One row per skill, sorted by name. `id` is the
    skill's unique id `<source>.<name>`: the group is the source
    name (SPEC item 14.2.1), so the id names the skill and its
    origin; when colors are enabled (SPEC item 3.3.5), the
    skill-name part of the id cell is green. `version` is the
    front matter version, `category` the front matter category.
  - **3.3.4** Under each row the description is wrapped to the
    terminal width (at least 40 columns; 80 when the width cannot
    be read), every line indented by 8 spaces. Long words and
    hyphenated words are not split.
  - **3.3.6** `requires`, the last column, holds a skill's
    dependencies (SPEC item 4.9): the `<name>` of each requirement
    string, in declaration order, separated by a comma and a
    space (`specification-writer`); a skill with no dependencies
    has an empty cell. The column is as wide as its widest cell
    and no wider than the width left after the other columns; a
    cell that does not fit wraps under its row, aligned to the
    column start, and a single name longer than the column is cut
    with `...`. When colors are enabled (SPEC item 3.3.5), the
    requires cell is green. When less than 8 columns remain, the
    table falls back to a `requires:` line under the row's
    description, indented by the same 8 spaces as the description
    and wrapped like it; it lists the full requirement strings in
    declaration order, separated by a comma and a space, for
    example `requires: builtin.sectionize-markdown>=1.0.0,
    builtin.memory`, and continuation lines are indented by 18
    spaces so they line up under the first requirement; the
    `requires:` label is dim (`ESC[2m`) and each requirement's id
    is green. `show` always uses the `requires:` line (SPEC item
    3.6): one skill's full, pinned requirements are the detail
    the verb exists for, and they do not fit a column cell.
  - **3.3.7** Where the dependencies come from in a table row: the
    live `SKILL.md` for an entry from a `local` feed; the cached
    checkout or archive for a git or archive entry that is already in
    the cache (the read never touches the network); and the state
    entry's recorded `dependencies` (SPEC item 8.2) for a tracked
    `list` row. A git or archive entry that is not cached yet shows
    `-` in its requires cell (not known until fetched), the same
    rule as its `-` version cell (SPEC item 14.3). An untracked
    `list` row reads its `SKILL.md` leniently (SPEC item 4.8). When
    the key does not parse there, the row shows `?` in its requires
    cell.
  - **3.3.5** Color like daedalus: when enabled, the
    skill-name part of the padded id cell is green
    (`ESC[32m`), the version cell yellow (`ESC[33m`),
    the category cell bright blue (`ESC[94m`), the requires
    cell green, the source cell
    plain, each colored cell followed by `ESC[0m`. The indented
    detail lines under a row (the description, and in `list` one
    line per install) are gray (`ESC[90m`) after their indent, so
    the rows stand out. Enabled when
    `NO_COLOR` is unset or empty and either `FORCE_COLOR` is
    non-empty or stdout is a terminal; a non-empty `NO_COLOR`
    wins.

```text
Phronesis Version: 0.7.0

skill                 id                            version  category       source
--------------------  ----------------------------  -------  -------------  -------
specification-writer  builtin.specification-writer  2.0.0    documentation  builtin
        Load when writing or updating project specifications (specification.md). Expert in creating structured and maintainable specification documents.
```

- **3.4** `phronesis search <regex>`: a case-insensitive `re.search`
  over each skill of every registered source, its concatenated name, id, description,
  and category; the matches render as the SPEC item 3.3 table. Without
  a pattern, every bundled skill matches (same as `catalog`).
  An invalid regex exits 2 with the compile error in the message.
  No match prints `no match` and exits 0.
  - **3.4.1** Search never reads a skill's `SKILL.md` body: matching
    only the catalog fields keeps it fast (no fetch) and precise. A
    skill is found by what its description says, so a technique it
    teaches belongs in the description (owner decision, 2026-12-06).
- **3.5** In `install` and `show`, a word that names no bundled
  skill exits 2 with close matches on stderr (up to 3 candidates,
  similarity at least 0.6); the same holds for a word that names
  no tracked installation in `update` and `uninstall`.
- **3.6** `phronesis show <skill>` prints the one-row table for
  that skill, then a blank line and
  `install: phronesis install <skill>`. The table carries the SPEC
  item 3.3.6 `requires:` line. When the skill has dependencies, a line
  `also installs: <id>, <id>` comes before the install line. It names
  every skill the install would add, transitive dependencies included,
  in SPEC item 16.5.3 order. It is computed from what is known without
  the network (SPEC item 3.3.7), and `--no-deps` is mentioned after
  it: `(skip with --no-deps)`.
  - **3.6.1** Installed state: after the table and before the
    `also installs:` line, `show` prints one line per state entry
    (section 8) whose `id` equals the shown skill's id - or, for an
    entry without an `id`, whose `name` equals its name:
    `installed: <version> (<harness>, <scope>)`, in state file order.
    When the installed version differs from the version in the table,
    a space and `- update available` follow (only when the table
    knows a version, not `-`). With no such entry the line is
    `installed: no`. Untracked installs are not scanned; `list`
    shows those (SPEC item 6.16).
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
  and the flags (`--version`, `--init`, `--update`, `--bashrc`, `--dry-run`,
  `-f` / `--force`, `--project`, `--source`, `--no-deps`; SPEC item 3.8.2 for
  its values).
  - **3.8.1** Skill names are deliberately not completed on any
    argument: the catalog can grow large once sources exist (SPEC
    section 14), and `search` is the discovery path. Typing
    `<verb><TAB>` completes verbs and flags only.
  - **3.8.2** The `--source` flag of `install` (SPEC item 3.11.2)
    completes the registered source names.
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
  `list`, `verify`, `outdated`, `export`, `import`, `source`. The block
  ends with the
  `phronesis <verb> --help` hint and the `phronesis --init` tab
  completion hint. The text is plain (no colors).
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
- **3.12** `phronesis --update [--dry-run]` upgrades phronesis itself
  with the tool that installed it (skills plan section 14; the same
  design as daedalus SPEC item 3.15). It takes no verb and no other
  option. `phronesis update` stays the verb that updates installed
  skills (section 7).
  - **3.12.1** Detection, first match wins, from `sys.prefix` and the
    `direct_url.json` of the `phronesis` distribution:
    - **3.12.1.1** Checkout: `dir_info.editable` is true or `url` is a
      `file://` path. Print `phronesis runs from a checkout at <path>;
      update it with git pull`, run nothing, exit 0.
    - **3.12.1.2** uv tool: `sys.prefix` is under `uv tool dir`. The
      command is `uv tool upgrade phronesis`.
    - **3.12.1.3** pipx: `sys.prefix` is under `pipx environment
      --value PIPX_LOCAL_VENVS`. A PyPI install runs `pipx upgrade
      phronesis`; a Git install (`vcs_info` present) runs `pipx install
      --force <url>`, because `pipx upgrade` does not pull the
      repository.
    - **3.12.1.4** Anything else: run nothing, print `phronesis was not
      installed by uv or pipx; upgrade it with pip install --upgrade
      phronesis`, exit 3.
  - **3.12.2** The upgrade tool (`uv` or `pipx`) is not on `PATH`: print
    which tool is needed, exit 3.
  - **3.12.3** Output: `phronesis <old version>`, `running: <command>`,
    then the command's own output. After success a fresh `python -m
    phronesis --version` reads the new version, and one of `phronesis
    updated <old> -> <new>` or `phronesis <version> is already up to
    date` is printed, followed by `installed skills are not updated; run
    'phronesis update'`. Exit 0.
  - **3.12.4** `--dry-run` prints `method: <method>` and `would run:
    <command>` (or the item 3.12.1 message), runs nothing, exits 0.
  - **3.12.5** The upgrade command fails: print `upgrade failed with exit
    <code>; run it by hand: <command>`, exit 4.
  - **3.12.6** Usage errors, exit 2: `--update` with a verb, `--version`,
    `--init`, `--bashrc`, or `--profile`; `--dry-run` without `--init`
    or `--update`.
  - **3.12.7** Windows: the command runs in the foreground, in the same
    terminal, and its output is shown as it runs and also kept. uv's
    `phronesis.exe` keeps its own file open while it runs, so uv upgrades
    the package and then fails with `Failed to install entrypoint` and
    `os error 32`. When the last command fails with both marks and a
    fresh `--version` differs from the old version, the run counts as a
    success: print `note: uv could not replace the running phronesis.exe;
    the package is updated and the current launcher keeps working`, then
    the item 3.12.3 lines, exit 0. Otherwise item 3.12.5 applies. A
    release that changes the `phronesis.cli:main` entry point or the
    tool's Python says in its CHANGELOG entry to run `uv tool upgrade
    phronesis` with phronesis closed.
  - **3.12.8** Windows, TLS retry: when a `uv` command fails and its
    output holds `invalid peer certificate`, print `warning: uv could
    not verify a TLS certificate; retrying with --system-certs (the
    Windows certificate store)`, then `running: <command>
    --system-certs`, and run it once more with `--system-certs`
    appended. A command that already has the flag, and pipx commands,
    are not retried. The retry's result decides items 3.12.3, 3.12.5,
    and 3.12.7; a failed retry prints the retried command.
  - **3.12.9** Tests: `test/test_self_update.py` fakes `sys.prefix`,
    `direct_url.json`, the uv tool dir, the pipx venvs folder, the tool
    lookup, the command runner, `os.name`, the fresh version, and the
    streamed output. The Windows behavior was verified by hand for
    daedalus 0.39.11 (daedalus plan item 31).

- **3.13** Progress. A verb that reads remote sources shows what it
  is doing on stderr, so a slow network never looks like a hang.
  - **3.13.1** The verbs that take `--offline` (`catalog`, `search`,
    `show`, `install`, `update`, `list`, `outdated`, `import`) and
    `source update` draw one progress line while they read sources and
    fetch skills, and take `--no-progress`.
  - **3.13.2** The line is
    `<phase> [<bar>] <done>/<total> <item>`: `<phase>` is
    `reading sources` while feeds load and `fetching skills` while
    skills are fetched; `<bar>` is 20 cells of `#` (done) and `-`
    (to do); `<item>` is the source name or skill name being
    read. The line is cut to the terminal width.
  - **3.13.3** It is redrawn in place with a carriage return, at most
    10 times a second, and erased (spaces, then a carriage return)
    when the phase ends, so nothing of it stays on screen. It uses no
    ANSI codes, so every console, Windows included, draws it.
  - **3.13.4** A warning or any other line printed while the bar is
    drawn starts on a clean line: the bar is erased first and redrawn
    after it.
  - **3.13.5** The line shows only when stderr is a terminal and
    `--no-progress` is not given. Piped, redirected, or under
    `--json`, nothing is drawn. stdout and the exit code are the same
    with and without it.
  - **3.13.6** `--no-progress` turns off only the progress line. It
    is not `-q` (output stays the same) and not
    `-y` (prompts still ask).
  - *acceptance*: `test/test_progress.py` passes, and
    `phronesis update --no-progress < /dev/null` prints the same
    stdout as before this item.

## 4. Skill registry and front matter

- **4.1** A skill is one directory under `skill/` named after the
  skill, containing a single required file `SKILL.md`. Support files
  may follow later; the whole directory is copied on install.
- **4.2** `SKILL.md` starts with a `---` fenced YAML header with the
  required keys `name`, `version`, `description`, `category`.
- **4.3** `name` equals the directory name; `version` is `x.y.z`;
  `category` is a lowercase kebab label `^[a-z][a-z0-9-]*$`.
- **4.4** The bundle is not scanned at import. `registry.load_skills()`
  scans `phronesis._skills/*/SKILL.md` through `importlib.resources`
  when a caller asks, and a malformed skill raises there, so one bad
  file cannot break every command (audit item 2.5).
- **4.5** `load_skills()` returns `dict[str, Skill]` keyed by name;
  `Skill` carries name, version, description, category, the source
  directory path, and `commit`, the git commit a git install resolved to.
- **4.6** Retired: the import-time category index is gone;
  `registry.categories()` scans on demand (audit item 2.5).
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
- **4.9** The front matter may carry an optional `dependencies` key: a
  list of requirement strings (SPEC section 16). A skill may have any
  number of dependencies, each on its own element, for example
  `dependencies: ["builtin.sectionize-markdown>=1.0.0", "builtin.memory"]`
  or the YAML block-list form, one `- <requirement>` per line. A missing key
  or an empty list means no dependencies. The key is checked under the
  strict contract (SPEC item 16.2). `Skill` carries the parsed list as
  `dependencies`.

## 5. Harnesses

- **5.1** A harness is a class with `name` and two locations:
  `global_dir()` for the machine-level skill directory, and
  `project_dir(cwd)` for the project-level skill directory.
- **5.2** `HARNESS_REGISTRY: dict[str, Harness]` maps names to instances;
  `--harness <name>` picks from it. Unknown harness exits 2 with the
  available names on stderr.
- **5.3** A bare `install` (no `--harness`) targets every harness
  detected on the machine (SPEC item 5.6), else `vibe`; `--harness all`
  targets every registered harness. `uninstall` without `--harness`
  still uses the first detected harness. The default changes only in a
  minor release.
- **5.4** The `vibe` harness targets Mistral Vibe:
  - **5.4.1** `global_dir()` is `~/.vibe/skills`.
  - **5.4.2** `project_dir(cwd)` is `<cwd>/.vibe/skills`.
  - **5.4.3** Skills install as `<dir>/<name>/SKILL.md`; Vibe
    discovers global skills in `~/.vibe/skills` and project skills in
    the project's `.vibe/skills`.
- **5.5** A new harness adds one class and one `HARNESS_REGISTRY` entry;
  the CLI, table, tests, and state file do not change.
- **5.6** Detection: `detect()` is true when the agent's own config
  directory exists (`~/.vibe` for vibe, `~/.claude` for claude-code,
  `~/.codex` for chatgpt, `~/.hermes` for hermes).
- **5.7** The `claude-code` harness targets Claude Code:
  `global_dir()` is `~/.claude/skills`, `project_dir(cwd)` is
  `<cwd>/.claude/skills`, and skills install as `<dir>/<name>/SKILL.md`.
- **5.8** The `chatgpt` harness targets ChatGPT's Codex agent:
  `global_dir()` is `~/.codex/skills`, `project_dir(cwd)` is
  `<cwd>/.codex/skills`, and skills install as `<dir>/<name>/SKILL.md`.
- **5.9** The `hermes` harness targets Hermes Agent: `global_dir()` is
  `~/.hermes/skills`, `project_dir(cwd)` is `<cwd>/.hermes/skills`
  (Hermes loads it only after `hermes skills trust`), detection is
  `~/.hermes`, and skills install as `<dir>/<name>/SKILL.md`.
- **5.10** The `gemini` harness targets Gemini CLI: `global_dir()` is
  `~/.gemini/skills`, `project_dir(cwd)` is `<cwd>/.gemini/skills`,
  detection is `~/.gemini`. Antigravity CLI also reads `~/.gemini/skills`.
- **5.11** The `antigravity` harness targets Google Antigravity:
  `global_dir()` is `~/.gemini/config/skills`, `project_dir(cwd)` is
  `<cwd>/.agents/skills`, detection is `~/.gemini/config`. The same
  `~/.gemini` directory holds Gemini CLI, so one machine can match both.
- **5.12** The `copilot` harness targets GitHub Copilot: `global_dir()`
  is `~/.copilot/skills`, `project_dir(cwd)` is `<cwd>/.github/skills`,
  and detection is `~/.copilot`.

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
  The draft also holds the dependencies of the selected skill, before
  it, each line ending with a space and `(required by <name>)` (SPEC item 16.5);
  `--no-deps` leaves them out (SPEC item 16.6).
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
  `installed parser 1.2.0 (vibe, global) -> /home/me/.vibe/skills/parser/SKILL.md`
  (`parser` is an illustrative skill, as in every message example),
  for the update path the SPEC item 7.2 line
  `updated parser 1.0.0 -> 1.2.0 (vibe, global)`.
- **6.5** A skill that is not bundled exits 2 with close matches
  (SPEC item 3.5).
- **6.6** `phronesis uninstall <skill>` removes the harness
  target directory `harness.global_dir()/<name>/`, or the project one
  with `--project`. A safety guard runs first: the directory must hold
  a `SKILL.md` whose front matter parses and whose `name` equals the
  directory; anything else is refused with exit 2 and nothing is
  deleted. The skill does not need to still be bundled (SPEC item 8.3).
  Dependencies are never removed with it; a skill that still needs it
  produces a warning (SPEC item 16.7).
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
  untracked installs and schema 1 state entries -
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
- **6.17** The `source` of a row: the recorded source of the state
  entry (SPEC item 14.5; `builtin` for legacy entries), `unknown` for a tracked
  entry whose skill is in no registered feed, `untracked` for an install found on disk
  with no state entry. The catalog tables (`catalog`, `search`,
  `show`) never show it: a feed's ids carry the source name as
  their group (SPEC item 14.2.1), so the id already says it. The
  `source` column appears in a table only when at least one row's
  source differs from its id's group, and a row fills it only
  then: `unknown`, `untracked`, and `mixed` always differ, so
  those rows keep their marker (SPEC item 3.3.2).
  - **6.17.1** The `id` column (SPEC item 3.3.3) of a list row:
  a bundled installation shows its `<source>.<name>` id
  (`builtin.memory`); a tracked entry whose skill left the
  bundle, and an untracked install, have no known group, so
  their id is the bare skill name (`ghost`, `homemade`). When
  the installs of one name disagree about the id (a tracked
  `builtin.memory` beside an untracked `memory`), the row shows
  the bare name too: the row must name its skill.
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

- **7.1** `phronesis update [skill] [-f] [--no-deps]` loads the state file and drafts one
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
  `updated parser 1.0.0 -> 1.2.0 (vibe, global)`, and record the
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
  older update that nested its copy is removed on the next
  install or update of that skill.
- **7.8** When the state file records entries but none names a
  bundled skill, `phronesis update` prints the SPEC item 7.4 warnings, then
  `nothing to update`, and exits 0 without prompting: there is no
  plan to confirm.

- **7.9** An entry whose recorded version equals the live version
  of its fetched skill, with its installed file present, prints
  `<name> <version> is already up to date (<harness>, <scope>)`
  and is skipped - like the SPEC item 6.2 up-to-date line, it is
  never copied and never asked about. When no entry remains to
  update or reinstall, the run prints `nothing to update` (the
  SPEC item 7.8 wording) and exits 0 without prompting.
- **7.10** `update` plans new or unsatisfied dependencies of each new
  version, and holds back an entry whose new version would break
  another installed skill's requirement (SPEC item 16.8).

## 8. State file

- **8.1** The CLI keeps one JSON state file per machine at
  `<config>/phronesis/installed.json`, where `<config>` is
  `%APPDATA%` on Windows and `$XDG_CONFIG_HOME` else `~/.config`
  elsewhere. `$PHRONESIS_CONFIG` overrides the location wholesale for
  tests and unusual setups.
- **8.2** The file is a JSON object holding a `skills` list; each
  entry has `name`, `version`, `harness`, `scope`, `path`, and
  `installed` (an ISO date), plus the `source`
  feed name and the `id`, and the `protected`
  pattern list copied from the feed entry (SPEC item 14.2.1),
  and the `dependencies` list of requirement strings read from the
  installed `SKILL.md` (SPEC item 4.9; omitted or `[]` when it has
  none; schema stays 2) -
  the uninstall guard runs on the recorded patterns, not on
  any hardcoded name (SPEC item 6.9):

```json
{
  "skills": [
    {
      "name": "parser",
      "version": "1.2.0",
      "harness": "vibe",
      "scope": "global",
      "path": "/home/me/.vibe/skills/parser/SKILL.md",
      "source": "builtin",
      "id": "builtin.parser",
      "protected": ["MEMORIES.md"],
      "dependencies": [],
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
- **9.2** `sanity`, `linter`, `frontmatter`, and `builtin_feed` cover
  every script, skill, and markdown file in the repository. `linter`
  is item 9.7; `frontmatter` and `builtin_feed` are the skill rules
  of the daedalus spec.
- **9.3** `frontmatter` requires the SPEC item 4.2 keys, checks the
  SPEC item 4.3 formats on every `skill/<name>/SKILL.md`, and fails
  when a skill directory lacks `MEMORIES.md` (SPEC item 4.7).
  `builtin_feed` also checks the bundled `dependencies` (SPEC item
  16.10).
  - **9.3.1** `builtin_feed` also fails when a version shown in the
    docs differs from that skill's `SKILL.md` front matter: the
    Version column of the README's bundled-skills table, and the
    version cell of any README or SPEC sample table row that names a
    bundled skill (`<name>  builtin.<name>  <version>`). Message
    examples use a made-up skill such as `parser`, so they cannot go
    stale.
  - **9.3.2** A skill's worked example may not show what its own
    rules forbid (reviews/2026-12-06 UX finding 3.1.1). A bundled
    skill with a worked example gets a test that reads its bundled
    `SKILL.md` and checks the example against the rule it cites, so a
    reworded rule or example that drifts apart fails the gate. No
    bundled skill has such an example today.
- **9.4** `pytest` runs the suite from `test/` in a subprocess with
  coverage over the `phronesis` package and fails under 90 percent in
  total, or under 90 percent for `cli.py` or `sources.py` (SPEC item 15.15).
- **9.5** The development dependencies are the `dev` dependency group
  in `pyproject.toml`, locked in `uv.lock` (SPEC item 10.5).
  `requirements.txt` is generated from that group with `uv export` and
  kept for one release for pip users. A test fails when it drifts from
  the group. The runtime dependencies stay in `[project] dependencies`
  (SPEC item 10.2).
  - *acceptance*: `test/test_packaging.py` compares `requirements.txt`
    with `uv export --only-group dev` output.
- **9.6** The linter's markdown check keeps md025's `front_matter_title`
  search on a pattern that never matches (daedalus defaults), so a
  `title` key in skill front matter is not an implicit second
  top-level heading; a genuine duplicate h1 still fails. `daedalus-lint.json`
  sets md024 `siblings_only`, so the repeated `Added` and `Changed`
  headings of each changelog release pass.
- **9.7** `linter` runs `daedalus.linter.api.run("all")` in process over
  the whole repository, with the settings of `daedalus-lint.json`:
  markdown, frontmatter, ruff, pycustom, json, fences, htmljs, and
  shellcheck. The daedalus linter is a `dev` group dependency
  (`pyproject.toml`, item 10.6), required from PyPI as
  `daedalus-tools>=0.29.0,<1` (a direct git reference blocks the PyPI
  upload, item 12.2). The gate fails when any check has an error
  violation, and prints the report the way `daedalus linter all`
  prints it (`autotest.py` `run_linter`).

- **9.8** The two CI workflows, `.gitea/workflows/ci.yml` and
  `.github/workflows/ci.yml`, install uv at a pinned version, run
  `uv sync --locked`, and run `uv run python autotest.py` on the matrix
  of 3 operating systems by 3 Python versions. `--locked` fails the job
  when `uv.lock` is stale. The two files are byte-identical.
  - *acceptance*: `test/test_packaging.py::test_ci_files_are_identical`
    passes, and both files contain `uv sync --locked`.

## 10. Packaging

- **10.1** src layout: the package lives at `src/phronesis/`, the
  console script is `phronesis = phronesis.cli:main`, the wheel
  requires Python 3.11.4 or newer (the tar data filter, audit 4.3.2).
- **10.2** Runtime dependencies: `pyyaml`, `argcomplete`. Nothing else
  is in the wheel's `Requires-Dist`; `test/test_packaging.py` checks
  that. The daedalus linter is not a runtime dependency (item 10.6).
- **10.3** The `skill/` folder ships as package data: the distribution
  maps the package `phronesis._skills` to the repository folder
  `skill/` with every file included, so the registry sees the packaged
  skills through `importlib.resources` (SPEC item 2.2).
- **10.4** Build backend is setuptools; a checkout can run
  `uv sync` (or `python -m pip install -e .`) and the CLI stays
  identical to the installed one.
- **10.5** `uv.lock` is committed and is the source of truth for the
  development environment. `uv sync` creates `.venv` in the checkout
  from it, with the package editable and the `dev` group. `uv sync
  --locked` fails when the lock is stale.
  - *acceptance*: `test/test_packaging.py::test_lock_file_is_committed`
    passes, and `uv sync --locked` succeeds from a clean clone.
- **10.6** The `dev` dependency group holds every check and release
  tool: `pycodestyle`, `pymarkdownlnt`, `shellcheck-py`, `setuptools`,
  `pytest`, `pytest-cov`, `build`, `twine`, and `daedalus-tools>=0.29.0,<1`.
  Installing phronesis therefore no longer installs `daedalus`, its
  linter stack, or the uv wheel that daedalus-tools 0.31 declares. This is
  a breaking change for anyone who used `pip install phronesis` to get the
  `daedalus` command; they install `daedalus-tools` themselves.
  - *acceptance*: `test/test_packaging.py::test_runtime_requires_are_only_pyyaml_and_argcomplete`
    passes, and `daedalus-tools` appears only in the `dev` group.
- **10.7** `uv tool install phronesis` puts only phronesis's own
  console script on `PATH` unless `--with-executables-from` names
  another package. Documentation shows the uv install with no extra
  packages, because phronesis needs none.

## 11. Retired

- **11.1** The implementation order that stood here moved to
  CONTRIBUTING.md: it describes how the code was built, while this
  SPEC describes behavior only (audit item 5.2.3).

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
  with the tags it actually carries printed; a missing `uv` on `PATH`
  or a `python -m twine` this interpreter cannot import is exit 5, with
  the hint to run `uv sync` in the checkout (publish never installs
  anything); a version already on PyPI,
  or a PyPI that cannot be reached, is exit 6 (never publish blind); a
  `[project] dependencies` entry that is a direct reference
  (`name @ url`) is exit 10 with the entry printed, because PyPI
  rejects such an upload with `400 Bad Request`.
- **12.3** The tag guard lists the tags on HEAD and accepts
  `v<version>` among them, so the `stable` and `latest` roller tags
  on the same commit never trip it.
- **12.4** The build is `uv build`, which writes the sdist and then the
  wheel built from it. Build failure is exit 7; a `twine check` complaint (for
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
  project page and they break (`pypi.org/project/phronesis/<v>/...`).
  Links target `src/branch/master` on the repository
  server; markdown anchors (`#...`) stay relative and keep working.
- **12.8** `MANIFEST.in` ships `skill/` in the sdist; the wheel
  carries the skills as `phronesis._skills` package data (SPEC item
  10.3); `dist/` is build output, gitignored, and never committed.
- **12.9** Release tags: `v<version>` on the release commit, and the
  `stable` and `latest` roller tags moved onto the same commit
  (`git tag -f ...` plus `git push -f origin stable latest`).
- **12.10** Release tooling dependencies (`build`, `twine`) live in the
  `dev` group (SPEC item 10.6) and in `requirements.txt` (SPEC item 9.5);
  the wheel's runtime dependencies stay minimal (SPEC item 10.2).

## 13. Tab-completion init

- **13.1** `phronesis --init [--bashrc <path> | --profile <path>] [--dry-run]`
  enables argcomplete tab completion for the phronesis command in the
  user's shell (daedalus `init` pattern). On posix the shell is bash
  or zsh (items 13.2 to 13.7); on Windows it is PowerShell (items 13.8
  to 13.16). Installing phronesis (uv, pipx, pip,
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
  uv tool venv, a pipx venv, a checkout `.venv`, and a system install all
  put it beside python), then on `PATH` via `shutil.which`. Neither is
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
- **13.8** On posix (`os.name == "posix"`), when `$SHELL` names zsh
  and `--bashrc` was not passed, a warning logs the two `bashcompinit`
  lines bash compatibility needs; the target is still written as
  asked. On Windows (`os.name == "nt"`) the bash rules of items 13.2 to
  13.5 and 13.7 do not apply; items 13.11 to 13.16 do.
- **13.9** `--bashrc`, `--profile` or `--dry-run` without `--init`
  exits 2 with a usage error on stderr; the flags have no meaning on
  any other form. `--init` runs and exits before any other dispatch,
  after `--version`.
- **13.10** Only the target file is ever written (SPEC item 13.2
  block, SPEC item 13.4 target, SPEC item 13.13 profile). The PowerShell
  probes in items 13.13 and 13.14 only read. No package installs, no
  system files.
- **13.11** On Windows the managed block is:

```text
# BEGIN phronesis init: argcomplete
& '<path to register-python-argcomplete.exe>' --shell powershell phronesis | Out-String | Invoke-Expression
# END phronesis init: argcomplete
```

- **13.12** On Windows `register-python-argcomplete.exe` is located
  the way item 13.3 locates it: first beside the running interpreter
  (the `Scripts` folder of a `uv tool` venv, a pipx venv, or a checkout
  `.venv`), then on `PATH` via `shutil.which`. Not found: the item 13.3
  error, exit 3.
- **13.13** On Windows the target file is `--profile <path>` when
  given. Otherwise it is `$PROFILE` (CurrentUserCurrentHost), read by
  running `pwsh -NoProfile -Command $PROFILE`, falling back to
  `powershell` when `pwsh` is absent, so that OneDrive-redirected
  Documents are honored. When neither answers, an error names
  `--profile` on stderr and the run exits 3. A missing profile file and
  its folder are created on registering (never on a dry run). Existing
  content and the blank-line rule of item 13.4 apply unchanged.
- **13.14** On registering on Windows, the command runs
  `powershell -NoProfile -Command Get-ExecutionPolicy`. When the answer
  is `Restricted`, it prints the hint
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` and changes no
  policy. A failing probe is ignored.
- **13.15** Items 13.5 (idempotence), 13.6 (the printed activation) and
  13.7 (`--dry-run`) apply on Windows. The activation hint is
  `. $PROFILE` or a new PowerShell window.
- **13.16** `--profile` on posix, and `--bashrc` on Windows, exit 2
  with a usage error on stderr naming the flag for the platform.

## 14. Sources

One uniform source-feed pipeline serves every verb, builtin
included (the winget model, where the community repository is
itself just a source the client can remove). `source list`,
`update`, and `remove` (SPEC item 14.10) ship with it, and feed entries may
not carry a `version` key (14.2.1). Everything described here is
implemented and tested.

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
    when it creates the file:
    `{"sources": [{"name": "builtin", "ref": "builtin://"},
    {"name": "phronesis", "ref": "https://gitea.nolivaldeziii.com/nvaldez/phronesis-skills.git"}]}`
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
  - **14.1.3** The `phronesis` default is the phronesis-skills
    repository, the skills that ship with phronesis without being
    bundled in the wheel. Its feed declares `"source": "phronesis"`,
    and its ids are `phronesis.<name>`. It adds no code: nothing
    installs until the user runs `install` and answers the draft. An
    existing `sources.json` with rows is never changed by a new default
    (the one exception is SPEC item 14.12). Removing the `phronesis` row
    drops the default source like any other; a file holding only the
    builtin row stays builtin only.
- **14.2** The standard feed document: one JSON file per
  source, named `phronesis_feed.json` when a source names no
  file (a bare repository or directory ref, SPEC item 14.1.2).
  No version key exists in a feed: the
  version is read live from the fetched `SKILL.md` at
  install/update time, so it can never go stale - winget's index
  instead carries `PackageVersion` per manifest version, at the
  cost of a full publisher workflow per release.

  ```json
  {
    "source": "builtin",
    "skills": [
      {
        "id": "builtin.memory",
        "name": "memory",
        "description": "One line, shown in the catalog table",
        "category": "productivity",
        "install": {"type": "local", "path": "_skills/memory"}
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
    3.3.3 `<source>.<name>` namespace (the group is the source
    name: a feed named `acme` ships `acme.<name>`, and an id
    whose group differs is refused with the entry skipped); `name`,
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
    rather than install a broken skill. An element of `files` may instead
    be `{"pattern": "<glob>", "protected": true}`: the pattern is also a
    whitelist pattern, and the files it matches are protected (SPEC items
    6.8, 6.9); no protected pattern may match `SKILL.md`. A `version` key
    MUST NOT appear: an entry that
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
      entry gives one, checked as SPEC item 14.2.2.3.1.1 - must hold
      the `SKILL.md`. The download is capped and times out
      (SPEC item 15.4).
    - **14.2.2.3** `git`: `url`, an optional `ref`, and an optional
      `subdir`. The `ref` is a tag or a full commit hash; an explicit
      ref materializes exactly that pinned tree (saved ref checked out
      git-way), and the `.git` metadata never installs into a harness.
      Without a `ref` the resolution order is: the `latest` tag when the
      repository has one, else the `stable` tag, else the
      repository's default branch (`main` or `master`) - the
      owner's roller-tag convention. A checkout is reused for 24 hours
      unless the run refreshes (SPEC item 15.1); the URL must be https
      (SPEC item 15.5).
      - **14.2.2.3.1** `subdir` names the skill folder inside the
        repository, so one repository may hold several skills. It is
        the same key archives take (SPEC item 14.2.2.2) and is checked
        the same way:
        - **14.2.2.3.1.1** `subdir` is a non-empty relative path with
          forward slashes: no leading `/`, no `\`, no `..` part, no `:`
          in its first part, and not starting with `-`. An invalid
          `subdir` makes the entry invalid, so it is skipped with a
          stderr warning like any other bad entry.
        - **14.2.2.3.1.2** The skill root is `<checkout>/<subdir>`. It
          must be a directory, not a symlink, and must resolve inside
          the checkout. Otherwise the install refuses with
          `<id>: repository holds no '<subdir>' directory (SPEC item
          14.2.2.3.1)`, and nothing is installed.
        - **14.2.2.3.1.3** The `files` patterns, the `SKILL.md` checks
          of item 14.2.1, and the strict front matter of item 14.2.3
          apply to the skill root, not the checkout root.
        - **14.2.2.3.1.4** Several entries of one feed may share a `url`
          with different `ref` and `subdir` values. Each `(url, ref)`
          pair is its own cached checkout.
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
  feed is cached in the `cache/` directory under the config home for
  24 hours (SPEC item 15.1); a path feed is read from disk; `builtin://`
  resolves to the packaged feed. A source that cannot be read or
  does not parse produces a stderr warning and is skipped for that
  run; the exit code stays 0 unless no source survives (exit 2).
  A missing or empty `sources.json` reads builtin and phronesis
  (SPEC item 14.1.1).
  Tables show one row per entry: entries from `local` feeds show
  the live version read from their `SKILL.md` (a local read is
  cheap), entries from `archive` and `git` feeds show `-` in the
  version cell until installed - the price of version-free feeds
  (winget indexes the version instead).
- **14.4** Name collisions across sources resolve by registration
  order: the builtin source wins over every external source, and
  `phronesis`, the second default row, wins over sources the user
  added later; otherwise earlier registered sources win over later
  ones. A
  collision shows the winning source in the id, whose group is the
  source name (SPEC item 14.2.1); an
  install can disambiguate with `--source` (SPEC item 3.11.2) or
  by its unique id.
- **14.5** A skill installed from a source records `source` and
  `id` in its state entry (SPEC item 8.2 gains both keys); the
  list table and `update` use the recorded source, and re-fetch
  from that source's feed on update. `update` resolves the recorded
  `id` first (SPEC item 15.10). An installed skill whose
  source vanished shows `unknown` (SPEC item 6.17) and update
  keeps it as is (SPEC item 7.4).
- **14.6** The names `builtin` and `phronesis` are reserved.
  `builtin` belongs to `builtin://`, and `phronesis` belongs to the
  phronesis-skills ref. Adding another ref whose feed declares either
  name exits 2 with `source name '<name>' is reserved for <ref>`, and a
  registered row whose feed declares a reserved name from the wrong ref
  is skipped with a stderr warning of the same text. Re-adding the
  phronesis-skills ref after removing it is allowed and registers
  `phronesis`.
- **14.6.1** `phronesis source add <path-or-url>` validates that
  the referenced feed exists and parses at the feed level
  (14.2) - a bare repository URL, a directory, a feed file path,
  an https feed URL, and `builtin://` are all accepted refs -
  downloads nothing
  but stores the reference, and prints the source name. The
  feed's own `source` key names the registered row; a name
  that is already registered exits 2 with
  `source '<name>' is already registered`. `source remove` is the
  counterpart (SPEC item 14.10). Removal of a source never uninstalls
  the skills that came from it.
- **14.7** Autotest gains a drift check: the packaged builtin feed
  lists exactly the `skill/` directories of the checkout, with
  matching names, categories, descriptions, and ids
  `builtin.<name>`; a bundled skill without a feed row, or a feed
  row without a skill, fails the gate (SPEC section 9).
- **14.8** `phronesis source edit` opens the sources file in the
  user's editor: `$VISUAL`, else `$EDITOR`, else `vi` (`notepad` on Windows); the editor
  command may carry arguments and is split on whitespace, the
  file path appended. The run creates `sources.json` when it does
  not exist (materializing the SPEC item 14.1.1 default),
  or replaces such an old empty placeholder with the default,
  prints `bootstrapped <path> with the default sources (builtin,
  phronesis);` when it wrote the file, then launches the editor and
  exits with the editor's exit code; an editor that cannot launch
  exits 2.
- **14.9** Trust posture: a skill is an instruction package for an
  agent with the user's powers - a source feed is only as
  trustworthy as its publisher (winget warns the same about its
  sources). `sha256` pins downloads, `ref` pins git trees, and
  phronesis itself never executes anything from a feed; the user
  still decides which sources to register.

- **14.10** `phronesis source list [--json]` prints each registered
  source with its ref and how old its cached copy is; `source update`
  re-reads every registered feed from its origin and reports how many
  sources it refreshed; `source remove <name>` unregisters a source and
  never uninstalls what it provided (the installed skills stay, and
  `update` reports them as in no registered source). Each write to
  `sources.json` runs under the lock and replaces the file atomically
  (SPEC item 15.6).
- **14.11** Feed entries are read in the registration order given by
  `sources.json`; a broken source is skipped with a stderr warning and
  the run continues with the rest (SPEC item 14.3).
- **14.12** Retired sources and moved ids. Three tables in
  `sources.py` drive the migration, each keyed by the old value:
  `RETIRED_REFS` (an old git ref to its new ref), `RETIRED_SOURCES`
  (an old source name to its new name), and `MOVED_IDS` (an old entry
  id to its new id). In 0.26.0, `RETIRED_REFS` and `RETIRED_SOURCES`
  are empty and `MOVED_IDS` holds `builtin.fiona` to `phronesis.fiona`
  (item 14.12.4). Each entry stays for at least two minor releases;
  removing one is a CHANGELOG entry.
  - **14.12.0** 0.26.0 removes the 0.20 entries (the retired source
    that held `linux-server-hardening`, its repository ref, and its old
    id), six minor releases after they were added. The owner asked on
    2026-12-10 that the old source name leave the repository. A machine
    that has not run phronesis since before 0.20.0 keeps its old row in
    `sources.json` and its old installed rows. `phronesis source remove
    <old name>` followed by `phronesis install
    phronesis.linux-server-hardening` repairs it. The mechanism of
    items 14.12.1 to 14.12.3 stays for later moves; its tests use
    made-up table values.
  - **14.12.1** `sources.json` rows. When `registered()` reads a row
    whose `ref` is a key of `RETIRED_REFS`, it replaces the row with
    `{"name": "phronesis", "ref": <phronesis-skills ref>}` in the same
    position. If a `phronesis` row or a row with that ref already
    exists, the retired row is dropped instead, so no duplicate
    remains. The file is written back under the lock and atomically
    (SPEC item 15.6), and the run prints once to stderr
    `phronesis: source '<old name>' is now the default 'phronesis' source; sources.json updated`.
    Nothing else in the file changes, and a file with no retired row
    is not written. When the file cannot be written, the run uses the
    migrated rows in memory and warns that it could not be updated; it
    is not aborted. Verbs that already hold the lock (`source add`,
    `source remove`) apply the same rule to the rows they write.
  - **14.12.2** `installed.json` rows. Before `list`, `update`,
    `uninstall`, `verify`, `outdated`, `export`, `install`, and `import` read
    state, a row whose `id` is a key of `MOVED_IDS` gets the new id,
    and a row whose `source` is a key of `RETIRED_SOURCES` gets the
    new source. `name`, `version`, `harness`, `scope`, `path`, `files`,
    `content_sha256`, `resolved_commit`, `protected`, and `installed`
    are untouched. The rewrite runs once, under the lock, and prints
    one line per migrated row:
    `phronesis: <name> (<harness>, <scope>) moved from <old id> to <new id>`
    (or `moved from source <old> to <new>` for a source-only row). A
    file with no retired value is not rewritten. A read-only
    `installed.json` warns and the run goes on; `update` then maps the
    tables in memory (`resolve_tracked`), so it still resolves the
    install.
  - **14.12.3** Typed and imported old names. A word that matches no
    entry and is a key of `MOVED_IDS` is retried as its new id, with
    a stderr note `phronesis: id '<old>' moved to '<new>'`. `--source`
    with a key of `RETIRED_SOURCES` is mapped to the new source with a
    note `phronesis: source '<old>' is now '<new>'`. `import` maps each
    lock row's `id` and `source` through the tables before it resolves
    the row; the commit check of SPEC item 15.11 still applies.
  - **14.12.4** A moved id whose new id has another source prefix (the
    part before the first `.`) also moves the row's `source` to that
    prefix: an `installed.json` row `builtin.fiona` from source
    `builtin` becomes `phronesis.fiona` from source `phronesis`. The
    printed line is the id form of item 14.12.2. The row then updates
    from the `phronesis` source like any other installed row.
    - **14.12.4.1** The fiona skill left the wheel in 0.26.0 at the
      owner's request (2026-12-10: "move the fiona skill ... it should
      not be builtin"). It lives in the fiona-assistant repository,
      beside the CLI it describes. The phronesis-skills feed lists it as
      `phronesis.fiona` with an `install.url` that points there (item
      14.2.2.3). The bundled skills are memory, sectionize-markdown, and
      specification-writer; code-architect and code-developer moved to
      the phronesis source in 0.28.0 the same way.
    - **14.12.4.2** `phronesis install builtin.fiona` resolves through item
      14.12.3 to `phronesis.fiona` with the moved-id note. A bare `fiona`
      matches `phronesis.fiona` by name, like any skill name, and prints
      no note.
    - **14.12.4.3** The installed files are not touched by the
      migration. The next `phronesis update` replaces them only if the
      pinned release differs, and it shows the draft first.

## 15. Caches, locks, and limits

- **15.1** Remote feeds and git checkouts are cached under `cache/`
  in the config home. A cached copy younger than 24 hours serves the
  read verbs (`catalog`, `search`, `show`, `list`, `install`); `update`,
  `outdated`, `import`, and `source update` refresh from the origin;
  a cache that is stale but cannot be refreshed is used with a warning.
- **15.2** `--offline` never touches the network: a remote feed or
  checkout missing from the cache is a warning for a read verb (its
  source is skipped) and an error for an install, update, or import.
- **15.3** Downloads stream to a unique temp name beside their target
  and are renamed into place only when complete, so two runs never
  share a half-written file (audit item 2.3.3). Archives are cached
  under their sha256, and a cached archive is reused only after its
  hash matches again.
- **15.4** Limits, each an error that installs nothing: a 20-second
  read timeout per network read; 200 MB per download; 10,000 members
  and 500 MB of extracted bytes per archive (audit item 2.6).
- **15.5** Git URL policy: `https://` is always allowed. `file://` and
  local paths need `PHRONESIS_ALLOW_LOCAL_GIT=1`. A URL or ref that
  starts with `-` is refused, and `ssh://`, `git@`, and `http://`
  URLs are refused. Git runs with terminal prompts off and only the
  allowed transports; clones are blob-less (`--filter=blob:none`);
  and the URL follows a `--` separator (audit item 3.2).
- **15.6** Atomic state. `installed.json` and `sources.json` are written
  to a temp file that is then renamed over the old one. Every
  read-modify-write runs under an exclusive lock on `installed.lock`
  beside them, and each installed skill is recorded as soon as it lands,
  so an interruption keeps the rest (audit items 2.2.3, 2.3).
- **15.7** Staged install: the new tree is built beside the target,
  protected files are carried over (SPEC items 6.8, 6.9), and the
  directory is renamed into place. A failed rename puts the old tree
  back, so the target is never a mix of two versions (audit item 2.2).
- **15.8** State schema 2. The file carries `"schema": 2`. Each entry
  adds `id`, `files` (relative path to sha256 for every installed
  file), `content_sha256` (a digest of `files`), and `resolved_commit`
  for git installs. Schema 1 files still load; a file with a newer
  schema is refused with exit 2 (audit item 3.1).
- **15.9** `phronesis verify` recomputes the hashes of each install and
  reports `ok`, `modified` (naming the changed files), `missing`, or
  `unverified` (a schema 1 entry: run `update` once). Protected files
  are not counted as modified. Exit 1 when any install is `missing` or
  `modified`. `update` and `install` print local edits they would
  overwrite before the confirmation (audit items 3.1.3, 3.4).
- **15.9.1** `phronesis outdated [skill] [--offline] [--json]`
  fetches the live version of each tracked install from its recorded
  source (refreshing from the origin, SPEC item 15.1) and prints one
  line per install:
  `<status> <name> <installed> -> <latest> (<harness>, <scope>)`,
  the status left-aligned in 10 columns, `-` for an unknown latest.
  - **15.9.1.1** Status is `current` (same version), `outdated`
    (different version), `no source` (the skill is in no registered
    feed), or `error: <message>` (the fetch failed).
  - **15.9.1.2** The optional `skill` word limits the rows to the
    installs of that skill, in every harness and scope. It is a name
    or an id and resolves like the `update` word (SPEC items 3.5,
    7.1): a word that names no tracked installation exits 2 with the
    close matches, and nothing is fetched.
  - **15.9.1.3** The exit code is 0 whatever the statuses. With
    nothing installed it prints `nothing installed`. `--json` prints
    the rows as an array of objects with `name`, `id`, `harness`,
    `scope`, `installed`, `latest` (or null), and `status`.
- **15.10** A name holds one id per harness and scope. `install`
  refuses a name that is already installed from a different id, and
  `update` resolves each installation by its recorded id, falling back
  to its name (audit items 2.4.2, 2.4.3).
- **15.11** Lock files. `phronesis export <file>` (or `-`) writes
  `{"kind": "phronesis-lock", "schema": 2, "skills": [...]}` with
  each installation's `id`, `version`, `source`, `harness`, `scope`,
  `content_sha256`, and `resolved_commit`. `phronesis import <file>`
  installs each row by its id from its source, and refuses a row whose
  git commit no longer matches its pin (audit item 4.4.4).
- **15.12** `--json` prints `catalog`, `search`, `list`, `verify`,
  `outdated`, and `source list` as JSON arrays of rows. The rows of
  `catalog`, `search`, and `list` carry `dependencies`, a list of
  requirement strings (`[]` for none), or `null` when not known (SPEC
  item 3.3.7). The data
  shapes are in the JSON Schemas under `schemas/`.
- **15.13** Exit codes: 0 for success and for nothing to do; 1 when
  `verify` finds a missing or modified install; 2 for a usage error or
  a refused operation (every `phronesis: ...` message on stderr); 3
  when `--init` cannot find `register-python-argcomplete`.
- **15.14** `-f` and `-y` both confirm the plan. `-f` keeps a differing
  protected file as it is; `-y` refuses to choose, so a protected
  conflict exits 2 with nothing decided for that file (audit item 4.4.5).
- **15.15** Coverage floors, enforced by `autotest.py` (SPEC item 9.4):
  90 percent for the `phronesis` package in total, and 90 percent for
  `cli.py` and for `sources.py` on their own (audit item 5.2.5).

- **15.16** One fetch per checkout per command. Within one run of a
  verb, a git checkout of the same URL and ref is cloned at most
  once, even when the verb refreshes (item 15.1): a second skill, or
  the same skill in another harness or scope, reuses the checkout the
  run already made. Before this item, `phronesis update` with 14
  skills in 3 harnesses ran 34 clones and took 17.5 seconds
  (2026-12-13).
  - *acceptance*: in `test/test_sources_cache.py`, two fetches of
    entries with the same git URL and ref, both with `refresh=True`,
    run `git clone` once.

## 16. Dependencies

A skill may need other skills. It declares them in its own front matter
(SPEC item 4.9), and `install` and `update` plan them in the same draft
(skills plan section 16).

- **16.1** Requirement grammar. Each element of `dependencies` is one
  string: `<id>[<spec>[,<spec>...]]`. Whitespace around the parts is
  ignored.
  - **16.1.1** `<id>` is a full SPEC item 3.3.3 id, `<group>.<name>`.
    Both parts match `^[a-z0-9][a-z0-9-]*$`. A bare name with no group
    is invalid.
  - **16.1.2** `<spec>` is `<op><version>`. `<op>` is one of `==`, `!=`,
    `>=`, `<=`, `>`, `<`, or `~=`. `<version>` is `x.y.z` (SPEC item
    4.3).
  - **16.1.3** Versions compare as tuples of three integers. `~=x.y.z`
    means `>=x.y.z` and `<x.(y+1).0` (PEP 440 compatible release).
  - **16.1.4** No specifier means any version satisfies the
    requirement. A version satisfies a requirement when it satisfies
    every specifier.
  - **16.1.5** Examples: `builtin.sectionize-markdown`,
    `builtin.sectionize-markdown>=1.0.0`,
    `builtin.memory>=1.0.0, <2.0.0`, `acme.parser~=1.4.0`.
- **16.2** Validation is part of the strict front matter contract (SPEC
  items 4.2, 14.2.3). Each of the following refuses the skill with exit
  2 and `<name>: invalid dependency '<text>' (<reason>)`, and nothing is
  installed:
  - **16.2.1** `dependencies` is not a list of strings.
  - **16.2.2** An element does not parse under SPEC item 16.1.
  - **16.2.3** The skill names its own id.
  - **16.2.4** Two elements name the same id.
- **16.3** Resolution. Each dependency id resolves across every
  registered source, the same way an id word does on `install` (SPEC
  items 3.11, 14.4).
  - **16.3.1** `--source` applies only to the skill typed on the
    command line, never to its dependencies.
  - **16.3.2** An id that matches no catalog entry refuses the whole
    run with exit 2:
    `<name>: requires <requirement>, which no registered source offers`.
    Nothing is written.
  - **16.3.3** A dependency is fetched like any install (section 14),
    and its own `dependencies` are resolved in turn.
- **16.4** Version choice, for each dependency in each target harness
  and scope. "Live" is the version of the fetched `SKILL.md`, and
  "installed" is the version in the state entry for the same
  `(name, harness, scope)`.
  - **16.4.1** Not installed, live satisfies: the draft line is `would
    install` (SPEC item 6.2).
  - **16.4.2** Installed and satisfies, live is the same version: the
    draft line is up to date, and it does not count toward `<N>`.
  - **16.4.3** Installed and satisfies, live is a different version and
    satisfies: the draft line is `would update`, so an unpinned
    dependency moves to the latest version.
  - **16.4.4** Installed and satisfies, live does not satisfy: the
    installed copy is kept, and the draft prints `<name> <installed> is
    kept (<harness>, <scope>): <live> does not satisfy <requirement>`.
  - **16.4.5** Installed and does not satisfy, live satisfies: the
    draft line is `would update`.
  - **16.4.6** Neither satisfies: the whole run is refused with exit 2,
    `<name>: requires <requirement>, but <source> offers <live>`, and
    nothing is written.
- **16.5** Planning.
  - **16.5.1** The plan holds each `(name, harness, scope)` once. When
    several skills need the same dependency, every requirement on it
    must hold. The requirements combine, and SPEC item 16.4 applies to
    the combined requirement.
  - **16.5.2** The skill typed on the command line also takes part. A
    requirement on it from one of its own dependencies (a cycle) is
    refused, see SPEC item 16.5.4.
  - **16.5.3** The draft lists dependencies before the skills that need
    them, in a depth-first order with ties broken by name. The typed
    skill comes last.
  - **16.5.4** A cycle refuses the whole run with exit 2: `dependency
    cycle: a.x -> b.y -> a.x`. Nothing is written.
  - **16.5.5** Each draft line for a dependency ends with a space and `(required
    by <name>[, <name>...])`. One prompt confirms the whole plan, with
    `<N>` counting every line that writes (SPEC item 6.2).
  - **16.5.6** Writes happen in draft order, and each entry is recorded
    as soon as it lands (SPEC item 15.6).
  - **16.5.7** When `install` targets several harnesses (SPEC item 5.3),
    each harness is planned, confirmed, and written in turn. A refusal
    for one harness (SPEC items 16.3.2, 16.4.6, 16.5.4) does not undo
    the harnesses already written. Each harness's plan is
    all-or-nothing on its own.
- **16.6** `--no-deps`, on `install` and `update`, skips SPEC items 16.3
  to 16.5. Only the named skills are planned. Their `dependencies` are
  still validated (SPEC item 16.2) and recorded (SPEC item 8.2).
- **16.7** `uninstall` never removes dependencies. Before it removes a
  skill, it checks every other state entry in the same harness and
  scope. For each entry whose recorded `dependencies` name the removed
  skill's id, it prints to stderr `warning: <other> requires
  <requirement>`, then removes the skill as asked. The exit code does
  not change.
- **16.8** `update`, without `--no-deps`:
  - **16.8.1** It reads the dependencies of each fetched new version
    and plans any missing or unsatisfied ones under SPEC items 16.3 to
    16.5. Their draft lines appear before the entry that needs them.
  - **16.8.2** It holds back an entry whose planned new version would
    break a recorded requirement of another installed skill in the same
    harness and scope. That entry is not written, and the draft prints
    `held back <name> <live> (<harness>, <scope>): <other> requires
    <requirement>`. The rest of the plan proceeds. When nothing else
    remains, the run prints `nothing to update` (SPEC item 7.9).
    - **16.8.2.1** The hold-back covers the entries named on the
      command line and the dependencies the run plans (SPEC item
      16.8.1) alike: a planned dependency version is held back by the
      same rule.
    - **16.8.2.2** When a hold-back leaves a planned entry's own
      requirement unsatisfied — the dependency it names is held back,
      or would not be written at all — that entry is held back too,
      with `held back <name> <live> (<harness>, <scope>): requires
      <requirement>`. Hold-backs repeat until the plan is stable.
- **16.9** Lock files. `import` installs the rows of the lock file
  only, and does not resolve dependencies, because the export already
  lists every installation (SPEC item 15.11). After the import, each
  recorded requirement that no imported or installed entry satisfies
  prints `warning: <name> requires <requirement>`.
- **16.10** `autotest.py`'s `builtin_feed` check also fails when a
  bundled skill's `dependencies` do not parse, or name an id that is
  not in the builtin feed, or that the bundled version does not satisfy
  (SPEC item 9.3).
- **16.11** After `install` or `update` writes, each recorded
  requirement the run left unsatisfied prints to stderr `warning:
  <name> requires <requirement>`; the exit code does not change. A
  requirement counts when, in the harness and scope of a skill the
  run wrote, its holder entry was written by the run (a `--no-deps`
  install can do that), or it names a skill the run wrote.
