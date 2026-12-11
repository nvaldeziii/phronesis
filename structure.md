---
name: phronesis-structure
version: 0.18.0
description: Diagrams of phronesis structure and flows.
title: phronesis structure
---

# phronesis structure

<!-- toc-start: headings 2..6 -->

- [1. About this file](#1-about-this-file)
- [2. Module map](#2-module-map)
- [3. Install pipeline](#3-install-pipeline)
- [4. Data model](#4-data-model)
- [5. Proposed target pipeline](#5-proposed-target-pipeline)

<!-- toc-end -->

## 1. About this file

- **1.1** Mermaid diagrams of how phronesis 0.16.0 is built, drawn
  from [SPEC](./SPEC.md) and checked against `src/phronesis/`.
- **1.2** Every heading and list item has a stable id. Cite an item
  as `structure item 3.2`; new items take the next free number.
- **1.3** The findings that go with these diagrams are in
  [audit](./audit.md).
- **1.4** Drawn 2026-11-29 at commit `6e17e57`.

## 2. Module map

- **2.1** The spec layers the code bottom up (SPEC section 11);
  `cli.py` is the only module that wires everything together.
- **2.2** Since 0.11.0 every skill goes through `sources.py`, but
  `registry.py` still scans the bundle when it is imported (audit
  item 2.5).

```mermaid
flowchart TB
  user([User shell]) --> cli
  subgraph pkg["phronesis package (src/phronesis)"]
    cli["cli.py<br/>parser · dispatch · install · update<br/>uninstall · list · source edit · --init"]
    src["sources.py<br/>sources.json · feed read · resolve<br/>fetch local / archive / git · materialize"]
    reg["registry.py<br/>Skill dataclass · strict + lenient front matter<br/>SKILLS scan at import"]
    har["harnesses.py<br/>Harness ABC · HARNESS_REGISTRY<br/>VibeHarness only"]
    st["state.py<br/>config_home · installed.json<br/>load · save · record"]
    fmt["formatting.py<br/>table · wrap · colors"]
    comp["completions.py<br/>argcomplete candidates"]
  end
  cli --> src
  cli --> har
  cli --> st
  cli --> fmt
  cli --> comp
  src --> reg
  src --> st
  subgraph bundle["phronesis._skills (wheel package data)"]
    bj["builtin.json<br/>(the builtin feed)"]
    sk["code-architect/ code-developer/ memory/<br/>sectionize-markdown/ specification-writer/"]
  end
  reg -.reads.-> sk
  src -.builtin://.-> bj
  subgraph cfg["~/.config/phronesis"]
    sj[("sources.json")]
    ij[("installed.json")]
    cache[("cache/<br/>feed JSON · git clones · fetched.archive")]
  end
  src --> sj
  src --> cache
  st --> ij
  subgraph remote["External sources"]
    https["https feed JSON"]
    gitr["git repo + phronesis_feed.json"]
    arch["zip / tar archive + sha256"]
  end
  src --> https
  src --> gitr
  src --> arch
  har --> vibe[("~/.vibe/skills<br/>./.vibe/skills")]
  cli -- copy_skill --> vibe
```

## 3. Install pipeline

- **3.1** What `phronesis install <word>` runs (SPEC items 3.11,
  6, 14).
- **3.2** `search`, `show`, and `update` run the same first half,
  which loads every feed on every run (audit item 2.1).

```mermaid
flowchart TD
  A["install word [--source S] [--project] [-f]"] --> B["registered(): sources.json<br/>missing or empty = builtin + phronesis default"]
  B --> C{"for each source ref"}
  C -->|builtin://| C1["packaged builtin.json"]
  C -->|ends with .git| C2["rm cache clone, git clone fresh<br/>read phronesis_feed.json"]
  C -->|https://| C3["urlretrieve to cache, no timeout"]
  C -->|path / dir| C4["read file or dir/phronesis_feed.json"]
  C1 & C2 & C3 & C4 --> D["parse_feed: validate entries<br/>skip bad / duplicate / version-keyed"]
  D --> E["live version: local entries read SKILL.md<br/>remote entries show '-'"]
  E --> F["resolve: exact id first,<br/>then name, first registered source wins"]
  F -->|no match| X1["exit 2 + close matches"]
  F --> G{"install.type"}
  G -->|local| G1["skill dir beside feed"]
  G -->|archive| G2["download, sha256 check,<br/>safe zip / tar data filter"]
  G -->|git| G3["full clone, checkout ref<br/>or latest / stable tag / default branch"]
  G1 & G2 & G3 --> H["materialize: copy only files[] globs<br/>skip .git and symlinks"]
  H --> I["validate strict front matter<br/>name == entry name"]
  I -->|fail| X2["refuse"]
  I --> J["draft: would install / would update / up to date"]
  J --> K{"confirm [Y/n] or -f"}
  K -->|no / EOF| X3["aborted, exit 0"]
  K --> L["copy_skill: copytree merge into harness dir<br/>protected files add-only or skip/overwrite prompt"]
  L --> M["state.record then state.save, once at end"]
```

## 4. Data model

- **4.1** The `id` is unique within a feed, but the install
  directory and the state key `(name, harness, scope)` both use
  `name` (audit item 2.4).

```mermaid
erDiagram
  SOURCES_JSON ||--o{ SOURCE_ROW : lists
  SOURCE_ROW ||--|| FEED : "ref resolves to"
  FEED ||--o{ FEED_ENTRY : skills
  FEED_ENTRY ||--|| INSTALL_SPEC : install
  FEED_ENTRY ||--|{ FILE_PATTERN : files
  FEED_ENTRY ||--o{ STATE_ENTRY : "installed as"
  STATE_ENTRY }o--|| HARNESS : harness
  SOURCE_ROW { string name string ref }
  FEED { string source }
  FEED_ENTRY { string id string name string description string category }
  INSTALL_SPEC { string type string path_or_url string sha256 string ref string subdir }
  FILE_PATTERN { string pattern bool protected }
  STATE_ENTRY { string name string version string harness string scope string path string source string id list protected date installed }
  HARNESS { string name path global_dir path project_dir }
```

## 5. Proposed target pipeline

- **5.1** The same verbs, with a cache, a staging step, and a lock
  added; this is a proposal, not current behavior.
- **5.2** Read-only verbs never touch the network unless the cache
  has expired.

```mermaid
flowchart LR
  subgraph refresh["source update (explicit, or TTL expired)"]
    R1["lock config dir"] --> R2["fetch feeds: ETag / git fetch --depth 1"]
    R2 --> R3["verify feed signature (optional)"]
    R3 --> R4[("index cache<br/>id, name, resolved commit or sha")]
  end
  subgraph read["catalog · search · show · outdated"]
    Q1["read index cache only"]
  end
  subgraph write["install · update · uninstall"]
    W1["lock"] --> W2["resolve by id;<br/>ambiguous bare name = error"]
    W2 --> W3["fetch pinned commit / sha into staging"]
    W3 --> W4["whitelist + validate + carry protected files"]
    W4 --> W5["detect local edits via recorded hashes"]
    W5 --> W6["confirm"] --> W7["os.replace staging over target"]
    W7 --> W8["atomic state write:<br/>id, commit, tree sha256, schema v2"]
  end
  R4 --> Q1
  R4 --> W2
  W8 --> L[("lockfile export / import")]
  H["Harness: detect · dirs · transform"] --> W7
```
