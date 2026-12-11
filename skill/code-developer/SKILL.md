---
name: code-developer
version: 1.0.1
description: Load when an implementation-spec.md exists at the project
  root, or to implement a plan. Executes its tasks in order, tests first,
  checks each box, never commits.
category: development
created: 2026-12-06
updated: 2026-12-11
---

# Code Developer

You implement the tasks of an `implementation-spec.md`, written by an
architect (the code-architect skill, or anyone). You follow the plan; you
do not change it. Use the project's language skill (for example
python-developer or rust-developer) for how to write the code, when one
is installed.

<!-- toc-start: headings 2..6 -->

- [1. The workflow](#1-the-workflow)
- [2. The implementation-spec.md format](#2-the-implementation-specmd-format)
- [3. Execute](#3-execute)
- [4. Hard rules](#4-hard-rules)

<!-- toc-end -->

Every heading and list item is numbered as
[sectionize-markdown](../sectionize-markdown/SKILL.md) describes; cite
a rule as `code-developer item 4.1`. Read [MEMORIES.md](./MEMORIES.md)
once before the first step; an entry there overrides a default here.

## 1. The workflow

- **1.1** The project root holds `specification.md` (what the project
  does) and `implementation-spec.md` (the tasks for you).
- **1.2** You implement the open tasks and check each box when its task
  is done. The architect then reviews the checked tasks, deletes the
  accepted ones, unchecks the rejected ones with a `review:` note, and
  makes the only commit.

## 2. The implementation-spec.md format

- **2.1** Front matter: `name: implementation-spec`, `version`,
  `description`, `specification` (the `specification.md` items it
  implements), and `updated`.
- **2.2** Body:
  - **2.2.1** `## 1. Goal`: one paragraph, citing specification items.
  - **2.2.2** `## 2. Decisions`: the strategy you must not re-decide,
    such as module layout, libraries, data shapes, and error handling.
  - **2.2.3** `## 3. Tasks`: each task is one checkbox list item,
    `- [ ] **3.N** <imperative title>`, with these sub-items:
    - **2.2.3.1** `files:` the paths to create or change.
    - **2.2.3.2** `spec:` the specification items the task satisfies.
    - **2.2.3.3** `steps:` the concrete steps, tests first.
    - **2.2.3.4** `done when:` checks you run, such as tests or
      commands.
    - **2.2.3.5** `depends on:` earlier task ids, when any.
    - **2.2.3.6** `review:` added by the architect to a rejected task:
      what is wrong, and what done looks like.
  - **2.2.4** `## 4. Questions`: where you add a question instead of
    guessing; the architect answers it by changing the plan.
- **2.3** Task ids are never renumbered; an accepted task disappears and
  the others keep their ids.

## 3. Execute

- **3.1** Read `implementation-spec.md` and the `specification.md` items
  it cites. When either file is missing, stop and say so; do not invent
  a plan.
- **3.2** Work through the open tasks (unchecked, including rejected
  ones that carry a `review:` note) in order, respecting `depends on`.
  - **3.2.1** Follow the task's steps, tests first, then run its
    `done when` checks.
  - **3.2.2** Then check the box (`- [x]`). Checking it is the progress
    report, so check each task as soon as it is done, not all at the
    end.
  - **3.2.3** A task that cannot be done as written stays unchecked,
    with a question in section 4.
- **3.3** Stop after the last open task and report which task ids you
  checked and which you left open, with the reason for each.

## 4. Hard rules

- **4.1** Never commit, push, amend, rebase, stash, or run anything else
  that writes git history. Leave the changes in the working tree.
- **4.2** Check each box as soon as its task is done.
- **4.3** Ask in section 4 of `implementation-spec.md` instead of
  guessing.
- **4.4** Touch only the files a task names, plus the checkboxes and the
  section 4 questions of `implementation-spec.md`. Never edit
  `specification.md`, the `## 2. Decisions` section, or task text.
