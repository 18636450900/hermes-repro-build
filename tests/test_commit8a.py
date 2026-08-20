"""Commit 8a 验收测试：SKILL.md 解析 + 加载 + 索引。"""

from pathlib import Path

import pytest

from skill_loader import SkillIndex, load_skills, parse_skill

SKILLS_DIR = Path(__file__).parent.parent / "skills"


def test_parse_valid_skill():
    text = '---\nname: demo\ndescription: "示例"\ntrigger: "测试触发"\n---\n正文内容'
    skill = parse_skill(text, Path("SKILL.md"))
    assert skill is not None
    assert skill.name == "demo"
    assert skill.description == "示例"
    assert skill.body == "正文内容"


def test_parse_missing_frontmatter_returns_none():
    assert parse_skill("没有 frontmatter", Path("x.md")) is None


def test_parse_missing_name_returns_none():
    assert parse_skill('---\ndescription: "无名字"\n---\n正文', Path("x.md")) is None


def test_load_skills_discovers_builtin(tmp_path=None):
    skills = load_skills(SKILLS_DIR)
    names = {s.name for s in skills}
    assert {"ascii-art", "code-review"} <= names


def test_skill_index_get_and_list():
    skills = load_skills(SKILLS_DIR)
    idx = SkillIndex(skills)
    assert idx.get("ascii-art") is not None
    assert len(idx.list()) == len(skills)


def test_skill_index_match_by_trigger():
    skills = load_skills(SKILLS_DIR)
    idx = SkillIndex(skills)
    hits = idx.match("user asks for ASCII art")
    assert any(s.name == "ascii-art" for s in hits)