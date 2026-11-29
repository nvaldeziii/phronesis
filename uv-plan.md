---
name: uv-plan
version: 0.1.0
description: Plan for adopting uv to install, develop, test, and release phronesis.
title: phronesis plan, uv integration
---

# phronesis plan: uv integration

How phronesis can adopt [uv](https://docs.astral.sh/uv/) for
installing, developing, CI, and releasing. Written 2026-11-29 against
phronesis 0.18.0 and uv 0.11.26, after the same change landed in
daedalus 0.31.0 (its `plan-uv-integration.md`). Cite an item as `uv
plan item N.M`. Nothing here is behavior yet: each phase changes
[SPEC](./SPEC.md) first.

<!-- toc-start: headings 2..6 -->

- [1. Verdict](#1-verdict)
- [2. Where pip and pipx are used today](#2-where-pip-and-pipx-are-used-today)
- [3. Changes that alter usage](#3-changes-that-alter-usage)
- [4. Decisions for the owner](#4-decisions-for-the-owner)
- [5. Phase 1: install phronesis with uv](#5-phase-1-install-phronesis-with-uv)
- [6. Phase 2: dependency group, uv.lock, and a lighter wheel](#6-phase-2-dependency-group-uvlock-and-a-lighter-wheel)
- [7. Phase 3: CI with uv](#7-phase-3-ci-with-uv)
- [8. Phase 4: publish with uv build](#8-phase-4-publish-with-uv-build)
- [9. Not adopted](#9-not-adopted)
- [10. Risks](#10-risks)
- [11. Verification checklist](#11-verification-checklist)

<!-- toc-end -->

## 1. Verdict

- **1.1** Feasible and the smallest of the three repositories.
  phronesis installs skills by copying files from git or archives; it
  never installs Python packages or builds environments at run time.
  uv is an install, development, CI, and release tool only, and
  **phronesis does not need uv as a runtime dependency**.
- **1.2** The best gains, in order:
  - **1.2.1** A much lighter install (uv plan item 6.3).
    `daedalus-tools` is a runtime dependency today but only
    `autotest.py` imports it. Since daedalus-tools 0.31.0 that pulls
    ruff, pymarkdownlnt, shellcheck-py, html5lib, esprima, and the uv
    binary (about 15 to 20 MB on its own) into every `pipx install
    phronesis`. Moving it to the `dev` group leaves `pyyaml` and
    `argcomplete`, which is what SPEC item 10.2 already says.
  - **1.2.2** One install tool for users: `uv tool install phronesis`
    replaces pipx (uv plan item 5.1).
  - **1.2.3** A locked dev and CI environment from one `uv.lock`, and a
    CI install step that takes seconds instead of minutes on each of
    the nine matrix jobs (uv plan item 7.1).
  - **1.2.4** `publish.py` builds with `uv build`, and its tooling hint
    stops naming `pipx inject` (uv plan item 8.1).
- **1.3** The checkout already uses `.venv` (`autotest.py` docstring,
  SPEC item 12.1 `.venv/bin/python publish.py`), which is exactly where
  `uv sync` puts the environment. Those commands keep working
  unchanged.

## 2. Where pip and pipx are used today

| Place | What it does | SPEC |
| --- | --- | --- |
| README "Install" | `pipx install phronesis` (or `pip install phronesis`) | 1.3 |
| README "Run all checks", CONTRIBUTING step 7 | `pip install -r requirements.txt`, `pip install -e .` | 10.4 |
| `requirements.txt` | Runtime (pyyaml, argcomplete), check tools, `build` and `twine`; not `daedalus-tools`, which comes through `-e .` | 9.5, 12.10 |
| `pyproject.toml` | Runtime dependencies `pyyaml`, `argcomplete`, `daedalus-tools>=0.29.0,<1` | 10.2 |
| `.gitea/workflows/ci.yml`, `.github/workflows/ci.yml` | Identical: 3 OS x 3 Python matrix, upgrade pip, `pip install -r requirements.txt`, `pip install -e .`, `python autotest.py` | 9 |
| `publish.py` | Probes `python -m build` and `python -m twine`, hint `pipx inject phronesis build twine`; `python -m build`; `twine check`; `twine upload` | 12.1 to 12.5 |
| `src/phronesis/cli.py` `register_script_path` | Finds `register-python-argcomplete` beside `sys.executable`, then on `PATH` | 13.3 |

- **2.1** SPEC item 10.2 lists only `pyyaml` and `argcomplete` as
  runtime dependencies; `pyproject.toml` also lists `daedalus-tools`.
  The SPEC and the package already disagree; Phase 2 makes the package
  match the SPEC (uv plan item 6.3).

## 3. Changes that alter usage

- **3.1** **Recommended install tool changes from pipx to uv.** Users
  run `uv tool install phronesis` and `uv tool upgrade phronesis`.
  pipx and pip keep working, because the wheel is unchanged. README
  shows uv first. Users who installed with pipx should not install with
  uv as well (two `phronesis` commands on `PATH`); the switch is `pipx
  uninstall phronesis`, then `uv tool install phronesis`. Installed
  skills and `sources.json` live outside the tool environment and
  survive the switch.
- **3.2** **`daedalus` is no longer installed with phronesis** (uv plan
  item 6.3). Anyone who relied on `pip install phronesis` to get the
  `daedalus` command or the `daedalus.linter` module must install
  daedalus-tools on its own. fiona-assistant is not affected: it
  declares daedalus-tools itself.
- **3.3** **Contributors use `uv sync`.** `pip install -r
  requirements.txt` plus `pip install -e .` keeps working for one
  release (uv plan item 6.4).

## 4. Decisions for the owner

- **4.1** Move `daedalus-tools` from `[project] dependencies` to the
  `dev` group. Recommended: **yes**. It is used only by `autotest.py`
  (SPEC 9.7), and the move makes SPEC item 10.2 true. Against: a
  breaking change for anyone using phronesis to get daedalus (uv plan
  item 3.2), so it needs a CHANGELOG note and a minor version bump.
- **4.2** Keep both CI files. Recommended: keep both, changed the same
  way, because the repository is mirrored to GitHub. A gate (uv plan
  item 7.4) fails when they differ.
- **4.3** Release upload. Recommended: keep `twine upload` (SPEC item
  12.5 relies on `~/.pypirc`, which `uv publish` does not read).
  Switch only together with PyPI trusted publishing, as its own
  change.

## 5. Phase 1: install phronesis with uv

Docs only; no code change.

- **5.1** README "Install":

  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh   # or: winget install astral-sh.uv
  uv tool install phronesis
  uv tool update-shell        # once: puts ~/.local/bin on PATH
  phronesis --init            # tab completion (SPEC section 13)
  uv tool upgrade phronesis
  ```

  The pipx and pip lines stay as the second option, plus the pipx to
  uv switch of uv plan item 3.1.
- **5.2** SPEC item 1.3 names both `uv tool install` and `pipx
  install`. SPEC items 13.1 and 13.3 add the uv tool environment to
  the places `register-python-argcomplete` is found (it sits beside
  the tool's `python`, as in a pipx venv; this was checked for
  daedalus 0.31.0, and must be checked here, uv plan item 11.2).
- **5.3** Done when: a fresh `uv tool install phronesis` on Linux and
  Windows gives working `phronesis catalog`, `phronesis install
  <skill>`, and, on Linux, `phronesis --init`.

## 6. Phase 2: dependency group, uv.lock, and a lighter wheel

- **6.1** `pyproject.toml`: add `[dependency-groups] dev = [...]` with
  the tools of `requirements.txt` (pycodestyle, pymarkdownlnt,
  shellcheck-py, setuptools, pytest, pytest-cov, build, twine) plus
  `daedalus-tools>=0.29.0,<1`. Keep setuptools as the build backend
  (uv plan item 9.2).
- **6.2** Commit `uv.lock`. Contributors run `uv sync`, then `uv run
  python autotest.py`. README "Run all checks" and CONTRIBUTING step 7
  show the uv commands first and the pip commands second.
- **6.3** Remove `daedalus-tools` from `[project] dependencies` (uv
  plan item 4.1). The runtime list becomes `pyyaml` and `argcomplete`,
  matching SPEC item 10.2. A test asserts the wheel's `Requires-Dist`
  is exactly those two.
- **6.4** Keep `requirements.txt` for one release, generated by `uv
  export --only-group dev --format requirements-txt --no-hashes
  --no-header --no-annotate`, and add a test that fails when it
  drifts from `uv.lock` (the daedalus `test_requirements_txt_matches_the_lock`
  pattern). SPEC items 9.5 and 12.10 point at the `dev` group.
- **6.5** Done when: `uv sync --locked` from a clean clone and `uv run
  python autotest.py` pass; a wheel built from the tree installs
  without daedalus-tools.

## 7. Phase 3: CI with uv

- **7.1** Both workflow files: replace the pip step with
  `astral-sh/setup-uv` (pinned uv version), then `uv sync --locked
  --python ${{ matrix.python }}` and `uv run python autotest.py`.
  `actions/setup-python` can go: uv provides the matrix Python.
- **7.2** `--locked` fails the job when `uv.lock` is stale.
- **7.3** The matrix stays 3 OS x 3 Python. `requires-python` stays
  `>=3.11.4` (tarfile data filter, audit 4.3.2); uv picks the newest
  3.11 patch for the `3.11` row.
- **7.4** Add a sanity check that `.gitea/workflows/ci.yml` and
  `.github/workflows/ci.yml` are byte-identical (uv plan item 4.2).
- **7.5** Done when: all nine jobs are green on GitHub, and the Gitea
  job is green on the runners it has.

## 8. Phase 4: publish with uv build

- **8.1** `publish.py`: probe the `uv` binary and `python -m twine`
  instead of `build` and `twine`; build with `uv build` (same
  setuptools backend, same sdist then wheel chain); keep `twine check`
  and `twine upload` (uv plan item 4.3). The exit 5 hint becomes `uv
  sync` in the checkout, instead of `pipx inject phronesis build
  twine`. This is the same change as daedalus `publish` 1.1.0.
- **8.2** SPEC items 12.1, 12.2, and 12.4 change first;
  `test/test_publish.py` stubs `uv build`.
- **8.3** Done when: `.venv/bin/python publish.py` (no `--upload`)
  builds the same `dist/` file list as today, with `skill/` in both
  artifacts (SPEC item 12.8), and `twine check` passes.

## 9. Not adopted

- **9.1** uv as a runtime dependency. phronesis copies skill files; it
  never installs packages.
- **9.2** The `uv_build` backend. It cannot express the `package-dir`
  mapping of `phronesis._skills` to `skill/` (SPEC item 10.3).
  setuptools stays.
- **9.3** PEP 723 blocks. Skills are `SKILL.md` files with no Python,
  and the repository scripts (`autotest.py`, `publish.py`) run inside
  the dev environment.
- **9.4** `uv publish`, until trusted publishing (uv plan item 4.3).

## 10. Risks

- **10.1** uv plan item 6.3 is a breaking change for anyone who used
  phronesis to get daedalus (uv plan item 3.2). Bump the minor version
  and name it in the CHANGELOG.
- **10.2** uv is 0.x. Pin the uv version in both CI files and bump it
  deliberately.
- **10.3** The Gitea runner may not offer macOS or Windows; that is
  true today and does not change with uv.

## 11. Verification checklist

Run before each phase ships; record results here.

- **11.1** `uv tool install phronesis` and `uv tool upgrade phronesis`
  on Linux and Windows.
- **11.2** `phronesis --init` finds `register-python-argcomplete` in
  the uv tool environment.
- **11.3** `uv sync --locked` from a clean clone; `uv run python
  autotest.py` passes.
- **11.4** The wheel's `Requires-Dist` is `pyyaml` and `argcomplete`
  only, and fiona-assistant still installs and passes its tests with
  that phronesis.
- **11.5** `publish.py` builds the same `dist/` file list with `uv
  build` as with `python -m build`.
- **11.6** All CI matrix jobs are green with the uv steps.
