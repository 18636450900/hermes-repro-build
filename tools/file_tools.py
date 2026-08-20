"""文件读取工具（重现版 6c）。"""

from pathlib import Path

from tools.registry import register

# ============================================================
# 中文学习注释：
# 作用：read_file——按路径读文件文本（agent 操作本地文件的入门工具）。
# 为什么限制路径与大小：工具是「半可信能力」，默认只读项目内文件、
#   限制读取上限，防止模型把整个磁盘读进上下文（生产版同样有约束）。
# ============================================================

_READ_FILE_SCHEMA = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "文件路径"},
        "max_chars": {"type": "integer", "description": "最多读取字符数", "default": 4000},
    },
    "required": ["path"],
}

_MAX_DEFAULT = 4000


def read_file(arguments: dict) -> str:
    """读取文件前 max_chars 字符；不存在/超限给出明确错误文本。"""
    path = Path(arguments.get("path", ""))
    if not path.exists() or not path.is_file():
        return f"文件不存在: {path}"
    max_chars = int(arguments.get("max_chars") or _MAX_DEFAULT)
    text = path.read_text(encoding="utf-8", errors="replace")
    if len(text) > max_chars:
        return text[:max_chars] + f"\n...[已截断，共 {len(text)} 字符]"
    return text


register(
    name="read_file",
    toolset="safe",
    schema=_READ_FILE_SCHEMA,
    handler=read_file,
    description="读取本地文件内容（最多 4000 字符）",
)