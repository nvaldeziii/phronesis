"""Registry tests: front matter contract and the bundled SKILLS scan (SPEC section 4)."""
import pathlib
import re

import pytest
import yaml

from phronesis import registry

BUNDLED_TDD = pathlib.Path(__file__).resolve().parents[1] / "skill" / "python-tdd" / "SKILL.md"

GOOD = """---
name: python-tdd
version: 1.2.0
description: Minimalist TDD architect for Python work
category: development
---
"""
BAD_VERSION = GOOD.replace("1.2.0", "1.2")
BAD_CATEGORY = GOOD.replace("development", "Development")
RED_EXCEPTIONS = r"`(\w+(?:Error|Exception))`"  # an exception class in backticks


def test_parse_frontmatter_reads_every_key():
    data = registry.parse_frontmatter(GOOD)
    assert data["name"] == "python-tdd"
    assert data["version"] == "1.2.0"
    assert data["category"] == "development"


@pytest.mark.parametrize("text", [
    "no front matter at all",
    GOOD.replace("---\n", "", 1),
    "---\nname: x\nversion: 1.0.0\n",
    BAD_VERSION,
    BAD_CATEGORY,
])
def test_parse_frontmatter_rejects_malformed(text):
    with pytest.raises(registry.RegistryError):
        registry.parse_frontmatter(text)


def test_skills_loads_the_bundled_python_tdd():
    assert "python-tdd" in registry.load_skills()
    # read the front matter directly, so the expected values do not come from the registry
    front = yaml.safe_load(BUNDLED_TDD.read_text(encoding="utf-8").split("---")[1])
    skill = registry.load_skills()["python-tdd"]
    assert skill.version == front["version"]
    assert skill.category == front["category"] == "development"
    assert skill.description
    assert (skill.source_dir / "SKILL.md").is_file()


def test_the_hardening_skill_moved_to_its_own_source():
    # moved 2026-11-20 to the nolivaldez source feed
    # (https://gitea.nolivaldeziii.com/nvaldez/linux-server-hardening);
    # the bundle serves it no more, and no category vanishes silently
    assert "linux-server-hardening" not in registry.load_skills()
    assert "security" not in registry.categories()


def test_categories_list_the_packed_skills():
    assert "python-tdd" in registry.categories()[registry.load_skills()["python-tdd"].category]
    assert sorted(registry.categories()[registry.load_skills()["python-tdd"].category]) == [
        "code-architect", "code-developer", "python-tdd"]


def test_skill_id_is_the_builtin_group_plus_name():
    # SPEC item 3.3.3: id is <group>.<name>, NOT the source; the
    # bundled group is `builtin` - a coincidence with the source name
    for name, skill in registry.load_skills().items():
        assert skill.id == f"builtin.{name}"
        assert skill.group == "builtin"


def test_skills_in_category_filters_by_label():
    assert set(registry.skills_in_category("development")) == {
        "code-architect", "code-developer", "python-tdd"}
    assert registry.skills_in_category("security") == {}
    assert registry.skills_in_category("nonesuch") == {}


# --- SPEC item 9.3.2: the worked example may not show what its rules forbid

def skill_item(text: str, marker: str) -> str:
    """The text of the list item that starts at `**<marker>**`."""
    start = text.index(f"**{marker}**")
    end = text.find("\n- **", start)
    return text[start:end if end != -1 else len(text)]


def example_problems(text: str) -> list[str]:
    """What is wrong with worked example 6.1 against rule 1.1.1 (SPEC item 9.3.2)."""
    rule = skill_item(text, "1.1.1")
    example = skill_item(text, "6.1")
    problems = [f"{name} is not a valid red in 1.1.1"
                for name in re.findall(RED_EXCEPTIONS, example)
                if name not in re.findall(RED_EXCEPTIONS, rule)]
    if "1.1.1" not in example:
        problems.append("item 6.1 does not cite 1.1.1")
    return problems


def test_worked_example_agrees_with_the_red_rule():
    text = BUNDLED_TDD.read_text(encoding="utf-8")
    assert re.findall(RED_EXCEPTIONS, skill_item(text, "6.1"))  # the check sees names
    assert example_problems(text) == []


@pytest.mark.parametrize("old, new, problem", [
    ("`ModuleNotFoundError` for `bank`", "`KeyError` for `bank`",
     "KeyError is not a valid red in 1.1.1"),
    ("valid reds under rule 1.1.1", "valid reds under the red rule",
     "item 6.1 does not cite 1.1.1"),
])
def test_example_check_fails_on_drift(old, new, problem):
    text = BUNDLED_TDD.read_text(encoding="utf-8")
    assert old in text
    assert problem in example_problems(text.replace(old, new, 1))
