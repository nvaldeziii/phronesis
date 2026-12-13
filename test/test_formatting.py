"""Formatting tests: table layout and the description wrapping (SPEC items 3.3.1 to 3.3.5)."""
import phronesis.formatting as fmt


class FakeSkill:
    def __init__(self, description, source="builtin", id="builtin.specification-writer",
                 dependencies=()):
        self.name = "specification-writer"
        self.version = "1.2.0"
        self.category = "development"
        self.source = source
        self.id = id
        self.description = description
        self.dependencies = dependencies


def forces_plain(monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")


def test_format_list_starts_with_version_line(monkeypatch):
    forces_plain(monkeypatch)
    assert fmt.format_list("Phronesis Version: 0.1.0", []).startswith("Phronesis Version: 0.1.0")


def test_no_skills_is_just_the_version_line(monkeypatch):
    forces_plain(monkeypatch)
    assert fmt.format_list("Phronesis Version: 0.1.0", []) == "Phronesis Version: 0.1.0"


def test_table_header_and_row(monkeypatch):
    forces_plain(monkeypatch)
    monkeypatch.setattr(fmt, "wrap_width", lambda: 80)
    out = fmt.format_list("Phronesis Version: 0.1.0", [FakeSkill("a description")])
    lines = out.splitlines()
    assert lines[0] == "Phronesis Version: 0.1.0"
    assert lines[1] == ""
    assert lines[2] == ("id                            version  category")
    assert lines[3] == ("----------------------------  -------  " + "-" * 11)
    assert lines[4] == "builtin.specification-writer  1.2.0    development"
    assert lines[5] == fmt.DESCRIPTION_INDENT + "a description"
    assert all(line == line.rstrip() for line in lines)  # no trailing spaces


def test_table_bare_name_id_cell(monkeypatch):
    forces_plain(monkeypatch)
    out = fmt.format_list("Phronesis Version: 0.1.0",
                          [FakeSkill("my own skill", source="untracked",
                                     id="homemade")])
    lines = out.splitlines()
    assert lines[2] == ("id        version  category     source")
    assert lines[3] == ("--------  -------  -----------  ---------")
    assert lines[4] == "homemade  1.2.0    development  untracked"


def test_requires_column_holds_names_and_hides_the_matching_source(monkeypatch):
    forces_plain(monkeypatch)
    monkeypatch.setattr(fmt, "wrap_width", lambda: 80)
    skills = [FakeSkill("needs company", source="acme", id="acme.top",
                        dependencies=("acme.mid>=1.0.0", "builtin.memory")),
              FakeSkill("alone", source="acme", id="acme.alone")]
    out = fmt.format_list("Phronesis Version: 0.1.0", skills)
    lines = out.splitlines()
    assert lines[2] == "id          version  category     requires"
    assert lines[3] == ("----------  -------  -----------  " + "-" * 11)
    assert "acme.top    1.2.0    development  mid, memory" in lines
    assert "acme.alone  1.2.0    development" in lines  # empty cell, no padding
    assert "source" not in lines[2]  # the id group already says it (SPEC 6.17)


def test_requires_column_wraps_under_the_row(monkeypatch):
    forces_plain(monkeypatch)
    monkeypatch.setattr(fmt, "wrap_width", lambda: 60)
    skills = [FakeSkill("needs company", source="acme", id="acme.top",
                        dependencies=("a.one-and-two>=1.0.0", "b.two",
                                      "c.three", "d.four", "e.five"))]
    out = fmt.format_list("Phronesis Version: 0.1.0", skills)
    lines = out.splitlines()
    row = next(line for line in lines if line.startswith("acme.top"))
    assert row.endswith("one-and-two, two, three,")
    continuation = lines[lines.index(row) + 1]
    assert continuation == " " * 32 + "four, five"  # aligned to the column start


def test_narrow_terminal_falls_back_to_the_requires_line(monkeypatch):
    forces_plain(monkeypatch)
    monkeypatch.setattr(fmt, "wrap_width", lambda: 40)
    skills = [FakeSkill("d", id="builtin.sectionize-markdown",
                        dependencies=("acme.mid>=1.0.0",))]
    out = fmt.format_list("Phronesis Version: 0.1.0", skills)
    lines = out.splitlines()
    assert "requires" not in lines[2]  # no column header
    assert ("        requires: acme.mid>=1.0.0" in lines)


def test_show_mode_keeps_the_full_requires_line(monkeypatch):
    forces_plain(monkeypatch)
    monkeypatch.setattr(fmt, "wrap_width", lambda: 80)
    skills = [FakeSkill("d", id="acme.top",
                        dependencies=("acme.mid>=1.0.0",))]
    out = fmt.format_list("Phronesis Version: 0.1.0", skills,
                          requires_line=True)
    lines = out.splitlines()
    assert "requires" not in lines[2]  # no column header
    assert "        requires: acme.mid>=1.0.0" in lines


def test_id_cell_colorizes_the_name_part(monkeypatch):
    monkeypatch.setenv("FORCE_COLOR", "1")
    monkeypatch.delenv("NO_COLOR", raising=False)
    cell = fmt.id_cell("builtin.specification-writer", 29)
    assert cell == ("builtin.\033[32mspecification-writer \033[0m")


def test_id_cell_bare_id_is_all_green(monkeypatch):
    monkeypatch.setenv("FORCE_COLOR", "1")
    monkeypatch.delenv("NO_COLOR", raising=False)
    assert fmt.id_cell("homemade", 8) == "\033[32mhomemade\033[0m"


def test_long_descriptions_wrap_indented(monkeypatch):
    forces_plain(monkeypatch)
    monkeypatch.setattr(fmt, "wrap_width", lambda: 80)
    long_text = " ".join(["word"] * 60)
    out = fmt.format_list("Phronesis Version: 0.1.0", [FakeSkill(long_text)])
    description_lines = [line for line in out.splitlines() if line.startswith(" " * 8)]
    assert len(description_lines) > 1
    for line in description_lines:
        assert len(line.rstrip()) <= 80


def test_wrapping_never_splits_a_long_word():
    wide = fmt.wrapped_description("x" * 100, 40)
    assert wide == [fmt.DESCRIPTION_INDENT + "x" * 100]


def test_colors_respect_no_color_over_force_color(monkeypatch):
    class Tty:
        def isatty(self):
            return True

    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("FORCE_COLOR", "1")
    assert fmt.colors_enabled(Tty()) is False
    monkeypatch.setenv("NO_COLOR", "")
    assert fmt.colors_enabled(Tty()) is True
    monkeypatch.delenv("FORCE_COLOR")
    assert fmt.colors_enabled(Tty()) is True


def test_cell_left_aligned(monkeypatch):
    forces_plain(monkeypatch)
    assert fmt.cell("ab", 5) == "ab   "


def test_wrapped_description_indents_subsequent_lines():
    lines = fmt.wrapped_description("one two three four five " * 4, 40)
    assert all(line.startswith(fmt.DESCRIPTION_INDENT) for line in lines)


def colors_on(monkeypatch):
    monkeypatch.setenv("FORCE_COLOR", "1")
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setattr(fmt, "wrap_width", lambda: 80)


def test_description_lines_are_gray_after_the_indent(monkeypatch):
    colors_on(monkeypatch)
    out = fmt.format_list("Phronesis Version: 0.1.0", [FakeSkill("does a thing")])
    assert (fmt.DESCRIPTION_INDENT + fmt.GRAY_COLOR + "does a thing" + fmt.RESET
            in out.splitlines())


def test_install_lines_are_gray_after_the_indent(monkeypatch):
    colors_on(monkeypatch)
    skill = FakeSkill("unused")
    skill.install_lines = lambda width: [
        fmt.DESCRIPTION_INDENT + "claude-code 1.1.0 /home/u/.claude/skills/x"]
    out = fmt.format_list("Phronesis Version: 0.1.0", [skill])
    assert (fmt.DESCRIPTION_INDENT + fmt.GRAY_COLOR
            + "claude-code 1.1.0 /home/u/.claude/skills/x" + fmt.RESET
            in out.splitlines())


def test_plain_description_lines_carry_no_escape(monkeypatch):
    forces_plain(monkeypatch)
    out = fmt.format_list("Phronesis Version: 0.1.0", [FakeSkill("does a thing")])
    assert fmt.DESCRIPTION_INDENT + "does a thing" in out.splitlines()
