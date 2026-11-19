---
name: llm-wiki-mod
title: LLM Wiki Pattern
version: 1.4.1
updated: 2026-10-06
type: concept
tags: [wiki, schema]
---

# LLM Wiki

A persistent knowledge base of interlinked markdown. The pattern
comes from
[Andrej Karpathy's LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f).
Page rules are in [schema](../../../wiki/schema.md). Commands and
the edit loop are in the [Fiona skill](./SKILL.md).

- [1. Core idea](#1-core-idea)
- [2. Layers](#2-layers)
- [3. Operations](#3-operations)
- [4. Index and log](#4-index-and-log)
- [5. Page rules](#5-page-rules)
- [6. Why this works](#6-why-this-works)
- [7. Scope](#7-scope)

## 1. Core idea

Sources are read once and compiled into wiki pages. Later questions
use those pages. Cross-references, contradictions, and synthesis
stay in the files. Each new source and each filed answer adds to
that store.

The human curates sources and asks the questions. The agent writes
the pages, updates cross-references, and keeps the bookkeeping.

## 2. Layers

Three layers. The directory tree in
[schema](../../../wiki/schema.md) is the map.

### 2.1. Raw sources

`raw/` is the archive. The agent adds new sources there and never
edits, moves, or deletes one already archived.
`ingest/` is the drop zone for files that still need parsing.
`personal/` holds user notes and is read-only, including the
directory itself.

### 2.2. The wiki

`wiki/` is agent-owned markdown. Synthesized pages go in
`concepts/`, `entities/`, `comparisons/`, and `queries/`. Source
summaries that back those pages go in `sources/`. The agent creates
pages, revises them when a new source arrives, and keeps links
consistent.

### 2.3. The schema

[schema](../../../wiki/schema.md) states file names, frontmatter,
tags, when to create a page, and the directory tree.
[AGENTS.md](../../../AGENTS.md) is the entry point. It loads the
[Fiona skill](./SKILL.md) for commands and the edit loop. When a
convention changes, change the schema. Leave the tree in that one
file.

## 3. Operations

### 3.1. Ingest

Put a new source in `ingest/`. The agent reads it, writes the
summary under `wiki/`, updates [index](../../../wiki/index.md),
updates the entity and concept pages the source touches, and
appends one dated line to [log](../../../wiki/log.md). One source
can touch many pages. Take sources one at a time when the summary
should be checked before the next file.

After the archive step, the source lives under `raw/` and is not
edited again.

An ingest has two phases. A tool fetches the source, archives it
under `raw/`, and converts it into a page marked `status: raw`.
The agent then refines that page, updates the pages it touches,
and marks it `status: refined`. The steps are section 18 of the
[Fiona skill](./SKILL.md).

### 3.2. Query

Ask against the wiki. The agent reads the index, opens the pages
that apply, and answers with citations. File a comparison, an
analysis, or a connection that should outlive the chat under
`wiki/queries/` or `wiki/comparisons/`.

### 3.3. Lint

Check the wiki for contradictions, claims a newer source has
replaced, pages with no inbound links, concepts that need their
own page, missing cross-references, and gaps a source could fill.
The health command is `fiona-assistant wiki sanity`. Style,
frontmatter, and link checks are in the [Fiona skill](./SKILL.md).

## 4. Index and log

[index](../../../wiki/index.md) is the catalog. Each page has a
link and a one-line summary, grouped by section. Update it when
a page is added. Read it first when answering a query.

[log](../../../wiki/log.md) is append-only. Each entry is one
dated bullet:

```text
- YYYY-MM-DD - what happened
```

Bump `version` and `updated` on `log.md` when appending. The log
is the timeline of ingests, queries, and lint passes.

Git holds the before and after of each entry. Every ingest cycle
and every housekeeping pass ends in one commit, so one source or
one cleanup can be reviewed or undone on its own.

## 5. Page rules

File names, frontmatter, tags, links, and when to create or split
a page are in [schema](../../../wiki/schema.md). How to fill the
frontmatter and the quality signals is section 15 of the
[Fiona skill](./SKILL.md). This file does not repeat them.

## 6. Why this works

Cross-references, summaries that still match the sources, and notes
where a new source disagrees with an older claim are the work that
usually gets dropped. The agent does that work on each ingest, so
the wiki stays current as it grows.

The human chooses sources, directs the analysis, and decides what
the pages mean. The agent does the filing.

## 7. Scope

This file states the pattern. The directory tree stays in
[schema](../../../wiki/schema.md). Commands stay in the
[Fiona skill](./SKILL.md). An Obsidian graph, Marp slides,
Dataview, or a local search engine can sit beside the wiki. This
wiki does not require them.
