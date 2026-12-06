"""Skill dependency tests: requirements, planning, and the CLI wiring (SPEC section 16)."""
import importlib.util
import json
import pathlib

import pytest

from phronesis import cli, dependencies, formatting, harnesses, registry, sources, state

PLAIN = "---\nname: {name}\nversion: {version}\ndescription: The {name} skill\n" \
        "category: testing\n{deps}---\n# {name}\n"

README_ROWS = ("| Skill | Version | Category | Purpose |\n| --- | --- | --- | --- |\n"
               "| [one](https://x/one/SKILL.md) | 1.0.0 | testing | The one skill |\n"
               "| [ghost](https://x/ghost/SKILL.md) | 9.9.9 | testing | Not bundled |\n")
SAMPLE_ROW = "one   builtin.one  {version}    testing  builtin\n"


@pytest.fixture
def world(tmp_path, monkeypatch):
    """An isolated config, vibe home, and an `acme` local feed that tests fill."""
    monkeypatch.setenv("PHRONESIS_CONFIG", str(tmp_path / "cfg"))
    monkeypatch.setenv("COLUMNS", "400")
    monkeypatch.setenv("NO_COLOR", "1")
    harnesses.HARNESS_REGISTRY["vibe"].home = tmp_path / "home"
    monkeypatch.setattr(harnesses.HARNESS_REGISTRY["claude-code"], "home",
                        tmp_path / "claude-home")
    yield World(tmp_path)
    harnesses.HARNESS_REGISTRY["vibe"].home = None


class World:
    def __init__(self, root: pathlib.Path):
        self.root = root
        self.skills: dict[str, dict] = {}
        (root / "feed").mkdir()
        self.write()

    def skill(self, name, version="1.0.0", deps=None, raw=None):
        self.skills[name] = {"version": version, "deps": deps, "raw": raw}
        self.write()

    def write(self):
        rows = []
        for name, data in self.skills.items():
            folder = self.root / "feed" / name
            folder.mkdir(parents=True, exist_ok=True)
            if data["raw"] is not None:
                deps = data["raw"]
            elif data["deps"]:
                deps = "dependencies:\n" + "".join(f"  - '{d}'\n" for d in data["deps"])
            else:
                deps = ""
            (folder / "SKILL.md").write_text(
                PLAIN.format(name=name, version=data["version"], deps=deps),
                encoding="utf-8")
            rows.append({"id": f"acme.{name}", "name": name,
                         "description": f"The {name} skill", "category": "testing",
                         "files": ["*.md"],
                         "install": {"type": "local", "path": name}})
        feed = self.root / "feed" / "acme.json"
        feed.write_text(json.dumps({"source": "acme", "skills": rows}), encoding="utf-8")
        path = sources.sources_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"sources": [
            {"name": "builtin", "ref": sources.BUILTIN_REF},
            {"name": "acme", "ref": str(feed)}]}), encoding="utf-8")

    def installed(self):
        return sorted(p.parent.name for p in
                      (self.root / "home" / "skills").glob("*/SKILL.md")) \
            if (self.root / "home" / "skills").is_dir() else []

    def entries(self):
        return state.load(state.state_path())


def run(capsys, *argv):
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def vibe_installed(world):
    root = harnesses.HARNESS_REGISTRY["vibe"].global_dir()
    return sorted(p.parent.name for p in root.glob("*/SKILL.md")) if root.is_dir() else []


# --- requirement grammar (SPEC item 16.1)


@pytest.mark.parametrize("text,version,ok", [
    ("a.b", "0.0.1", True),
    ("a.b>=1.0.0", "1.0.0", True),
    ("a.b>=1.0.0", "0.9.9", False),
    ("a.b>1.0.0", "1.0.0", False),
    ("a.b<2.0.0", "1.9.9", True),
    ("a.b<=2.0.0", "2.0.1", False),
    ("a.b==1.2.3", "1.2.3", True),
    ("a.b!=1.2.3", "1.2.3", False),
    ("a.b>=1.0.0, <2.0.0", "1.5.0", True),
    ("a.b>=1.0.0, <2.0.0", "2.0.0", False),
    ("a.b~=1.4.0", "1.4.9", True),
    ("a.b~=1.4.0", "1.5.0", False),
    ("a.b~=1.4.2", "1.4.1", False),
    ("a.b>=1.10.0", "1.9.0", False),  # integers, not strings
    ("  a.b >= 1.0.0 ", "1.0.0", True),
])
def test_requirement_matching(text, version, ok):
    assert dependencies.parse(text).satisfied_by(version) is ok


