"""Commit 10a 验收测试：定时任务调度器核心。"""

import pytest

from cron.scheduler import CronJob, CronScheduler


def test_register_and_list():
    """注册任务后能被列表查询到。"""
    scheduler = CronScheduler()
    job = CronJob(id="daily", name="daily", cron="0 9 * * *", script="echo hello")
    job_id = scheduler.register(job)
    assert job_id == "daily"

    jobs = scheduler.list_jobs()
    assert len(jobs) == 1
    assert jobs[0].name == "daily"
    assert jobs[0].cron == "0 9 * * *"


def test_unregister():
    """注销任务后列表减少。"""
    scheduler = CronScheduler()
    job = CronJob(id="daily", name="daily", cron="0 9 * * *", script="echo hello")
    job_id = scheduler.register(job)

    assert scheduler.unregister(job_id) is True
    assert len(scheduler.list_jobs()) == 0
    assert scheduler.unregister("nonexistent") is False


def test_get_job():
    """按 ID 取任务。"""
    scheduler = CronScheduler()
    job = CronJob(id="test", name="test", cron="*/5 * * * *", script="echo 5min")
    job_id = scheduler.register(job)

    fetched = scheduler.get_job(job_id)
    assert fetched is not None
    assert fetched.name == "test"
    assert scheduler.get_job("nonexistent") is None


def test_disabled_job_not_due():
    """禁用任务不应到触发时间。"""
    scheduler = CronScheduler()
    job = CronJob(
        id="disabled",
        name="disabled",
        cron="* * * * *",  # 每分钟
        script="echo disabled",
        enabled=False,
    )
    scheduler.register(job)

    # 从调度器获取禁用任务，确认不在 due_jobs 中
    disabled_jobs = scheduler.list_jobs()
    assert len(disabled_jobs) == 1
    assert disabled_jobs[0].enabled is False
    assert len(scheduler.due_jobs()) == 0


def test_next_run_updated():
    """注册后 next_run_at 应被计算。"""
    scheduler = CronScheduler()
    job = CronJob(
        id="hourly",
        name="hourly",
        cron="0 * * * *",  # 每小时
        script="echo hourly",
    )
    scheduler.register(job)

    # 从调度器获取任务，检查 next_run_at
    hourly_jobs = scheduler.list_jobs()
    assert len(hourly_jobs) == 1
    assert hourly_jobs[0].next_run_at is not None

    from datetime import datetime
    assert hourly_jobs[0].next_run_at > datetime.now()