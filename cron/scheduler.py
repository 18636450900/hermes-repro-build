"""定时任务调度器核心（重现版 10a：croniter + 任务注册）。"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from croniter import croniter

logger = logging.getLogger(__name__)

# ============================================================
# 中文学习注释：
# 作用：定时任务调度器核心——任务注册、下一个触发时间计算、任务列表查询。
# 为什么用 croniter：cron 表达式是通用的时间描述语言，用户熟悉；
#   croniter 提供可靠的下一个触发时间计算（生产版同款，见 06_定时任务_CRON.md）。
# 10a 范围：数据模型 + 注册/查询；10b 补调度引擎（定时触发 + 执行）。
# ============================================================


@dataclass
class CronJob:
    """一个定时任务。"""

    id: str                              # UUID，任务唯一标识
    name: str                            # 人类可读名称
    cron: str                            # cron 表达式（如 "0 9 * * *"）
    script: str                          # 要执行的脚本路径或命令
    prompt: str = ""                     # 可选：每次触发时注入的提示词
    enabled: bool = True                 # 是否启用
    last_run_at: Optional[datetime] = None  # 上次触发时间
    next_run_at: Optional[datetime] = None  # 下次触发时间
    metadata: Dict[str, Any] = field(default_factory=dict)  # 扩展元数据

    def update_next_run(self) -> None:
        """更新 next_run_at（依赖 croniter）。"""
        if not self.enabled:
            self.next_run_at = None
            return
        cron = croniter(self.cron, datetime.now())
        self.next_run_at = cron.get_next(datetime)

    def is_due(self) -> bool:
        """检查任务是否已到触发时间。"""
        if not self.enabled or not self.next_run_at:
            return False
        return datetime.now() >= self.next_run_at


class CronScheduler:
    """定时任务调度器（10a 数据层，10b 补调度引擎）。

    为什么注册中心模式：与工具注册中心同思路——加任务=注册一个 CronJob，
    调度器零改动（生产版同款）。
    """

    def __init__(self) -> None:
        self._jobs: Dict[str, CronJob] = {}

    def register(self, job: CronJob) -> str:
        """注册一个新任务，返回任务 ID。"""
        job_id = job.id or str(uuid.uuid4())[:8]
        job.id = job_id
        job.update_next_run()
        self._jobs[job_id] = job
        logger.info(f"Registered cron job: {job.name} ({job_id})")
        return job_id

    def unregister(self, job_id: str) -> bool:
        """注销一个任务，返回是否成功。"""
        if job_id in self._jobs:
            del self._jobs[job_id]
            logger.info(f"Unregistered cron job: {job_id}")
            return True
        return False

    def list_jobs(self) -> List[CronJob]:
        """列出所有任务（按 next_run_at 排序）。"""
        jobs = list(self._jobs.values())
        jobs.sort(key=lambda j: j.next_run_at or datetime.max)
        return jobs

    def get_job(self, job_id: str) -> Optional[CronJob]:
        """按 ID 取任务。"""
        return self._jobs.get(job_id)

    def due_jobs(self) -> List[CronJob]:
        """返回所有已到触发时间的任务。"""
        return [j for j in self._jobs.values() if j.is_due()]