def test_requirement_is_normalized_in_messages():
    assert str(dependencies.parse("a.b >= 1.0.0 , <2.0.0")) == "a.b>=1.0.0,<2.0.0"


def test_an_unreadable_version_satisfies_only_a_bare_requirement():
    assert dependencies.parse("a.b").satisfied_by("unknown")
    assert not dependencies.parse("a.b>=1.0.0").satisfied_by("unknown")


@pytest.mark.parametrize("text", [
    "sectionize-markdown", "A.b", "a.b>=1.0", "a.b=>1.0.0", "a.b>=1.0.0,",
    "a.b 1.0.0", "", ".b", "a.b.c", ">=1.0.0",
])
def test_bad_requirements_are_refused(text):
    with pytest.raises(dependencies.InvalidRequirement):
        dependencies.parse(text)


def test_validate_names_the_skill_and_the_text():
    with pytest.raises(dependencies.InvalidDependency,
                       match=r"^x: invalid dependency 'bare' \("):
        dependencies.validate(["bare"], "x")
    with pytest.raises(dependencies.InvalidDependency, match="not a string"):
        dependencies.validate([3], "x")
    with pytest.raises(dependencies.InvalidDependency, match="must be a list"):
        dependencies.validate("a.b", "x")
    with pytest.raises(dependencies.InvalidDependency, match="already listed"):
        dependencies.validate(["a.b", "a.b>=1.0.0"], "x")
    assert dependencies.validate(None, "x") == ()
    assert dependencies.validate(["a.b", " c.d>=1.0.0 "], "x") == ("a.b", "c.d>=1.0.0")


def test_a_skill_may_not_require_itself():
    with pytest.raises(dependencies.InvalidDependency, match="itself"):
        dependencies.check_not_self("a.x", "x", ("b.y", "a.x>=1.0.0"))


def test_frontmatter_carries_dependencies_and_rejects_bad_ones():
    text = PLAIN.format(name="x", version="1.0.0",
                        deps="dependencies: ['a.b>=1.0.0', 'c.d']\n")
    assert registry.parse_frontmatter(text)["dependencies"] == ["a.b>=1.0.0", "c.d"]
    assert registry.parse_frontmatter(
        PLAIN.format(name="x", version="1.0.0", deps=""))["dependencies"] == []
    with pytest.raises(registry.RegistryError, match="invalid dependency 'bare'"):
        registry.parse_frontmatter(PLAIN.format(name="x", version="1.0.0",
                                                deps="dependencies: [bare]\n"))


# --- planning (SPEC items 16.3 to 16.5)


class FakeSkill:
    def __init__(self, id_, version="1.0.0", deps=(), source="acme"):
        self.id, self.version, self.dependencies, self.source = id_, version, tuple(deps), source
        self.name = id_.partition(".")[2]


def planner(skills):
    by_id = {s.id: s for s in skills}
    return (lambda skill_id: by_id.get(skill_id),
            lambda entry: (entry, None))


def test_plan_orders_dependencies_first_depth_first_by_name():
    root = FakeSkill("a.root", deps=["a.zed", "a.alpha"])
    zed = FakeSkill("a.zed", deps=["a.leaf"])
    others = [zed, FakeSkill("a.alpha"), FakeSkill("a.leaf")]
    resolve, fetch = planner(others)
    graph = dependencies.build([root], resolve, fetch)
    assert [s.name for s in graph.order] == ["alpha", "leaf", "zed", "root"]
    assert graph.required_by("a.leaf") == ["zed"]


