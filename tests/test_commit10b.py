"""Commit 10b 验收测试：定时任务执行日志 + 调度引擎。"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from cron.executions import ExecutionLog, JobExecution, get_default_log_path
from cron.scheduler import CronJob, CronScheduler
from cron.engine import CronEngine
from pathlib import Path
from datetime import datetime


@pytest.fixture
def tmp_log_file(tmp_path):
    """临时日志文件。"""
    return tmp_path / "test_executions.json"


@pytest.fixture
def sample_execution():
    """样本执行记录。"""
    return JobExecution(
        job_id="test-job",
        started_at=datetime.now(),
        finished_at=datetime.now(),
        status="completed",
        exit_code=0,
        output="success",
    )


def test_execution_log_empty(tmp_log_file):
    """新建日志文件为空。"""
    log = ExecutionLog(tmp_log_file)
    assert log.list_executions() == []


def test_execution_log_add_and_list(tmp_log_file, sample_execution):
    """添加执行记录后可列表查询。"""
    log = ExecutionLog(tmp_log_file)
    log.add_execution(sample_execution)
    
    records = log.list_executions()
    assert len(records) == 1
    assert records[0].job_id == "test-job"
    assert records[0].status == "completed"


def test_execution_log_persists(tmp_path, sample_execution):
    """执行记录在重新加载后仍保留。"""
    log_file = tmp_path / "persist.json"

    # 保存（传 JobExecution 实例，不是 dict）
    log1 = ExecutionLog(log_file)
    log1.add_execution(sample_execution)

    # 重新加载
    log2 = ExecutionLog(log_file)
    records = log2.list_executions()
    assert len(records) == 1
    assert records[0].job_id == "test-job"


def test_execution_log_filter_by_job_id(tmp_log_file, sample_execution):
    """可按 job_id 过滤。"""
    log = ExecutionLog(tmp_log_file)
    log.add_execution(sample_execution)
    
    # 不同 job_id
    other_execution = JobExecution(
        job_id="other-job",
        started_at=datetime.now(),
        finished_at=datetime.now(),
        status="failed",
        exit_code=1,
    )
    log.add_execution(other_execution)
    
    # 过滤
    test_records = log.list_executions(job_id="test-job")
    assert len(test_records) == 1
    assert test_records[0].job_id == "test-job"
    
    other_records = log.list_executions(job_id="other-job")
    assert len(other_records) == 1
    assert other_records[0].status == "failed"


@pytest.mark.asyncio
async def test_cron_engine_start_stop(tmp_path, tmp_log_file):
    """引擎启动/停止正常。"""
    scheduler = CronScheduler()
    engine = CronEngine(scheduler, tmp_log_file, poll_interval=0.1)
    
    await engine.start()
    assert engine._running is True
    
    await engine.stop()
    assert engine._running is False


@pytest.mark.asyncio
async def test_cron_engine_no_due_jobs(tmp_path, tmp_log_file):
    """无到期任务时不执行。"""
    scheduler = CronScheduler()
    engine = CronEngine(scheduler, tmp_log_file, poll_interval=0.1)
    
    await engine.start()
    await asyncio.sleep(0.2)  # 等一个轮询周期
    await engine.stop()
    
    # 无执行记录
    log = ExecutionLog(tmp_log_file)
    assert log.list_executions() == []


@pytest.mark.asyncio
async def test_cron_engine_with_due_job(tmp_path, tmp_log_file):
    """有到期任务时执行并记录。"""
    scheduler = CronScheduler()

    # 注册一个立即到期的任务（每分钟）
    job = CronJob(
        id="test-job-123",  # 显式传 ID
        name="test-job",
        cron="* * * * *",
        script="echo hello",
    )
    job_id = scheduler.register(job)

    # 手动覆盖 next_run_at 为过去时间，使其"到期"（绕过 croniter 计算）
    from datetime import datetime, timedelta
    job.next_run_at = datetime.now() - timedelta(hours=1)

    engine = CronEngine(scheduler, tmp_log_file, poll_interval=0.1)

    await engine.start()
    await asyncio.sleep(0.3)  # 等一个轮询周期
    await engine.stop()

    # 应该有执行记录
    log = ExecutionLog(tmp_log_file)
    records = log.list_executions(job_id=job_id)
    assert len(records) > 0
    assert records[0].status in ["completed", "failed"]  # 命令执行结果