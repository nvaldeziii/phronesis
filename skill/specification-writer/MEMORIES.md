---
name: skill-memories
version: 1.1.0
title: specification-writer Memories
created: 2026-11-18
updated: 2026-12-06
type: summary
---

# specification-writer Memories

<!-- toc-start: headings 2..6 -->

- [1. How to use this file](#1-how-to-use-this-file)
  - [1.1 When to read](#11-when-to-read)
  - [1.2 When to write](#12-when-to-write)
  - [1.3 How to write](#13-how-to-write)
  - [1.4 How the memory evolves](#14-how-the-memory-evolves)
- [2. Output and wording](#2-output-and-wording)
  - [2.1 Style and format](#21-style-and-format)
  - [2.2 Placement and naming](#22-placement-and-naming)
- [3. Inputs and sources](#3-inputs-and-sources)
  - [3.1 Where inputs come from](#31-where-inputs-come-from)
  - [3.2 Quirks and parsing](#32-quirks-and-parsing)
- [4. Steps and tools](#4-steps-and-tools)
  - [4.1 Commands and flags](#41-commands-and-flags)
  - [4.2 Machine and shell](#42-machine-and-shell)
- [5. Recurring requests](#5-recurring-requests)
  - [5.1 Patterns](#51-patterns)

<!-- toc-end -->

What users want from the specification-writer skill, kept across sessions:
standing preferences, corrections, repeated request patterns, and
facts a run verified while using this skill. Preferences for the
whole project go to the project's or harness's own memory file.
Knowledge from sources goes to the project's docs.

## 1. How to use this file

### 1.1 When to read

- **1.1.1** Read this file once [the skill](./SKILL.md) is loaded,
  before its first step of the session. When it is already in
  context, do not read it again.
- **1.1.2** Apply every entry that matches the request.
  - **1.1.2.1** An entry overrides a default of the skill and an
    entry of the project's or harness's own memory file, for work
    done with this skill only.
  - **1.1.2.2** An entry never overrides the project's own
    boundaries (for example its `AGENTS.md`); when the two conflict,
    follow the boundary and ask the user.
  - **1.1.2.3** An entry never changes a tool contract: a command, a
    flag, or a required frontmatter field.
- **1.1.3** Every heading and list item is numbered as
  [sectionize-markdown](../sectionize-markdown/SKILL.md)
  describes. Cite an item as `specification-writer MEMORIES.md item 2.1.3`; a
  new item takes the next free number in its subsection.

### 1.2 When to write

- **1.2.1** Write an entry when one of these happens while the skill
  is in use:
  - **1.2.1.1** The user states a requirement or preference for this
    skill that outlasts the current request ("always", "never", "from
    now on", "when you do X").
  - **1.2.1.2** The user corrects the skill's output or a step it
    took.
  - **1.2.1.3** The same kind of request comes for the second time;
    record the pattern and what the user wanted.
  - **1.2.1.4** A run verifies a reusable fact about the skill's
    inputs, hosts, or tools that the skill does not state.
  - **1.2.1.5** The user explicitly asks you to remember something
    for this skill.
- **1.2.2** Do not write:
  - **1.2.2.1** One-off values that only apply to the current
    request.
  - **1.2.2.2** Passwords, tokens, cookies, personal data, or
    anything the user asks to keep out.
  - **1.2.2.3** Preferences that hold for any work in the project;
    those go to the project's or harness's own memory file.
  - **1.2.2.4** Facts the skill or the project's docs already state;
    cite them instead.
  - **1.2.2.5** Guesses; only what the user said or a run showed.

### 1.3 How to write

- **1.3.1** Put the entry under the `###` subsection that fits.
  - **1.3.1.1** When none fits, add a `###` subsection with the next
    free number under the matching `##`, or a new `##` category with
    the next free number.
  - **1.3.1.2** Never put an entry directly under a `##`; its id
    would collide with a later subsection.
- **1.3.2** Use the knowledge-entry shape of sectionize-markdown
  section 4: a header line with the source tag and a short title,
  one child per fact, and a last child with the ref and the date.
- **1.3.3** Source tags: `user` (the user said it), `run` (a command
  or tool run showed it), `source` (a project file states it),
  joined with `+` when several agree.
- **1.3.4** The ref says where to check the fact: the user's request
  and its date, the command and its output line, or a file path.
- **1.3.5** Write the entry in the same turn, then tell the user
  which item was added or changed, for example "Saved to specification-writer
  MEMORIES.md item 2.1.1".
- **1.3.6** Bump `version` (patch for a changed entry, minor for a
  new entry or subsection) and set `updated` in the frontmatter on
  every change.
- **1.3.7** The change record lives in this file: the bumped
  `version` and `updated` of item 1.3.6, plus the entry's own ref
  and date. There is no separate log.
- **1.3.8** There is no save step. This file lives in the harness's
  skill directory, which is not a git repo, so run no commit or save
  command for it.

An entry looks like this:

```text
- **2.1.1** [user] "Reports open with the verdict"
  - **2.1.1.1** The report starts with pass or fail, then the evidence.
  - **2.1.1.2** Applies to every run of this skill.
  - **2.1.1.3** Ref: user request YYYY-MM-DD; added YYYY-MM-DD.
```

### 1.4 How the memory evolves

- **1.4.1** Before adding an entry, look for a near-duplicate in the
  same category; extend it instead and keep its id and its earliest
  date.
- **1.4.2** A finding that contradicts an entry becomes its next
  child, titled `OVERRIDE: ...`, with the new facts and its own ref.
- **1.4.3** An entry that no longer applies is marked
  **Superseded YYYY-MM-DD** with the reason; it is not deleted.
- **1.4.4** An entry that held for several uses graduates; mark it
  **Promoted YYYY-MM-DD** with the target.
  - **1.4.4.1** A rule for every run of the skill moves into
    [the skill](./SKILL.md).
  - **1.4.4.2** A preference that turns out to hold for all work in
    the project moves to the project's or harness's own memory file.
- **1.4.5** Never renumber ids; pages, log lines, and chats may cite
  them.
- **1.4.6** The frontmatter `version` and `updated` show when this
  file last changed; each entry's ref child shows when and why that
  entry was added.

## 2. Output and wording

What the skill produces and how it reads.

### 2.1 Style and format

### 2.2 Placement and naming

## 3. Inputs and sources

What the skill reads and where it comes from.

### 3.1 Where inputs come from

### 3.2 Quirks and parsing

## 4. Steps and tools

How the skill's commands and the machine behave.

### 4.1 Commands and flags

### 4.2 Machine and shell

## 5. Recurring requests

Requests that come back, and what the user wanted each time.

### 5.1 Patterns