def test_a_diamond_is_planned_once_with_both_requirements():
    root = FakeSkill("a.root", deps=["a.left", "a.right"])
    left = FakeSkill("a.left", deps=["a.base>=1.0.0"])
    right = FakeSkill("a.right", deps=["a.base<2.0.0"])
    resolve, fetch = planner([left, right, FakeSkill("a.base")])
    graph = dependencies.build([root], resolve, fetch)
    assert [s.name for s in graph.order] == ["base", "left", "right", "root"]
    assert graph.required_by("a.base") == ["left", "right"]
    assert len(graph.required["a.base"]) == 2


def test_a_cycle_is_refused_with_the_chain():
    root = FakeSkill("a.x", deps=["b.y"])
    resolve, fetch = planner([FakeSkill("b.y", deps=["a.x"])])
    with pytest.raises(dependencies.DependencyError,
                       match=r"^dependency cycle: a\.x -> b\.y -> a\.x$"):
        dependencies.build([root], resolve, fetch)


def test_a_missing_dependency_is_refused():
    root = FakeSkill("a.x", deps=["b.gone>=1.0.0"])
    with pytest.raises(dependencies.DependencyError,
                       match=r"^x: requires b\.gone>=1\.0\.0, which no registered "
                             r"source offers$"):
        dependencies.build([root], *planner([]))


def test_decide_follows_the_version_choice_table():
    skill = FakeSkill("a.base", "1.5.0")
    need = [("x", dependencies.parse("a.base>=1.0.0"))]
    assert dependencies.decide(skill, need, None, "vibe", "global").kind == "install"
    assert dependencies.decide(skill, need, "1.5.0", "vibe", "global").kind == "uptodate"
    assert dependencies.decide(skill, need, "1.2.0", "vibe", "global").kind == "update"
    assert dependencies.decide(skill, need, "0.5.0", "vibe", "global").kind == "update"
    pinned = [("x", dependencies.parse("a.base<1.5.0"))]
    kept = dependencies.decide(skill, pinned, "1.2.0", "vibe", "global")
    assert kept.kind == "kept"
    assert kept.message == ("base 1.2.0 is kept (vibe, global): 1.5.0 does not "
                            "satisfy a.base<1.5.0")
    with pytest.raises(dependencies.DependencyError,
                       match=r"^x: requires a\.base<1\.5\.0, but acme offers 1\.5\.0$"):
        dependencies.decide(skill, pinned, None, "vibe", "global")
    with pytest.raises(dependencies.DependencyError, match="but acme offers"):
        dependencies.decide(skill, pinned, "2.0.0", "vibe", "global")


def test_closure_lists_transitive_ids_dependencies_first():
    table = {"a.mid": ("a.mid", ["a.leaf"]), "a.leaf": ("a.leaf", None)}
    assert dependencies.closure(["a.mid", "a.other"], table.get) == [
        "a.leaf", "a.mid", "a.other"]


# --- install (SPEC items 16.3 to 16.6)


def test_install_plans_two_dependencies_and_a_chain_in_one_draft(world, capsys):
    world.skill("leaf")
    world.skill("mid", deps=["acme.leaf>=1.0.0"])
    world.skill("flat")
    world.skill("top", deps=["acme.mid", "acme.flat"])
    code, out, err = run(capsys, "install", "top", "-f", "--harness", "vibe")
    assert code == 0, err
    would = [line for line in out.splitlines() if line.startswith("would install")]
    assert [line.split()[2] for line in would] == ["flat", "leaf", "mid", "top"]
    assert "(required by mid)" in would[1] and "(required by top)" in would[0]
    assert "required by" not in would[3]
    assert vibe_installed(world) == ["flat", "leaf", "mid", "top"]
    recorded = {e["name"]: e["dependencies"] for e in world.entries()}
    assert recorded["top"] == ["acme.mid", "acme.flat"] and recorded["leaf"] == []


