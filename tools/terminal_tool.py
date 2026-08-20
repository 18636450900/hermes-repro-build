"""终端工具——本地命令执行。

中文学习注释：
生产版 terminal_tool.py 3942 行，支持：
- local：本机执行
- docker：Docker 容器内执行
- modal：Modal 云端沙箱
- ssh：远程 SSH 执行
- daytona/singularity：其他沙箱

repro 版简化为：仅本地执行 + 基础安全限制。
"""

from __future__ import annotations

import json
import logging
import os
import platform
import shlex
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# 安全限制
_MAX_TIMEOUT = 300       # 5 分钟超时
_MAX_OUTPUT_BYTES = 50_000  # 50 KB 输出限制
_BLOCKED_COMMANDS = frozenset([
    "rm -rf /", "mkfs", "dd if=/dev/zero", "chmod 777 /",
    ":(){ :|:& };:", "wget http://", "curl http://",
])


def terminal_tool(
    command: str,
    cwd: Optional[str] = None,
    timeout: int = _MAX_TIMEOUT,
    env: Optional[Dict[str, str]] = None,
    background: bool = False,
) -> Dict[str, Any]:
    """执行终端命令（简化版）。

    参数：
    - command: 要执行的命令字符串
    - cwd: 工作目录（None 表示当前目录）
    - timeout: 超时秒数
    - env: 额外环境变量
    - background: 是否后台运行

    返回：{success, stdout, stderr, exit_code, pid}
    """
    # 安全检查
    if _is_blocked_command(command):
        return {"success": False, "error": "Command blocked for safety"}

    # 构建进程
    shell = platform.system() == "Windows"
    try:
        if background:
            proc = subprocess.Popen(
                command, shell=shell, cwd=cwd,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env={**os.environ, **(env or {})},
            )
            return {"success": True, "pid": proc.pid, "message": "Started in background"}
        else:
            result = subprocess.run(
                command, shell=shell, cwd=cwd,
                capture_output=True, timeout=timeout,
                env={**os.environ, **(env or {})},
            )
            stdout = result.stdout[:_MAX_OUTPUT_BYTES].decode("utf-8", errors="replace")
            stderr = result.stderr[:_MAX_OUTPUT_BYTES].decode("utf-8", errors="replace")
            return {
                "success": result.returncode == 0,
                "stdout": stdout,
                "stderr": stderr,
                "exit_code": result.returncode,
            }
    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"Timeout after {timeout}s"}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def _is_blocked_command(command: str) -> bool:
    """检查命令是否被安全策略禁止。"""
    cmd_lower = command.lower().strip()
    for blocked in _BLOCKED_COMMANDS:
        if blocked in cmd_lower:
            return True
    return False