"""Agent 核心层——子代理生命周期。

中文学习注释：
生产版 subagent_lifecycle.py 管理子 agent 的完整生命周期：
PENDING → STARTING → RUNNING → SUCCEEDED/FAILED/INTERRUPTED/CANCELLED
支持进程级隔离（spawn）和同进程隔离（thread）。
repro 版简化为同进程子 agent（无隔离），用于理解架构。
"""

from __future__ import annotations

import enum
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


class SubagentState(str, enum.Enum):
    """子代理状态机。"""
    PENDING = "PENDING"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    INTERRUPTED = "INTERRUPTED"
    CANCELLED = "CANCELLED"


@dataclass
class SubagentLaunchRequest:
    """子代理启动请求。"""
    goal: str
    context: Optional[str] = None
    role: str = "leaf"  # "leaf" 或 "orchestrator"
    model: Optional[str] = None
    allowed_toolsets: Optional[tuple] = None
    blocked_tools: tuple = ()
    working_directory: Optional[str] = None


@dataclass
class SubagentResult:
    """子代理执行结果。"""
    goal: str
    state: SubagentState
    result: Optional[str] = None
    error: Optional[str] = None
    iteration_count: int = 0
    created_at: float = field(default_factory=time.time)


class SubagentLifecycle:
    """子代理生命周期管理器。

    核心接口：
    - launch(request) → subagent_id
    - poll(subagent_id) → SubagentResult (非阻塞)
    - cancel(subagent_id) → bool
    - list_all() → List[SubagentResult]
    """

    def __init__(self):
        self._agents: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._next_id = 0

    def launch(self, request: SubagentLaunchRequest) -> str:
        """启动一个子代理，返回 subagent_id。"""
        with self._lock:
            subagent_id = f"sub-{self._next_id:04d}"
            self._next_id += 1

            # 创建子 agent 实例
            agent_info = {
                "id": subagent_id,
                "request": request,
                "state": SubagentState.PENDING,
                "result": None,
                "created_at": time.time(),
                "thread": None,
            }
            self._agents[subagent_id] = agent_info

            # 在新线程中运行子代理（repro 简化版）
            thread = threading.Thread(
                target=self._run_subagent,
                args=(subagent_id,),
                daemon=True,
            )
            agent_info["thread"] = thread
            agent_info["state"] = SubagentState.STARTING
            thread.start()

            logger.info(f"Launched subagent {subagent_id}: {request.goal[:50]}")
            return subagent_id

    def _run_subagent(self, subagent_id: str) -> None:
        """运行子代理（简化版：模拟执行）。"""
        with self._lock:
            agent_info = self._agents[subagent_id]
            request = agent_info["request"]

        # 模拟子代理执行（实际应创建 AIAgent 实例）
        agent_info["state"] = SubagentState.RUNNING
        time.sleep(0.1)  # 模拟工作

        result = SubagentResult(
            goal=request.goal,
            state=SubagentState.SUCCEEDED,
            result=f"[子代理 {subagent_id}] 完成: {request.goal[:50]}",
            iteration_count=3,
        )

        with self._lock:
            agent_info["state"] = SubagentState.SUCCEEDED
            agent_info["result"] = result

    def poll(self, subagent_id: str) -> Optional[SubagentResult]:
        """轮询子代理状态（非阻塞）。"""
        with self._lock:
            agent_info = self._agents.get(subagent_id)
            if agent_info is None:
                return None
            return agent_info.get("result")

    def cancel(self, subagent_id: str) -> bool:
        """取消子代理。"""
        with self._lock:
            agent_info = self._agents.get(subagent_id)
            if agent_info and agent_info["state"] in (
                SubagentState.PENDING, SubagentState.STARTING, SubagentState.RUNNING
            ):
                agent_info["state"] = SubagentState.CANCELLED
                thread = agent_info.get("thread")
                if thread and thread.is_alive():
                    logger.warning(f"Subagent {subagent_id} cannot be force-killed (thread)")
                return True
        return False

    def list_all(self) -> List[SubagentResult]:
        """列出所有子代理结果。"""
        with self._lock:
            return [
                info["result"]
                for info in self._agents.values()
                if info.get("result") is not None
            ]