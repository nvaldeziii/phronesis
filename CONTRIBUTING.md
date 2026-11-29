---
name: phronesis-contributing
version: 0.18.0
description: How to build, test, and release phronesis.
title: Contributing to phronesis
---

# Contributing to phronesis

A **skill** is one directory under `skill/` containing a single
`SKILL.md` file. It must be self-contained: anyone (or any agent)
reading only that file should be able to follow the skill.

## Adding a skill

1. Create a directory named after the skill:
   `skill/<kebab-case-name>/`.
2. Add `skill/<name>/SKILL.md` with this front matter:

   ```yaml
   ---
   name: <name>            # must equal the directory name
   version: x.y.z          # semantic, start at 1.0.0
   description: <one line> # what the skill is for
   category: <kebab>      # lowercase label, matched by `phronesis search`
   ---
   ```

3. Add the skill to `skill/builtin.json`, the packaged builtin
   source feed ([SPEC.md item 14.1.2](./SPEC.md)); the row must
   match the front matter exactly and carries no version:

   ```json
   {"id": "builtin.<name>", "name": "<name>",
    "description": "<same as SKILL.md>", "category": "<same>",
    "files": ["*.md", {"pattern": "MEMORIES.md", "protected": true}],
    "install": {"type": "local", "path": "<name>"}}
   ```

   The `builtin_feed` check fails the gate when a bundled skill
   and its feed row drift apart.
   A skill that need not ship in the wheel goes to the
   phronesis-skills repository instead, with the id
   `phronesis.<name>`; see the README section on adding a skill in
   that repository.
4. Add `skill/<name>/MEMORIES.md`: copy the template from
   [skill/memory/MEMORIES.md](./skill/memory/MEMORIES.md) and
   substitute the skill's name for `SKILL_NAME`. It is the starting
   memory the installed skill uses. It is protected by the feed row's
   `protected` tag (step 3), not by any hardcoded rule: installs add
   it when missing, a differing incoming copy prompts
   `[s]kip or [o]verwrite`, and uninstall keeps it behind unless the
   user answers `overwrite`
   ([SPEC.md items 6.8, 6.9, 6.18](./SPEC.md)).

5. Write the instructions below the front matter. Cover identity,
   rules, workflow, and examples; avoid references that only make
   sense inside your machine.
6. Add the skill to the table in [README.md](./README.md).
7. Run the checks. All of them must pass:

   ```bash
   uv sync
   uv run python autotest.py
   ```

   Without uv: `python -m pip install -r requirements.txt`, then
   `python -m pip install -e .`, then `python autotest.py`.

8. Commit with a semantic message, e.g. `feat: add skill <name>`.
   A new category is announced to users the moment the skill is
   bundled, since `phronesis` lists it live.

## Publishing through your own source

You do not need to contribute to this repository: host your skill
on your own git (or a zip archive) and publish a feed document
people can register. A feed is one JSON file per source
([SPEC.md item 14.2](./SPEC.md)):

```json
{
  "source": "acme",
  "skills": [
    {
      "id": "acme.frobnicate",
      "name": "frobnicate",
      "description": "Frobnicate a widget",
      "category": "productivity",
      "files": ["*.md", {"pattern": "MEMORIES.md", "protected": true}],
      "install": {
        "type": "git",
        "url": "https://git.example.org/acme/frobnicate-skill.git",
        "ref": "v1.0.0"
      }
    }
  ]
}
```

- `id` is `<group>.<name>`; the group is your namespace, not the
  source name.
- No `version` anywhere: phronesis reads it live from the skill's
  `SKILL.md` when it installs or updates, so it can never go
  stale. (Catalog tables show `-` for remote entries until
  installed.)
- `files` is mandatory and non-empty: a list of fnmatch glob
  patterns matched against skill-root-relative paths (`*` and
  `**` cross `/`). Only matching files materialize into the
  harness, so a repo's whole tree never installs; `.git` is
  always excluded, fetched symlinks are skipped, and patterns
  that would exclude `SKILL.md` refuse the fetch
  ([SPEC.md item 14.2.1](./SPEC.md)). An element may instead be
  an object `{"pattern": <glob>, "protected": true}`: still a
  whitelist pattern, but every installed file it matches is
  locally maintained - add-only on update, a skip-or-overwrite
  prompt when the incoming copy differs, and the same prompt on
  uninstall before the wipe. Tag whatever your skill's memory
  convention is; `MEMORIES.md` has no special treatment, and a
  protected pattern may not match `SKILL.md`.
- `install.type` is one of:
  - `local` - a skill directory beside the feed file (offline
    works: a USB stick, a checkout; this is how the builtin feed
    works too)
  - `archive` - an https or `file://` URL with a mandatory
    64-hex `sha256`; extraction refuses absolute paths, `..`,
    and symlink escapes
  - `git` - a repository dedicated to exactly one skill, with an
    optional pinned `ref` (a tag or a full commit hash); without
    one, phronesis resolves the `latest` tag, else `stable`, else
    the repository's default branch, fetch-fresh every run
