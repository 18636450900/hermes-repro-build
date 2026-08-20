"""技能加载器（重现版 8a：SKILL.md 解析 + 索引）。"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

# ============================================================
# 中文学习注释：
# 作用：扫描 skills/ 目录的 SKILL.md → 解析 frontmatter → 建立技能索引。
# 为什么纯文本格式：技能=文档即代码——零编译、可 diff、可被 LLM 读写，
#   这是「agent 自己创建/改进技能」成为可能的前提（生产版同思路，
#   见 09_技能系统_SKILLS.md）。
# 8a 范围：格式 + 索引；8b 补「命中注入」与 hermes skills 子命令。
# ============================================================

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)
KEY_RE = re.compile(r"^(\w+):\s*(.*)$")


@dataclass
class Skill:
    """一个已加载技能：frontmatter 元数据 + 正文。"""

    name: str
    description: str
    trigger: str
    body: str
    source_path: Path


def parse_skill(text: str, source_path: Path) -> Optional[Skill]:
    """解析 SKILL.md 文本 → Skill 对象；frontmatter 缺失/无 name 返回 None。

    为什么宽松解析：技能是文本文件，格式错误不该让加载器崩溃——
    跳过坏文件、保留好文件（生产版同样容忍）。
    """
    m = FRONTMATTER_RE.match(text)
    if not m:
        return None
    meta: Dict[str, str] = {}
    for line in m.group(1).splitlines():
        kv = KEY_RE.match(line.strip())
        if kv:
            meta[kv.group(1)] = kv.group(2).strip().strip('"')
    name = meta.get("name")
    if not name:
        return None
    return Skill(
        name=name,
        description=meta.get("description", ""),
        trigger=meta.get("trigger", ""),
        body=text[m.end():].strip(),
        source_path=source_path,
    )


def load_skills(skills_dir: Path) -> List[Skill]:
    """扫描目录下所有 SKILL.md（递归），返回技能列表。"""
    if not skills_dir.exists():
        return []
    skills: List[Skill] = []
    for sk_md in skills_dir.rglob("SKILL.md"):
        skill = parse_skill(sk_md.read_text(encoding="utf-8"), sk_md)
        if skill:
            skills.append(skill)
    return skills


class SkillIndex:
    """技能索引：name → Skill；提供按描述/触发的检索。"""

    def __init__(self, skills: List[Skill]):
        self._by_name: Dict[str, Skill] = {s.name: s for s in skills}

    def get(self, name: str) -> Optional[Skill]:
        return self._by_name.get(name)

    def list(self) -> List[Skill]:
        return list(self._by_name.values())

    def match(self, text: str) -> List[Skill]:
        """按 trigger/description 关键词粗匹配（8a 简版，8b 注入用）。"""
        hits = []
        for s in self._by_name.values():
            if (s.trigger and s.trigger in text) or (
                s.description and any(w in text for w in s.description.split()[:4])
            ):
                hits.append(s)
        return hits