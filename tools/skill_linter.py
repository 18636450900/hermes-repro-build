"""技能语法检查模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 tools/skill_linter.py。
【作用】验证 SKILL.md 格式、frontmatter、指令语法。
【为什么需要】生产版技能质量保证。
【实现策略】格式检查 + 语法验证 + 质量评分。
"""

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# 必需字段
REQUIRED_FRONTMATTER_FIELDS = ["name", "description"]

# 建议字段
OPTIONAL_FRONTMATTER_FIELDS = ["trigger", "author", "version", "tags"]

# 代码块语言
CODE_BLOCK_LANGUAGES = {
    "bash", "python", "javascript", "typescript", "json", "yaml", "markdown",
    "html", "css", "sql", "shell", "powershell",
}


@dataclass
class LintResult:
    """Lint 检查结果。"""
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    suggestions: List[str]
    quality_score: float  # 0-100


class SkillLinter:
    """技能语法检查器。

    为什么独立类：便于测试和扩展检查规则。
    """

    def __init__(self, strict_mode: bool = False):
        self.strict_mode = strict_mode

    def lint(self, skill_path: str) -> LintResult:
        """检查技能文件。

        Args:
            skill_path: SKILL.md 文件路径

        Returns:
            LintResult: 检查结果
        """
        path = Path(skill_path)

        if not path.exists():
            return LintResult(
                is_valid=False,
                errors=[f"文件不存在: {skill_path}"],
                warnings=[],
                suggestions=[],
                quality_score=0.0,
            )

        content = path.read_text(encoding="utf-8")
        errors = []
        warnings = []
        suggestions = []

        # 1. 检查 frontmatter
        fm_result = self._check_frontmatter(content)
        errors.extend(fm_result["errors"])
        warnings.extend(fm_result["warnings"])
        suggestions.extend(fm_result["suggestions"])

        # 2. 检查标题结构
        heading_result = self._check_headings(content)
        warnings.extend(heading_result["warnings"])
        suggestions.extend(heading_result["suggestions"])

        # 3. 检查代码块
        code_result = self._check_code_blocks(content)
        warnings.extend(code_result["warnings"])
        suggestions.extend(code_result["suggestions"])

        # 4. 检查链接
        link_result = self._check_links(content, path)
        warnings.extend(link_result["warnings"])
        suggestions.extend(link_result["suggestions"])

        # 5. 计算质量分数
        score = self._calculate_quality_score(content, errors, warnings, suggestions)

        is_valid = len(errors) == 0 and (not self.strict_mode or len(warnings) == 0)

        return LintResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings,
            suggestions=suggestions,
            quality_score=score,
        )

    def _check_frontmatter(self, content: str) -> Dict:
        """检查 frontmatter。"""
        errors = []
        warnings = []
        suggestions = []

        # 提取 frontmatter
        fm_match = re.match(r"^---\n(.*?)\n---\n", content, re.DOTALL)
        if not fm_match:
            errors.append("缺少 frontmatter（YAML 块）")
            return {"errors": errors, "warnings": warnings, "suggestions": suggestions}

        fm_text = fm_match.group(1)

        # 检查必需字段
        for field in REQUIRED_FRONTMATTER_FIELDS:
            if not re.search(rf"^\s*{field}\s*:", fm_text, re.MULTILINE):
                errors.append(f"frontmatter 缺少必需字段: {field}")

        # 检查建议字段
        for field in OPTIONAL_FRONTMATTER_FIELDS:
            if not re.search(rf"^\s*{field}\s*:", fm_text, re.MULTILINE):
                suggestions.append(f"建议添加 frontmatter 字段: {field}")

        # 检查字段格式
        name_match = re.search(r"^\s*name\s*:\s*(.+)", fm_text, re.MULTILINE)
        if name_match:
            name = name_match.group(1).strip().strip('"\'')
            if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_-]*$", name):
                warnings.append(f"技能名称格式不规范: {name}")

        return {"errors": errors, "warnings": warnings, "suggestions": suggestions}

    def _check_headings(self, content: str) -> Dict:
        """检查标题结构。"""
        warnings = []
        suggestions = []

        # 查找所有标题
        headings = re.findall(r"^(#{1,6})\s+(.+)$", content, re.MULTILINE)

        if not headings:
            warnings.append("缺少标题，建议添加章节结构")
            return {"warnings": warnings, "suggestions": suggestions}

        # 检查标题层级（不应跳级）
        for i, (marker, text) in enumerate(headings):
            level = len(marker)
            if i > 0:
                prev_level = len(headings[i - 1][0])
                if level > prev_level + 1:
                    warnings.append(f"标题层级跳跃: H{prev_level} → H{level}")

        # 建议添加特定章节
        heading_texts = [text.lower() for _, text in headings]
        if not any("步骤" in t or "step" in t for t in heading_texts):
            suggestions.append("建议添加'步骤'或'Steps'章节")
        if not any("注意" in t or "note" in t or "陷阱" in t for t in heading_texts):
            suggestions.append("建议添加'注意事项'或'Tips'章节")

        return {"warnings": warnings, "suggestions": suggestions}

    def _check_code_blocks(self, content: str) -> Dict:
        """检查代码块。"""
        warnings = []
        suggestions = []

        # 查找代码块
        code_blocks = re.findall(r"```(\w*)\n(.*?)\n```", content, re.DOTALL)

        if not code_blocks:
            suggestions.append("建议添加代码示例")
            return {"warnings": warnings, "suggestions": suggestions}

        # 检查代码块语言标签
        for lang, code in code_blocks:
            if not lang:
                warnings.append("代码块缺少语言标签")
            elif lang not in CODE_BLOCK_LANGUAGES:
                suggestions.append(f"建议使用的语言标签: {lang}（非标准标签）")

            # 检查空代码块
            if not code.strip():
                warnings.append("发现空代码块")

        return {"warnings": warnings, "suggestions": suggestions}

    def _check_links(self, content: str, base_path: Path) -> Dict:
        """检查链接。"""
        warnings = []
        suggestions = []

        # 查找相对链接
        relative_links = re.findall(r"\[([^\]]+)\]\(([^)]+)\)", content)
        for link_text, link_url in relative_links:
            if link_url.startswith(("http://", "https://", "mailto:")):
                continue  # 外部链接不检查

            # 检查本地文件是否存在
            link_path = base_path.parent / link_url.split("#")[0]
            if link_path.exists():
                continue
            elif link_path.with_suffix(".md").exists():
                continue
            else:
                warnings.append(f"可能失效的链接: {link_text} → {link_url}")

        return {"warnings": warnings, "suggestions": suggestions}

    def _calculate_quality_score(self, content: str, errors: List[str],
                                  warnings: List[str], suggestions: List[str]) -> float:
        """计算质量分数。

        Args:
            content: 文件内容
            errors: 错误列表
            warnings: 警告列表
            suggestions: 建议列表

        Returns:
            float: 质量分数 (0-100)
        """
        if errors:
            return 0.0

        # 基础分
        score = 100.0

        # 惩罚项
        score -= len(errors) * 20
        score -= len(warnings) * 5
        score -= len(suggestions) * 2

        # 奖励项
        lines = content.split("\n")
        if len(lines) > 50:
            score += 5  # 内容充分
        if "## 步骤" in content or "### Steps" in content:
            score += 5  # 有步骤说明
        if "```" in content:
            score += 5  # 有代码示例

        return max(0.0, min(100.0, score))


# 全局检查器实例
_linter: Optional[SkillLinter] = None


def get_linter() -> SkillLinter:
    """获取全局检查器实例。"""
    global _linter
    if _linter is None:
        _linter = SkillLinter()
    return _linter


def lint_skill(skill_path: str) -> LintResult:
    """便捷函数：检查技能文件。"""
    return get_linter().lint(skill_path)


# 导出公共接口
__all__ = [
    "SkillLinter",
    "LintResult",
    "get_linter",
    "lint_skill",
]
