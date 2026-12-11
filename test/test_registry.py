"""Registry tests: front matter contract and the bundled SKILLS scan (SPEC section 4)."""
import pathlib

import pytest
import yaml

from phronesis import registry

BUNDLED_SPEC_WRITER = (pathlib.Path(__file__).resolve().parents[1] / "skill"
                       / "specification-writer" / "SKILL.md")

GOOD = """---
name: specification-writer
version: 1.2.0
description: Write structured, maintainable specification documents
category: documentation
---
"""
BAD_VERSION = GOOD.replace("1.2.0", "1.2")
BAD_CATEGORY = GOOD.replace("documentation", "Documentation")


def test_parse_frontmatter_reads_every_key():
    data = registry.parse_frontmatter(GOOD)
    assert data["name"] == "specification-writer"
    assert data["version"] == "1.2.0"
    assert data["category"] == "documentation"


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


def test_skills_loads_the_bundled_specification_writer():
    assert "specification-writer" in registry.load_skills()
    # read the front matter directly, so the expected values do not come from the registry
    front = yaml.safe_load(BUNDLED_SPEC_WRITER.read_text(encoding="utf-8").split("---")[1])
    skill = registry.load_skills()["specification-writer"]
    assert skill.version == front["version"]
    assert skill.category == front["category"] == "documentation"
    assert skill.description
    assert (skill.source_dir / "SKILL.md").is_file()


def test_the_hardening_skill_moved_to_its_own_source():
    # moved 2026-11-20 to its own source feed
    # (https://gitea.nolivaldeziii.com/nvaldez/linux-server-hardening);
    # the bundle serves it no more, and no category vanishes silently
    assert "linux-server-hardening" not in registry.load_skills()
    assert "security" not in registry.categories()


def test_categories_list_the_packed_skills():
    category = registry.load_skills()["specification-writer"].category
    assert "specification-writer" in registry.categories()[category]
    assert sorted(registry.categories()[category]) == [
        "sectionize-markdown", "specification-writer"]


def test_skill_id_is_the_builtin_group_plus_name():
    # SPEC item 3.3.3: id is <group>.<name>, NOT the source; the
    # bundled group is `builtin` - a coincidence with the source name
    for name, skill in registry.load_skills().items():
        assert skill.id == f"builtin.{name}"
        assert skill.group == "builtin"


def test_skills_in_category_filters_by_label():
    assert set(registry.skills_in_category("development")) == {
        "code-architect", "code-developer"}
    assert set(registry.skills_in_category("documentation")) == {
        "sectionize-markdown", "specification-writer"}
    assert registry.skills_in_category("security") == {}
    assert registry.skills_in_category("nonesuch") == {}
