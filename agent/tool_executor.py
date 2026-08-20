"""Agent 核心层——工具执行器（串行+并行）。

中文学习注释：
生产版 tool_executor.py 实现：
- _execute_tool_calls_sequential：串行执行（安全，避免竞态）
- _execute_tool_calls_concurrent：并行执行（快速，但需要注意资源竞争）
repro 版简化为串行执行 + 简单的并行 wrapper。
"""

from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

from model_tools import dispatch as _dispatch

logger = logging.getLogger(__name__)

# 不可并行执行的工具列表（避免竞态）
_NEVER_PARALLEL_TOOLS = frozenset([
    "terminal", "write_file", "patch", "write_approval",
])


@dataclass
class ToolCallResult:
    """单次工具调用的结果。"""
    tool_call_id: str
    tool_name: str
    success: bool
    content: str
    latency_ms: float


def execute_tool_sequential(
    tool_calls: List[Dict[str, Any]],
    task_id: Optional[str] = None,
) -> List[ToolCallResult]:
    """串行执行工具调用（安全版本）。

    为什么串行：某些工具（terminal/write_file）有副作用，并行会导致竞态。
    """
    results = []
    for call in tool_calls:
        tool_name = call.get("name", "")
        args = call.get("arguments", {})
        call_id = call.get("id", f"call_{len(results)}")

        start = time.time()
        try:
            output = _dispatch(tool_name, args, task_id=task_id)
            success = True
            content = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
        except Exception as exc:
            logger.error(f"Tool {tool_name} failed: {exc}")
            success = False
            content = f"Error: {exc}"

        latency = (time.time() - start) * 1000
        results.append(ToolCallResult(
            tool_call_id=call_id,
            tool_name=tool_name,
            success=success,
            content=content,
            latency_ms=latency,
        ))
    return results


def execute_tool_concurrent(
    tool_calls: List[Dict[str, Any]],
    max_workers: int = 4,
    task_id: Optional[str] = None,
) -> List[ToolCallResult]:
    """并行执行工具调用（快速版本）。

    注意：对 _NEVER_PARALLEL_TOOLS 中的工具仍串行执行。
    """
    sequential = [c for c in tool_calls if c.get("name", "") in _NEVER_PARALLEL_TOOLS]
    parallel = [c for c in tool_calls if c.get("name", "") not in _NEVER_PARALLEL_TOOLS]

    results: List[ToolCallResult] = []

    # 并行部分
    if parallel:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(execute_single_tool, call, task_id): call
                for call in parallel
            }
            for future in as_completed(futures):
                results.extend(future.result())

    # 串行部分
    results.extend(execute_tool_sequential(sequential, task_id))

    return results


def execute_single_tool(call: Dict[str, Any], task_id: Optional[str] = None) -> List[ToolCallResult]:
    """执行单个工具调用，返回结果列表。"""
    tool_name = call.get("name", "")
    args = call.get("arguments", {})
    call_id = call.get("id", f"call_{int(time.time()*1000)}")

    start = time.time()
    try:
        output = _dispatch(tool_name, args, task_id=task_id)
        success = True
        content = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
    except Exception as exc:
        logger.error(f"Tool {tool_name} failed: {exc}")
        success = False
        content = f"Error: {exc}"

    latency = (time.time() - start) * 1000
    return [ToolCallResult(
        tool_call_id=call_id,
        tool_name=tool_name,
        success=success,
        content=content,
        latency_ms=latency,
    )]