"""定时任务调度引擎（重现版 10b：定时触发 + 执行）。"""

import asyncio
import logging
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from cron.executions import ExecutionLog, JobExecution, get_default_log_path
from cron.scheduler import CronJob, CronScheduler

logger = logging.getLogger(__name__)


class CronEngine:
    """定时任务调度引擎（10b：驱动 croniter 检查 + 执行任务）。

    为什么 asyncio.sleep 轮询：轻量、简单、适合重现版；
    生产版可能用独立调度进程或外部调度器。
    """

    def __init__(
        self,
        scheduler: CronScheduler,
        log_file: Path,
        poll_interval: float = 60.0,
    ):
        self._scheduler = scheduler
        self._log = ExecutionLog(log_file)
        self._poll_interval = poll_interval
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """启动调度引擎。"""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._poll_loop())
        logger.info("Cron engine started")

    async def stop(self) -> None:
        """停止调度引擎。"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Cron engine stopped")

    async def _poll_loop(self) -> None:
        """主轮询循环：每 poll_interval 秒检查到期任务并执行。"""
        while self._running:
            try:
                await self._check_and_execute()
            except Exception as exc:
                logger.error(f"Error in poll loop: {exc}")
            await asyncio.sleep(self._poll_interval)

    async def _check_and_execute(self) -> None:
        """检查到期任务并执行。"""
        due_jobs = self._scheduler.due_jobs()
        if not due_jobs:
            return

        for job in due_jobs:
            logger.info(f"Executing cron job: {job.name} ({job.id})")
            await self._execute_job(job)

    async def _execute_job(self, job: CronJob) -> None:
        """执行单个任务并记录。"""
        started_at = datetime.now()
        execution = JobExecution(
            job_id=job.id,
            started_at=started_at,
            status="running",
        )

        try:
            # 实际执行脚本命令
            logger.info(f"Running: {job.script}")

            # 尝试通过 AIAgent 处理 prompt（如果配置了）
            if hasattr(job, 'agent_prompt') and job.agent_prompt:
                from run_agent import AIAgent
                agent = AIAgent(provider=job.agent_provider or "openai",
                               model=job.agent_model, api_key=job.agent_api_key)
                result_text = agent.chat(job.agent_prompt)
                execution.output = result_text
                execution.status = "completed"
            else:
                # 直接执行脚本命令
                result = subprocess.run(
                    job.script,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=3600,  # 1 小时超时
                )

                execution.exit_code = result.returncode
                execution.output = result.stdout
                if result.stderr:
                    execution.error = result.stderr
                execution.status = "completed" if result.returncode == 0 else "failed"

        except subprocess.TimeoutExpired:
            execution.status = "failed"
            execution.error = "执行超时（超过 1 小时）"
        except Exception as exc:
            execution.status = "failed"
            execution.error = str(exc)
        finally:
            execution.finished_at = datetime.now()
            self._log.add_execution(execution)

            # 更新任务的 last_run_at 和 next_run_at
            job.last_run_at = started_at
            job.update_next_run()

            logger.info(
                f"Job {job.name} completed: {execution.status} "
                f"(exit_code={execution.exit_code})"
            )