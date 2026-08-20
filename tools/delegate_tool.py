"""子代理委托工具。

中文学习注释：
生产版 delegate_tool.py 4926 行，实现：
- spawn 子 agent 进程（隔离上下文）
- 同步/异步等待结果
- 子 agent 可继承父 agent 的 toolsets
- orchestrator 模式：父 agent 等待所有子 agent 完成后汇总

repro 版简化为：同进程子 agent（无隔离）。
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Dict, List, Optional

from agent.subagent_lifecycle import SubagentLifecycle, SubagentLaunchRequest

logger = logging.getLogger(__name__)


def delegate_tool(
    goal: str,
    context: str = "",
    role: str = "leaf",
    model: str = "",
    allowed_toolsets: Optional[List[str]] = None,
    blocked_tools: Optional[List[str]] = None,
    working_directory: str = "",
    task_id: str = "",
) -> str:
    """委托子代理执行任务。

    参数：
    - goal: 子代理的目标
    - context: 额外上下文
    - role: "leaf"（执行者）或 "orchestrator"（协调者）
    - model: 指定模型（空表示继承父 agent）
    - allowed_toolsets: 允许的 toolset 列表
    - blocked_tools: 禁止的工具列表
    - working_directory: 工作目录

    返回：JSON 字符串，包含子代理 ID 和状态
    """
    # 使用子代理生命周期管理器
    lifecycle = SubagentLifecycle()
    request = SubagentLaunchRequest(
        goal=goal,
        context=context,
        role=role,
        model=model,
        allowed_toolsets=tuple(allowed_toolsets or []),
        blocked_tools=tuple(blocked_tools or []),
        working_directory=working_directory,
    )

    subagent_id = lifecycle.launch(request)

    # 轮询等待结果（简化版：最多等 5 秒）
    start = time.time()
    result = None
    while time.time() - start < 5:
        result = lifecycle.poll(subagent_id)
        if result and result.state.value in ("SUCCEEDED", "FAILED", "CANCELLED"):
            break
        time.sleep(0.1)

    if result is None:
        result = lifecycle.poll(subagent_id)  # 最后一次尝试

    response = {
        "subagent_id": subagent_id,
        "state": result.state.value if result else "PENDING",
        "result": result.result if result else None,
        "error": result.error if result else None,
    }

    logger.info(f"Delegate tool completed: {subagent_id} -> {response['state']}")
    return json.dumps(response, ensure_ascii=False)


def batch_delegate_tool(
    tasks: List[Dict[str, Any]],
    role: str = "leaf",
) -> str:
    """批量委托多个子代理（并行执行）。

    参数：
    - tasks: 任务列表，每项包含 goal/context/model 等

    返回：所有子代理结果的 JSON
    """
    lifecycle = SubagentLifecycle()
    ids = [lifecycle.launch(SubagentLaunchRequest(**t)) for t in tasks]

    # 等待所有完成
    results = []
    for sid in ids:
        result = lifecycle.poll(sid)
        results.append({
            "subagent_id": sid,
            "state": result.state.value if result else "UNKNOWN",
            "result": result.result if result else None,
        })

    return json.dumps(results, ensure_ascii=False, indent=2)