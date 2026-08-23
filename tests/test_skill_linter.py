"""技能语法检查测试。"""

import pytest
import tempfile
from pathlib import Path
from tools.skill_linter import SkillLinter, LintResult, get_linter, lint_skill


class TestSkillLinter:
    """测试 SkillLinter 类。"""

    def test_missing_frontmatter(self):
        """缺少 frontmatter 应报错。"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            f.write("# My Skill\n\nSome content")
            temp_path = f.name

        try:
            linter = SkillLinter()
            result = linter.lint(temp_path)
            assert result.is_valid is False
            assert any("frontmatter" in e for e in result.errors)
        finally:
            Path(temp_path).unlink()

    def test_valid_skill(self):
        """有效技能应通过检查。"""
        content = """---
name: test-skill
description: A test skill
trigger: Test trigger
---

# Test Skill

## Steps

1. Do something
2. Do another thing
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            f.write(content)
            temp_path = f.name

        try:
            linter = SkillLinter()
            result = linter.lint(temp_path)
            assert result.is_valid is True
            assert result.quality_score > 50
        finally:
            Path(temp_path).unlink()

    def test_missing_required_fields(self):
        """缺少必需字段应报错。"""
        content = """---
name: test-skill
---

# Content
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            f.write(content)
            temp_path = f.name

        try:
            linter = SkillLinter()
            result = linter.lint(temp_path)
            assert any("description" in e for e in result.errors)
        finally:
            Path(temp_path).unlink()

    def test_quality_score(self):
        """质量分数应正确计算。"""
        content = """---
name: test
description: desc
---

# Title

## Introduction

Content here.
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            f.write(content)
            temp_path = f.name

        try:
            linter = SkillLinter()
            result = linter.lint(temp_path)
            assert 0 <= result.quality_score <= 100
        finally:
            Path(temp_path).unlink()


class TestLintResult:
    """测试 LintResult 数据类。"""

    def test_create_result(self):
        """应能创建结果对象。"""
        result = LintResult(
            is_valid=True,
            errors=[],
            warnings=[],
            suggestions=[],
            quality_score=80.0,
        )
        assert result.is_valid is True
        assert result.quality_score == 80.0


class TestGlobalFunctions:
    """测试全局函数。"""

    def test_get_singleton(self):
        """应返回单例实例。"""
        linter1 = get_linter()
        linter2 = get_linter()
        assert linter1 is linter2

    def test_lint_skill_function(self):
        """便捷函数应正常工作。"""
        content = """---
name: test
description: desc
---

# Test
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            f.write(content)
            temp_path = f.name

        try:
            result = lint_skill(temp_path)
            assert isinstance(result, LintResult)
        finally:
            Path(temp_path).unlink()
