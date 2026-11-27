---
name: phronesis-audit
version: 0.17.0
description: Open audit items for phronesis after the 0.17.0 change.
title: phronesis audit
---

# phronesis audit

<!-- toc-start: headings 2..6 -->

- [1. About this file](#1-about-this-file)
- [3. Security and trust](#3-security-and-trust)
- [4. Distribution readiness](#4-distribution-readiness)
- [6. Strengths to keep](#6-strengths-to-keep)
- [7. Suggested order of work](#7-suggested-order-of-work)
- [8. Open items at 0.17.0](#8-open-items-at-0170)

<!-- toc-end -->

## 1. About this file

- **1.1** A review of [SPEC](./SPEC.md) at phronesis 0.16.0 (commit
  `4e16539`), checked against `src/phronesis/`; the diagrams are in
  [structure](./structure.md).
- **1.2** Every heading and list item has a stable id. Cite an item
  as `audit item 2.3`; new items take the next free number, and a
  finding that changes an entry becomes its `OVERRIDE:` child.
  Resolved items are removed, so the numbers you see have gaps.
- **1.3** Each finding names its severity in the title: blocker,
  flaw, hardening, gap, or note.
- **1.4** Verdict: the core is well built, but it is not ready for
  public release yet.
  - **1.4.1** The spec-first workflow, the harness abstraction, the
    strict front-matter checks, and the protected-file model are
    solid; the test suite passes (246 tests at 0.17.0).
  - **1.4.2** The four blockers from 0.16.0 (items 2.1, 2.2, 3.1,
    and 4.1) are resolved and removed from this file. What remains
    before a public release is in section 8.

## 3. Security and trust

- **3.1** [code+spec] "Gap: feeds are not signed"
  - **3.1.4** For an archive, the URL and its sha256 come from the
    same unsigned feed, so the hash only protects against a bad
    mirror, not against a compromised feed.
  - **3.1.6** Fix: optionally sign feeds (minisign or sigstore).
    Deferred by the owner's decision.

## 4. Distribution readiness

- **4.2** [repo] "Blocker: the release pipeline has stalled"
  - **4.2.3** The README links point to a self-hosted Gitea that
    outsiders may not reach, so a public mirror is still needed.
  - **4.2.4** The name `phronesis` is already published on PyPI as
    0.16.0 with this project's summary. Confirm that the owner
    account on PyPI is the owner's.
  - **4.2.5** Open: push the release commit and tag, run the CI
    workflows (neither has run yet), set up PyPI trusted publishing,
    and create the public mirror. The PyPI upload itself is the
    owner's decision. Both workflows now have the full matrix (Linux,
    macOS, Windows; Python 3.11 to 3.13). The Gitea one has not run
    yet, and its runner labels may need changing on your install.
  - **4.2.6** Ref: SPEC section 12; `git tag`; `dist/`; added
    2026-11-27.
- **4.3** [code+spec] "Flaw: Windows is untested"
  - **4.3.3** The config directory paths are specified for Windows,
    and the fallback editor is `notepad` there, but the code has not
    been run on Windows.
  - **4.3.4** Ref: SPEC items 1.5, 10.1, 14.8; added 2026-11-27.

## 6. Strengths to keep

- **6.1** [code+spec] "Design choices worth keeping"
  - **6.1.1** The spec comes first, every rule has a citable number,
    and tests map to modules.
  - **6.1.2** Front matter is strict for anything that writes and
    lenient only for `list`, so phronesis never deletes a skill it
    cannot fully read.
  - **6.1.3** The uninstall guard checks `SKILL.md` and its `name`
    before running `rmtree`.
  - **6.1.4** The protected-file tag is declared by each feed
    instead of a hardcoded `MEMORIES.md` rule.
  - **6.1.5** Archives require sha256; zip extraction refuses
    absolute paths, `..`, and symlinks; tar uses the `data` filter;
    symlinks are skipped during copy.
  - **6.1.6** The `files` whitelist means a fetched repository's
    whole tree never lands in an agent's skill directory.
  - **6.1.7** Feeds carry no version, so publishers have nothing
    extra to update per release; a sound trade as long as the feed
    cache keeps it cheap.
  - **6.1.8** Ref: SPEC items 4.8, 6.6, 6.8, 14.2; added 2026-11-27.

## 7. Suggested order of work

- **7.6** Push the release and run CI on Gitea and GitHub, create
  the public mirror, and decide on the PyPI upload (items 4.2, 4.3).

## 8. Open items at 0.17.0

Only the items still open after the 0.17.0 change are listed here.
Each needs a decision or an outward action from the owner, so none
of them was done in the code.

| Item | Status | Where |
| --- | --- | --- |
| 3.1.6 signed feeds | Deferred by the owner's decision. The git-without-pin warning is done. | `sources.fetch` |
| 4.2 release pipeline | Partly: CHANGELOG, CI workflows (Gitea now has the 3-OS matrix), and the local tag v0.17.0 are in place. Open: pushing, running CI, the GitHub mirror, and the PyPI upload (owner's decision: no upload yet) | CHANGELOG.md, workflows |
| 4.2.4 PyPI owner account | Name is taken by this project. Owner to confirm the PyPI account is theirs. | none |
| 4.3 Windows | Partly: git documented, Python 3.11.4 floor, `notepad` fallback. Open: Windows has not been tested. | README, pyproject |

Re-checked 2026-11-27: `autotest.py` passes every check, including
the per-module coverage floors, and the 246 tests pass. The code
behind the removed items was also checked by reading it: atomic
writes and `os.replace` (state.py, sources.py), the `flock` lock
(state.py), the git protocol and prompt settings (sources.py), the
download timeout, and the Python 3.11.4 floor (pyproject.toml).
