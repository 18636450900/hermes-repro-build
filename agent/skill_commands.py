"""技能命令注册与管理模块。

【作用】扫描 skills/ 目录，注册 /skill 开头的斜杠命令。
【为什么需要】生产版 873 行技能系统入口。
【实现策略】简单的命令解析器和加载器。
"""

import re
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)

# 技能命令前缀
SKILL_COMMAND_PREFIX = "/skill"


def parse_skill_command(command: str) -> Optional[Dict[str, Any]]:
    """解析技能命令。
    
    Args:
        command: 完整的命令字符串，如 "/skill my-skill arg1 arg2"
        
    Returns:
        dict: 包含 name 和 args 的字典，如果不是技能命令返回 None。
    """
    if not command or not command.startswith(SKILL_COMMAND_PREFIX):
        return None
    
    # 移除前缀并分割参数
    parts = command[len(SKILL_COMMAND_PREFIX):].strip().split()
    
    if not parts:
        return None
    
    return {
        "name": parts[0],
        "args": parts[1:] if len(parts) > 1 else [],
        "raw": command
    }


class SkillLoader:
    """技能文件加载器。
    
    【作用】从目录加载技能文件（SKILL.md），解析 frontmatter。
    【实现策略】使用简单的 YAML frontmatter 解析。
    """
    
    FRONTMATTER_PATTERN = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
    
    def __init__(self):
        """初始化加载器。"""
        self._cache: Dict[str, List[Dict[str, Any]]] = {}
    
    def load_from_directory(self, directory: str) -> List[Dict[str, Any]]:
        """从目录加载所有技能。
        
        Args:
            directory: 技能目录路径。
            
        Returns:
            List[Dict]: 加载的技能列表。
        """
        skill_path = Path(directory)
        if not skill_path.exists():
            return []
        
        skills = []
        
        # 遍历目录查找 SKILL.md 文件
        for skill_file in skill_path.glob("**/SKILL.md"):
            skill = self._load_single_skill(skill_file)
            if skill:
                skills.append(skill)
        
        return skills
    
    def _load_single_skill(self, skill_file: Path) -> Optional[Dict[str, Any]]:
        """加载单个技能文件。
        
        Args:
            skill_file: 技能文件路径。
            
        Returns:
            Optional[Dict]: 技能信息，如果解析失败返回 None。
        """
        try:
            content = skill_file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            logger.warning(f"无法读取技能文件 {skill_file}: {e}")
            return None
        
        # 解析 frontmatter
        match = self.FRONTMATTER_PATTERN.match(content)
        if not match:
            logger.warning(f"技能文件 {skill_file} 缺少 frontmatter")
            return None
        
        frontmatter = match.group(1)
        body = content[match.end():]
        
        # 简单的 key: value 解析（不依赖 PyYAML）
        skill = {"file": str(skill_file)}
        for line in frontmatter.strip().split("\n"):
            if ":" in line:
                key, value = line.split(":", 1)
                skill[key.strip()] = value.strip().strip('"').strip("'")
        
        skill["body"] = body
        return skill
    
    def clear_cache(self):
        """清除缓存。"""
        self._cache.clear()
