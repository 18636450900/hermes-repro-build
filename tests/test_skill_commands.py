"""技能命令注册与管理的测试。"""

import pytest
from pathlib import Path


class TestSkillCommandRegistry:
    """技能命令注册表测试类。"""
    
    def test_empty_registry(self):
        """测试空注册表。"""
        # 技能命令模块是 stub，测试其基本结构
        from agent.skill_commands import SKILL_COMMAND_PREFIX
        
        assert SKILL_COMMAND_PREFIX == "/skill"
    
    def test_skill_command_prefix(self):
        """测试技能命令前缀。"""
        from agent.skill_commands import SKILL_COMMAND_PREFIX
        
        assert SKILL_COMMAND_PREFIX.startswith("/")
        assert "skill" in SKILL_COMMAND_PREFIX.lower()


class TestSkillCommandParser:
    """技能命令解析测试类。"""
    
    def test_parse_skill_command(self):
        """测试解析技能命令。"""
        from agent.skill_commands import parse_skill_command
        
        result = parse_skill_command("/skill my-skill arg1 arg2")
        assert result["name"] == "my-skill"
        assert result["args"] == ["arg1", "arg2"]
    
    def test_parse_skill_command_no_args(self):
        """测试无参数的技能命令。"""
        from agent.skill_commands import parse_skill_command
        
        result = parse_skill_command("/skill my-skill")
        assert result["name"] == "my-skill"
        assert result["args"] == []
    
    def test_parse_non_skill_command(self):
        """测试非技能命令。"""
        from agent.skill_commands import parse_skill_command
        
        result = parse_skill_command("/help")
        assert result is None
    
    def test_parse_invalid_format(self):
        """测试无效格式。"""
        from agent.skill_commands import parse_skill_command
        
        result = parse_skill_command("not a command")
        assert result is None


class TestSkillLoader:
    """技能加载器测试类。"""
    
    def test_load_skills_from_directory(self, tmp_path):
        """测试从目录加载技能。"""
        from agent.skill_commands import SkillLoader
        
        # 创建测试技能文件
        skill_dir = tmp_path / "skills" / "test_skill"
        skill_dir.mkdir(parents=True)
        
        skill_file = skill_dir / "SKILL.md"
        skill_file.write_text("""---
name: test_skill
description: 测试技能
---

这是一个测试技能。
""")
        
        loader = SkillLoader()
        skills = loader.load_from_directory(str(skill_dir.parent))
        
        assert len(skills) >= 1
        assert any(s.get("name") == "test_skill" for s in skills)
    
    def test_load_skills_empty_directory(self, tmp_path):
        """测试空目录加载。"""
        from agent.skill_commands import SkillLoader
        
        loader = SkillLoader()
        skills = loader.load_from_directory(str(tmp_path))
        
        assert skills == []
    
    def test_load_skills_invalid_file(self, tmp_path):
        """测试无效文件。"""
        from agent.skill_commands import SkillLoader
        
        # 创建无效文件
        bad_file = tmp_path / "bad.md"
        bad_file.write_text("no frontmatter here")
        
        loader = SkillLoader()
        skills = loader.load_from_directory(str(tmp_path))
        
        # 应该跳过无效文件
        assert skills == []
