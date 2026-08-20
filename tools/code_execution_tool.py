"""代码执行工具——程序化工具调用（PTC）简化版。

中文学习注释：
生产版 code_execution_tool.py 2214 行，实现：
- LLM 写 Python 脚本调用 Hermes 工具
- 子进程隔离执行
- Unix domain socket 或 TCP RPC 回传结果
- sandbox 限制：只允许 web_search/read_file/write_file 等 7 个工具

repro 版简化为：直接 exec 用户代码（不推荐生产用）。
"""

from __future__ import annotations

import json
import logging
import sys
import tempfile
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Sandbox 允许的工具列表
ALLOWED_TOOLS = frozenset([
    "web_search", "web_extract", "read_file", "write_file",
    "search_files", "patch", "terminal",
])

MAX_OUTPUT_BYTES = 50_000
TIMEOUT_SECONDS = 300


def code_execution_tool(
    code: str,
    tools: Optional[List[str]] = None,
    task_id: str = "",
) -> Dict[str, Any]:
    """执行代码并返回结果（简化版）。

    生产版：生成 hermes_tools.py stub，通过 UDS/TCP RPC 调用。
    repro 版：直接 exec，只用于演示架构思路。
    """
    tools = tools or list(ALLOWED_TOOLS)

    # 构建受限的 exec 环境
    local_ns: Dict[str, Any] = {}

    # 注入工具函数（模拟 RPC stub）
    for tool_name in tools:
        local_ns[tool_name] = _make_tool_stub(tool_name)

    # 注入辅助函数
    local_ns["result"] = lambda x: None  # 收集结果
    local_ns["print"] = lambda *a, **k: None  # 静默输出

    try:
        exec(code, {"__builtins__": __builtins__}, local_ns)
        return {"success": True, "output": "Code executed successfully"}
    except Exception as exc:
        error_trace = traceback.format_exc()[-MAX_OUTPUT_BYTES:]
        return {"success": False, "error": str(exc), "traceback": error_trace}


def _make_tool_stub(tool_name: str):
    """创建工具 stub（repro 版直接导入真实工具）。"""
    try:
        from model_tools import dispatch
        def stub(**kwargs):
            return dispatch(tool_name, kwargs)
        return stub
    except Exception:
        def stub(**kwargs):
            return json.dumps({"error": f"Tool {tool_name} not found"})
        return stub