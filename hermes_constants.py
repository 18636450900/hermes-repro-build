"""全局常量（重现版）。"""

from pathlib import Path

# ============================================================
# 中文学习注释：
# 作用：全项目共享的常量——工具白名单、默认配置、路径。
# 为什么集中：避免同一魔法字符串散落多处导致口径漂移
#   （改一处漏一处是真实发生过的事故模式）。
# ============================================================

APP_NAME = "hermes-agent"
VERSION = "0.1.0"

# 默认工具集（Commit 5 才真正启用，先声明占位）
CORE_TOOLSETS = ("safe", "web", "debugging")

# 默认会话库路径（Commit 2 使用；生产版由 HERMES_HOME 决定）
DEFAULT_STATE_DB = "hermes_state.db"


def get_hermes_home() -> Path:
    """获取 HERMES_HOME 目录（profile 感知的路径）。"""
    import os
    home = os.environ.get("HERMES_HOME")
    if home:
        return Path(home)
    # 默认：~/.hermes
    return Path.home() / ".hermes"


def get_skills_dir() -> Path:
    """获取 skills 目录。"""
    return get_hermes_home() / "skills"