- The skill at the other end must pass the strict front matter
  contract with a `name` matching the feed entry, or phronesis
  refuses it and writes nothing.

Name the feed `phronesis_feed.json` when it sits where a ref
names no file - at the root of your skill repository or a
directory. Then a user registers with the bare URL:

```bash
phronesis source add https://git.example.org/acme/frobnicate-skill.git
phronesis install acme.frobnicate
```

A source ref is also allowed to name the feed file directly
(path or https URL).

## How it fits together

```text
                    ┌─────────────────────────────────────┐
                    │ the author (you)                    │
                    │                                     │
                    │ SKILL.md (name, version,            │
                    │ description, category) + optional   │
                    │ MEMORIES.md                         │
                    └──────────────────┬───────────────────┘
                                       │ publishes, tags v<x.y.z>
                                       ▼
     bundled skills         ┌────────────────────────────┐
     (this repository,      │ a feed document (JSON)    │
      skill/ +              │                          │
      skill/builtin.json)   │ id, name, description,   │
        │                   │ category, install { ... } │
        │ 'builtin://'      └────────────┬───────────────┘
        │                                │ https URL or a local path
        │                                │ (`phronesis source add`)
        ▼                                ▼
┌────────────────────────────────────────────────────────────┐
│ sources.json - the user's registry of feeds                 │
│ {"sources": [{"name": "builtin", "ref": "builtin://"},      │
│              {"name": "acme",  "ref": "https://..."}]}      │
│ (missing or empty means the builtin default)               │
└───────────────────────────┬────────────────────────────────┘
                            │ read on every search, show,
                            │ install, and update run
                            ▼
┌────────────────────────────────────────────────────────────┐
│ phronesis                                                  │
│                                                            │
│  catalog / search / show  ──► one table over all feeds      │
│        (live version for local feeds, '-' for remote)      │
│                                                            │
│  install <id-or-name> [--source <source>]                  │
│  └─► fetch:  local = copy from a directory                  │
│  │           archive = download + verify sha256, extract  │
│  │           safely                                        │
│  │           git = clone + checkout the pinned ref         │
│  ├─► validate: strict front matter, name matches the entry │
│  └─► copy into the harness (~/.vibe/skills/<name>/),        │
│      MEMORIES.md add-only, record the state entry          │
│                                                            │
│  installed.json - (name, version, source, id, harness,     │
│  scope, path) per install - powers update and list         │
│                                                            │
│  update ──► re-fetch each entry from its recorded source,  │
│             print a draft, confirm, copy newer versions    │
└────────────────────────────────────────────────────────────┘
```

## Changing a skill

- Bump the `version` in the front matter for every change:
  patch for fixes, minor for additions, major for breaking changes.
- Keep `SKILL.md` the only required file; support files are allowed
  but must stay inside the skill's directory.

## Check failures

`autotest.py <check>` runs one check; without arguments it runs all:

- `sanity` — LF line endings, no private keys, file size limit
- `linter` — `daedalus linter all` over the repository: markdown,
  frontmatter, ruff, pycustom, json, fences, htmljs, and shellcheck
  (settings in `daedalus-lint.json`)
- `frontmatter` — YAML header valid, `name`, `version`, and `category`
  correct
- `builtin_feed` — `skill/builtin.json` lists exactly the bundled
  skills, matching id, name, description, and category, no version
- `pytest` — the suite in `test/`, coverage floor 75 percent

## Style

- KISS/YAGNI: a skill that fits in one screen beats a manual.
- Plain, imperative sentences. Lists over prose where order matters.
- Test what you preach: a TDD skill is itself written cleanly.

## Releasing

- Bump `version` in `pyproject.toml`, commit, then tag the release:
  `git tag -a v<x.y.z> -m "..."` and move the `stable`/`latest`
  roller tags (`git tag -f ...`, `git push -f origin stable latest`).
- `python publish.py` guards, builds, and twine-checks exactly the
  tagged version; `python publish.py --upload` publishes it
  ([SPEC.md section 12](./SPEC.md)). A published version is
  immutable: any change, even to the README, is a new version.

## Implementation order

How the code was built, moved here from the SPEC (audit item 5.2.3).
The bottom-up order keeps every layer tested before its consumer exists:

1. `registry.py`: front matter parsing and `Skill`, unit tested alone.
2. `state.py`: the JSON load, save, record, and lock logic, with
   roundtrip tests.
3. `harnesses.py`: the interface, the vibe and claude-code harnesses,
   and detection, tested against empty temporary home and project
   directories.
4. `formatting.py` and `completions.py`: the table rendering and the
   completion candidate functions, tested as pure functions.
5. `sources.py`: feeds, the cache, fetching, and the git and archive
   policy, tested against local repositories and archives.
6. `cli.py` last: the parser, dispatch, install, and update wiring the
   parts above, with end-to-end tests through `main(argv)`.

## License

By contributing you agree your work is released under the
[MIT license](./LICENSE).