def test_install_asks_one_question_for_the_whole_plan(world, capsys, monkeypatch):
    world.skill("base")
    world.skill("top", deps=["acme.base"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": "y")
    code, _out, err = run(capsys, "install", "top", "--harness", "vibe")
    assert code == 0 and err.count("proceed with 2 install(s)? [Y/n]") == 1


def test_declining_writes_nothing(world, capsys, monkeypatch):
    world.skill("base")
    world.skill("top", deps=["acme.base"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": "n")
    code, out, _err = run(capsys, "install", "top", "--harness", "vibe")
    assert code == 0 and "aborted" in out and vibe_installed(world) == []


def test_no_deps_installs_one_skill_but_records_the_list(world, capsys):
    world.skill("base")
    world.skill("top", deps=["acme.base"])
    code, _out, _err = run(capsys, "install", "top", "--no-deps", "-f", "--harness", "vibe")
    assert code == 0 and vibe_installed(world) == ["top"]
    assert world.entries()[0]["dependencies"] == ["acme.base"]


def test_missing_dependency_refuses_everything(world, capsys):
    world.skill("top", deps=["acme.gone"])
    code, _out, err = run(capsys, "install", "top", "-f", "--harness", "vibe")
    assert code == 2
    assert "top: requires acme.gone, which no registered source offers" in err
    assert vibe_installed(world) == [] and world.entries() == []


def test_cycle_refuses_everything(world, capsys):
    world.skill("a", deps=["acme.b"])
    world.skill("b", deps=["acme.a"])
    code, _out, err = run(capsys, "install", "a", "-f", "--harness", "vibe")
    assert code == 2 and "dependency cycle: acme.a -> acme.b -> acme.a" in err
    assert vibe_installed(world) == []


def test_unsatisfiable_dependency_refuses_everything(world, capsys):
    world.skill("base", "1.0.0")
    world.skill("top", deps=["acme.base>=2.0.0"])
    code, _out, err = run(capsys, "install", "top", "-f", "--harness", "vibe")
    assert code == 2
    assert "top: requires acme.base>=2.0.0, but acme offers 1.0.0" in err
    assert vibe_installed(world) == []


def test_invalid_dependency_text_refuses_the_skill(world, capsys):
    world.skill("top", raw="dependencies: [bare]\n")
    code, _out, err = run(capsys, "install", "top", "-f", "--no-deps", "--harness", "vibe")
    assert code == 2 and "top: invalid dependency 'bare'" in err
    world.skill("self", deps=["acme.self"])
    code, _out, err = run(capsys, "install", "self", "-f", "--harness", "vibe")
    assert code == 2 and "self: invalid dependency 'acme.self'" in err


def test_installed_satisfying_dependency_is_up_to_date_or_updated(world, capsys):
    world.skill("base", "1.0.0")
    world.skill("top", deps=["acme.base"])
    run(capsys, "install", "base", "-f", "--harness", "vibe")
    _code, out, _err = run(capsys, "install", "top", "-f", "--harness", "vibe")
    assert "base 1.0.0 is already up to date (vibe, global) (required by top)" in out
    world.skill("base", "1.1.0")
    world.skill("top2", deps=["acme.base"])
    _code, out, _err = run(capsys, "install", "top2", "-f", "--harness", "vibe")
    assert "would update base 1.0.0 -> 1.1.0" in out and "(required by top2)" in out


def test_installed_dependency_is_kept_when_live_breaks_the_requirement(world, capsys):
    world.skill("base", "1.0.0")
    run(capsys, "install", "base", "-f", "--harness", "vibe")
    world.skill("base", "2.0.0")
    world.skill("top", deps=["acme.base<2.0.0"])
    code, out, _err = run(capsys, "install", "top", "-f", "--harness", "vibe")
    assert code == 0
    assert "base 1.0.0 is kept (vibe, global): 2.0.0 does not satisfy acme.base<2.0.0" in out
    assert vibe_installed(world) == ["base", "top"]
    assert [e["version"] for e in world.entries() if e["name"] == "base"] == ["1.0.0"]


def test_source_flag_applies_only_to_the_typed_skill(world, capsys):
    world.skill("base")
    world.skill("top", deps=["acme.base"])
    code, _out, _err = run(capsys, "install", "top", "--source", "acme", "-f",
                           "--harness", "vibe")
    assert code == 0 and vibe_installed(world) == ["base", "top"]


# --- uninstall (SPEC item 16.7)


def test_uninstall_warns_but_removes_and_leaves_dependencies(world, capsys):
    world.skill("base")
    world.skill("top", deps=["acme.base>=1.0.0"])
    run(capsys, "install", "top", "-f", "--harness", "vibe")
    code, out, err = run(capsys, "uninstall", "base", "--harness", "vibe")
    assert code == 0 and "removed base" in out
    assert "warning: top requires acme.base>=1.0.0" in err
    code, _out, err = run(capsys, "uninstall", "top", "--harness", "vibe")
    assert code == 0 and "warning" not in err


# --- update (SPEC item 16.8)


def test_update_installs_a_dependency_the_new_version_adds(world, capsys):
    world.skill("base")
    world.skill("top", "1.0.0")
    run(capsys, "install", "top", "-f", "--harness", "vibe")
    world.skill("top", "1.1.0", deps=["acme.base"])
    code, out, _err = run(capsys, "update", "--no-deps", "-f")
    assert code == 0 and vibe_installed(world) == ["top"]
    world.skill("top", "1.2.0", deps=["acme.base"])
    code, out, err = run(capsys, "update", "-f")
    lines = [line for line in out.splitlines() if line.startswith("would")]
    assert code == 0, err
    assert lines[0].startswith("would install base 1.0.0") and "(required by top)" in lines[0]
    assert lines[1].startswith("would update top 1.1.0 -> 1.2.0")
    assert vibe_installed(world) == ["base", "top"]
    assert [e["dependencies"] for e in world.entries() if e["name"] == "top"] == [["acme.base"]]


def test_update_holds_back_an_entry_that_breaks_a_requirement(world, capsys):
    world.skill("base", "1.0.0")
    world.skill("top", deps=["acme.base<2.0.0"])
    run(capsys, "install", "top", "-f", "--harness", "vibe")
    world.skill("base", "2.0.0")
    code, out, _err = run(capsys, "update", "-f")
    assert code == 0
    assert "held back base 2.0.0 (vibe, global): top requires acme.base<2.0.0" in out
    assert "nothing to update" in out
    assert [e["version"] for e in world.entries() if e["name"] == "base"] == ["1.0.0"]
    code, out, _err = run(capsys, "update", "-f", "--no-deps")
    assert "updated base 1.0.0 -> 2.0.0" in out


def test_update_holds_back_a_planned_dependency_that_breaks_a_requirement(world, capsys):
    world.skill("base", "1.0.0")
    world.skill("app", deps=["acme.base<2.0.0"])
    world.skill("tool", "1.0.0")
    run(capsys, "install", "acme.app", "-f", "--harness", "vibe")
    run(capsys, "install", "acme.tool", "-f", "--harness", "vibe")
    world.skill("base", "2.0.0")
    world.skill("tool", "2.0.0", deps=["acme.base"])
    code, out, _err = run(capsys, "update", "tool", "-f")
    assert code == 0
    assert ("held back base 2.0.0 (vibe, global): "
            "app requires acme.base<2.0.0") in out
    assert "updated tool 1.0.0 -> 2.0.0" in out
    versions = {e["name"]: e["version"] for e in world.entries()}
    assert versions["base"] == "1.0.0" and versions["tool"] == "2.0.0"


def test_update_holds_back_the_dependent_when_the_dependency_is_held_back(world, capsys):
    world.skill("base", "1.0.0")
    world.skill("app", deps=["acme.base<2.0.0"])
    world.skill("tool", "1.0.0")
    run(capsys, "install", "acme.app", "-f", "--harness", "vibe")
    run(capsys, "install", "acme.tool", "-f", "--harness", "vibe")
    world.skill("base", "2.0.0")
    world.skill("tool", "2.0.0", deps=["acme.base>=2.0.0"])
    code, out, _err = run(capsys, "update", "tool", "-f")
    assert code == 0 and "nothing to update" in out
    assert ("held back base 2.0.0 (vibe, global): "
            "app requires acme.base<2.0.0") in out
    assert ("held back tool 2.0.0 (vibe, global): "
            "requires acme.base>=2.0.0") in out
    versions = {e["name"]: e["version"] for e in world.entries()}
    assert versions["base"] == "1.0.0" and versions["tool"] == "1.0.0"


# --- warnings after a write (SPEC item 16.11)


def test_install_warns_when_a_written_dependency_breaks_a_requirement(world, capsys):
    world.skill("base", "1.0.0")
    world.skill("app", deps=["acme.base<2.0.0"])
    run(capsys, "install", "acme.app", "-f", "--harness", "vibe")
    world.skill("base", "2.0.0")
    world.skill("tool", deps=["acme.base"])
    code, _out, err = run(capsys, "install", "acme.tool", "-f", "--harness", "vibe")
    assert code == 0
    assert "warning: app requires acme.base<2.0.0" in err
    versions = {e["name"]: e["version"] for e in world.entries()}
    assert versions["base"] == "2.0.0" and versions["tool"] == "1.0.0"


def test_no_deps_install_warns_when_the_requirement_is_unmet(world, capsys):
    world.skill("base", "1.0.0")
    run(capsys, "install", "acme.base", "-f", "--harness", "vibe")
    world.skill("tool", deps=["acme.base>=2.0.0"])
    code, _out, err = run(capsys, "install", "acme.tool", "-f", "--no-deps",
                          "--harness", "vibe")
    assert code == 0
    assert "warning: tool requires acme.base>=2.0.0" in err
    assert {e["name"]: e["version"] for e in world.entries()} == {
        "base": "1.0.0", "tool": "1.0.0"}


def test_no_deps_update_warns_when_the_requirement_is_unmet(world, capsys):
    world.skill("base", "1.0.0")
    world.skill("tool", "1.0.0")
    run(capsys, "install", "acme.tool", "-f", "--harness", "vibe")
    world.skill("tool", "2.0.0", deps=["acme.base>=2.0.0"])
    code, _out, err = run(capsys, "update", "tool", "-f", "--no-deps")
    assert code == 0
    assert "warning: tool requires acme.base>=2.0.0" in err
    assert [e["version"] for e in world.entries()
            if e["name"] == "tool"] == ["2.0.0"]


def test_update_refuses_an_unsatisfiable_new_dependency(world, capsys):
    world.skill("top", "1.0.0")
    run(capsys, "install", "top", "-f", "--harness", "vibe")
    world.skill("top", "1.1.0", deps=["acme.nope"])
    code, _out, err = run(capsys, "update", "-f")
    assert code == 2 and "top: requires acme.nope, which no registered source offers" in err
    assert [e["version"] for e in world.entries()] == ["1.0.0"]


# --- import (SPEC item 16.9)


def test_import_warns_and_does_not_resolve(world, capsys, tmp_path):
    world.skill("base")
    world.skill("top", deps=["acme.base"])
    lock = tmp_path / "lock.json"
    lock.write_text(json.dumps({"kind": "phronesis-lock", "schema": 2, "skills": [
        {"name": "top", "id": "acme.top", "version": "1.0.0", "source": "acme",
         "harness": "vibe", "scope": "global"}]}), encoding="utf-8")
    code, _out, err = run(capsys, "import", str(lock), "-f")
    assert code == 0 and vibe_installed(world) == ["top"]
    assert "warning: top requires acme.base" in err


# --- display (SPEC items 3.3.6, 3.3.7, 3.6, 15.12)


def test_catalog_search_and_show_print_requires_for_two_dependencies(world, capsys):
    world.skill("base")
    world.skill("mid", deps=["acme.base"])
    world.skill("top", deps=["acme.mid>=1.0.0", "builtin.memory"])
    for argv in (("catalog",), ("search", "top")):  # the requires column
        code, out, _err = run(capsys, *argv)
        assert code == 0
        row = next(line for line in out.splitlines()
                   if line.startswith("acme.top"))
        assert row.endswith("mid, memory")  # names, no pins (SPEC item 3.3.6)
    code, out, _err = run(capsys, "show", "top")  # the full requires: line
    assert code == 0
    assert "        requires: acme.mid>=1.0.0, builtin.memory" in out.splitlines()
    code, out, _err = run(capsys, "show", "top")
    lines = out.splitlines()
    # bundled memory itself requires builtin.sectionize-markdown, which comes first
    assert lines[-2] == ("also installs: builtin.sectionize-markdown, builtin.memory, "
                         "acme.base, acme.mid (skip with --no-deps)")
    assert lines[-1] == "install: phronesis install acme.top"
    code, out, _err = run(capsys, "show", "base")
    assert "requires:" not in out and "also installs" not in out


def test_json_rows_carry_dependencies(world, capsys):
    world.skill("base")
    world.skill("top", deps=["acme.base"])
    for argv in (("catalog", "--json"), ("search", "--json")):
        rows = {r["name"]: r for r in json.loads(run(capsys, *argv)[1])}
        assert rows["top"]["dependencies"] == ["acme.base"]
        assert rows["base"]["dependencies"] == []


def test_list_shows_recorded_dependencies_and_lenient_untracked(world, capsys, tmp_path):
    world.skill("base")
    world.skill("top", deps=["acme.base"])
    run(capsys, "install", "top", "-f", "--harness", "vibe")
    out = run(capsys, "list")[1]
    assert "acme.top   1.0.0    testing   base" in out.splitlines()
    rows = {r["name"]: r for r in json.loads(run(capsys, "list", "--json")[1])}
    assert rows["top"]["dependencies"] == ["acme.base"] and rows["base"]["dependencies"] == []
    loose = harnesses.HARNESS_REGISTRY["vibe"].global_dir() / "loose"
    loose.mkdir()
    (loose / "SKILL.md").write_text(PLAIN.format(
        name="loose", version="1.0.0", deps="dependencies: [bare]\n"), encoding="utf-8")
    out = run(capsys, "list")[1]
    assert "untracked  ?" in out  # the source shows, the requires cell says ?
    rows = {r["name"]: r for r in json.loads(run(capsys, "list", "--json")[1])}
    assert rows["loose"]["dependencies"] is None


def test_uncached_archive_entries_show_a_dash(world, capsys, tmp_path):
    feed = tmp_path / "arc.json"
    feed.write_text(json.dumps({"source": "arc", "skills": [{
        "id": "arc.tool", "name": "tool", "description": "d", "category": "testing",
        "files": ["*.md"],
        "install": {"type": "archive", "url": "https://example.invalid/t.zip",
                    "sha256": "0" * 64}}]}), encoding="utf-8")
    rows = json.loads(sources.sources_path().read_text(encoding="utf-8"))
    rows["sources"].append({"name": "arc", "ref": str(feed)})
    sources.sources_path().write_text(json.dumps(rows), encoding="utf-8")
    _code, out, _err = run(capsys, "show", "arc.tool")
    assert "        requires: -" in out and "also installs" not in out
    assert {r["name"]: r for r in json.loads(run(capsys, "catalog", "--json")[1])
            }["tool"]["dependencies"] is None


def test_requires_line_wraps_and_colors(monkeypatch):
    monkeypatch.setenv("FORCE_COLOR", "1")
    monkeypatch.delenv("NO_COLOR", raising=False)
    lines = formatting.requires_lines(("a.one>=1.0.0", "b.two", "c.three"), 40)
    assert lines == [("        \033[2mrequires:\033[0m \033[32ma.one\033[0m>=1.0.0,"
                      " \033[32mb.two\033[0m,"),
                     " " * 18 + "\033[32mc.three\033[0m"]
    monkeypatch.setenv("NO_COLOR", "1")
    assert formatting.requires_lines((), 40) == []
    assert formatting.requires_lines(None, 80) == ["        requires: -"]
    assert formatting.requires_lines("?", 80) == ["        requires: ?"]


# --- helpers and the autotest check


def test_breaking_and_dependents_read_recorded_requirements():
    entries = [{"name": "top", "harness": "vibe", "scope": "global",
                "dependencies": ["a.base<2.0.0", "junk"]},
               {"name": "other", "harness": "claude-code", "scope": "global",
                "dependencies": ["a.base<2.0.0"]}]
    assert dependencies.breaking("a.base", "2.0.0", "base", entries, "vibe", "global",
                                 {}) == ("top", "a.base<2.0.0")
    assert dependencies.breaking("a.base", "1.9.0", "base", entries, "vibe", "global", {}) is None
    assert dependencies.dependents("a.base", "base", entries, "vibe", "global") == [
        ("top", "a.base<2.0.0")]


def test_autotest_builtin_feed_checks_bundled_dependencies(monkeypatch, tmp_path, caplog):
    spec = importlib.util.spec_from_file_location(
        "autotest", pathlib.Path(__file__).resolve().parent.parent / "autotest.py")
    autotest = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(autotest)
    skills = tmp_path / "skill"
    for name, deps in (("one", "[\"builtin.two>=1.0.0\"]"), ("two", "[]")):
        (skills / name).mkdir(parents=True)
        (skills / name / "SKILL.md").write_text(
            PLAIN.format(name=name, version="1.0.0", deps=f"dependencies: {deps}\n"),
            encoding="utf-8")
        (skills / name / "MEMORIES.md").write_text("m", encoding="utf-8")
    rows = [{"id": f"builtin.{n}", "name": n, "description": f"The {n} skill",
             "category": "testing", "files": ["SKILL.md", {"pattern": "MEMORIES.md",
                                                           "protected": True}],
             "install": {"type": "local", "path": n}} for n in ("one", "two")]
    (skills / "builtin.json").write_text(json.dumps({"source": "builtin", "skills": rows}),
                                         encoding="utf-8")
    monkeypatch.setattr(autotest, "SKILL_ROOT", skills)
    assert autotest.check_builtin_feed() == 0
    for bad in ("[\"builtin.two>=2.0.0\"]", "[\"builtin.ghost\"]", "[\"bare\"]"):
        (skills / "one" / "SKILL.md").write_text(
            PLAIN.format(name="one", version="1.0.0", deps=f"dependencies: {bad}\n"),
            encoding="utf-8")
        assert autotest.check_builtin_feed() >= 1


def load_autotest():
    spec = importlib.util.spec_from_file_location(
        "autotest", pathlib.Path(__file__).resolve().parent.parent / "autotest.py")
    autotest = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(autotest)
    return autotest


def test_doc_version_problems_pass_when_rows_match():
    autotest = load_autotest()
    spec = "text\n" + SAMPLE_ROW.format(version="1.0.0")
    assert autotest.doc_version_problems({"one": "1.0.0"}, README_ROWS, spec) == []


def test_doc_version_problems_flag_a_stale_readme_row():
    autotest = load_autotest()
    problems = autotest.doc_version_problems({"one": "1.1.0"}, README_ROWS, "")
    assert len(problems) == 1 and "README" in problems[0] and "1.0.0" in problems[0]


def test_doc_version_problems_flag_a_stale_sample_row():
    autotest = load_autotest()
    problems = autotest.doc_version_problems(
        {"one": "2.0.0"}, "", "x\n" + SAMPLE_ROW.format(version="1.0.0"))
    assert len(problems) == 1 and "SPEC" in problems[0] and "2.0.0" in problems[0]


def test_builtin_feed_gate_reads_readme_and_spec_beside_the_skills(
        monkeypatch, tmp_path, caplog):
    autotest = load_autotest()
    skills = tmp_path / "skill"
    (skills / "one").mkdir(parents=True)
    (skills / "one" / "SKILL.md").write_text(
        PLAIN.format(name="one", version="1.0.0", deps=""), encoding="utf-8")
    (skills / "one" / "MEMORIES.md").write_text("m", encoding="utf-8")
    row = {"id": "builtin.one", "name": "one", "description": "The one skill",
           "category": "testing", "install": {"type": "local", "path": "one"},
           "files": ["SKILL.md", {"pattern": "MEMORIES.md", "protected": True}]}
    (skills / "builtin.json").write_text(
        json.dumps({"source": "builtin", "skills": [row]}), encoding="utf-8")
    monkeypatch.setattr(autotest, "SKILL_ROOT", skills)
    (tmp_path / "README.md").write_text(README_ROWS, encoding="utf-8")
    assert autotest.check_builtin_feed() == 0
    (tmp_path / "SPEC.md").write_text(SAMPLE_ROW.format(version="0.1.0"), encoding="utf-8")
    assert autotest.check_builtin_feed() == 1
