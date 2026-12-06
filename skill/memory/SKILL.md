---
name: memory
category: productivity
description: Give a skill its own memory, a MEMORIES.md beside its SKILL.md.
author: nvaldez
version: 1.1.0
dependencies: ["builtin.sectionize-markdown>=1.0.0"]
created: 2026-10-15
updated: 2026-12-06
---

# Skill Memory

<!-- toc-start: headings 2..6 -->

- [1. What a skill memory is](#1-what-a-skill-memory-is)
- [2. Give a skill memory](#2-give-a-skill-memory)
- [3. Wire it into the skill](#3-wire-it-into-the-skill)
- [4. Use a skill memory](#4-use-a-skill-memory)

<!-- toc-end -->

A skill with memory keeps what its users want from that skill across
sessions, in a `MEMORIES.md` file beside its `SKILL.md`. The blank
file to copy is [MEMORIES](./MEMORIES.md). The project's or
harness's own memory file stays as it is; this skill does not replace
it.

Every heading and list item is numbered as
[sectionize-markdown](../sectionize-markdown/SKILL.md)
describes. Cite a rule as `memory skill item 2.3`.

## 1. What a skill memory is

- **1.1** One file per skill: `MEMORIES.md` in the skill's folder,
  next to its `SKILL.md`.
- **1.2** It holds facts about operating that one skill:
  - **1.2.1** Preferences for the skill's output.
  - **1.2.2** Corrections to the skill's steps or results.
  - **1.2.3** Request patterns that came back for that skill.
  - **1.2.4** Facts a run verified about the skill's inputs, hosts,
    and tools.
- **1.3** It does not hold:
  - **1.3.1** Knowledge from sources; that belongs in the project's
    docs.
  - **1.3.2** Preferences for the whole project; those go to the
    project's or harness's own memory file.
  - **1.3.3** Passwords, tokens, cookies, or personal data.
- **1.4** Precedence, from strongest to weakest:
  - **1.4.1** The project's own boundaries (for example its
    `AGENTS.md`) and tool contracts (commands, flags, required
    frontmatter).
  - **1.4.2** The skill's `MEMORIES.md`, for work done with that skill.
  - **1.4.3** The project's or harness's own memory file.
  - **1.4.4** The defaults in the skill's `SKILL.md`.

## 2. Give a skill memory

- **2.1** Give a skill memory when the user asks for a skill with
  memory, or when the same correction to one skill comes a second
  time.
- **2.2** A skill lives in the folder its harness keeps skills in.
  A skill installed by phronesis can also get a memory: its
  `MEMORIES.md` is protected, so an update leaves the file alone.
- **2.3** Copy [MEMORIES](./MEMORIES.md) to
  `<skill-folder>/MEMORIES.md`. Never edit the template copy in this
  folder.
- **2.4** In the copy:
  - **2.4.1** Set frontmatter `name` to `<skill>-memories`, `version`
    to `1.0.0`, and `created` and `updated` to today.
  - **2.4.2** Replace every `SKILL_NAME` with the skill's name.
  - **2.4.3** Rename the empty categories in sections 2 to 5 to fit
    the skill, or keep them. Leave section 1 as it is.
- **2.5** Add the memory section of section 3 to the skill's
  `SKILL.md` and bump that file's `version`.
- **2.6** The change record is the copy's own `version` and `updated`
  (item 2.4.1). Write no log line and run no save command: the file
  lives in the harness's skill directory, which is not a git repo.

## 3. Wire it into the skill

- **3.1** The skill's `SKILL.md` gets this section as its last
  numbered section, with `N` set to that section's number:

```markdown
## N. Memory

- **N.1** After loading this skill, read [MEMORIES](./MEMORIES.md)
  once per session. When it is already in context, do not read it
  again.
- **N.2** Update it whenever an important memory about this skill
  comes up: a lasting preference, a correction, a repeated request,
  or a fact a run verified. Also update it whenever the user
  explicitly asks you to remember something for this skill.
  Section 1 of that file says how.
```

- **3.2** Keep the link relative (`./MEMORIES.md`) so the skill still
  finds its memory after a move.

## 4. Use a skill memory

- **4.1** Section 1 of each skill's `MEMORIES.md` is the rule for
  reading and writing it. This file does not repeat it.
- **4.2** Pick the narrowest memory that covers the fact:
  - **4.2.1** It only matters while one skill runs: that skill's
    `MEMORIES.md`.
  - **4.2.2** It matters for any work in the project: the project's
    or harness's own memory file.
  - **4.2.3** When unsure, ask the user which one.
- **4.3** When a request uses a skill that has no memory and a
  memory comes up, write it to the project's or harness's own memory
  file and suggest giving the skill one (section 2).
