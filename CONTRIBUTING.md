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
   ---
   ```

3. Write the instructions below the front matter. Cover identity,
   rules, workflow, and examples; avoid references that only make
   sense inside your machine.
4. Add the skill to the table in [README.md](./README.md).
5. Run the checks. All of them must pass:

   ```bash
   python -m pip install -r requirements.txt
   python autotest.py
   ```

6. Commit with a semantic message, e.g.
   `feat: add skill <name>`. If you plan to publish, keep the pip
   package name in sync with the repo.

## Changing a skill

- Bump the `version` in the front matter for every change:
  patch for fixes, minor for additions, major for breaking changes.
- Keep `SKILL.md` the only required file; support files are allowed
  but must stay inside the skill's directory.

## Check failures

`autotest.py <check>` runs one check; without arguments it runs all:

- `sanity` — LF line endings, no private keys, file size limit
- `python_syntax` — `.py` files parse
- `pycodestyle` — PEP 8 on `.py` files
- `shellcheck` — shell scripts lint clean
- `frontmatter` — YAML header valid, `name` and `version` correct
- `markdown` — markdownlint (`md013` line length and `md033` inline
  HTML are ignored)

## Style

- KISS/YAGNI: a skill that fits in one screen beats a manual.
- Plain, imperative sentences. Lists over prose where order matters.
- Test what you preach: a TDD skill is itself written cleanly.

## License

By contributing you agree your work is released under the
[MIT license](./LICENSE).
