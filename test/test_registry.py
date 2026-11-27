"""Registry tests: front matter contract and the bundled SKILLS scan (SPEC section 4)."""
import pytest

from phronesis import registry

GOOD = """---
name: python-tdd
version: 1.2.0
description: Minimalist TDD architect for Python work
category: development
---
"""
BAD_VERSION = GOOD.replace("1.2.0", "1.2")
BAD_CATEGORY = GOOD.replace("development", "Development")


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
    skill = registry.load_skills()["python-tdd"]
    assert skill.version == "1.2.0"
    assert skill.category == "development"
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
    assert registry.categories()[registry.load_skills()["python-tdd"].category] == ["python-tdd"]


def test_skill_id_is_the_builtin_group_plus_name():
    # SPEC item 3.3.3: id is <group>.<name>, NOT the source; the
    # bundled group is `builtin` - a coincidence with the source name
    for name, skill in registry.load_skills().items():
        assert skill.id == f"builtin.{name}"
        assert skill.group == "builtin"


def test_skills_in_category_filters_by_label():
    assert registry.skills_in_category("development") == {"python-tdd": registry.load_skills()["python-tdd"]}
    assert registry.skills_in_category("security") == {}
    assert registry.skills_in_category("nonesuch") == {}
