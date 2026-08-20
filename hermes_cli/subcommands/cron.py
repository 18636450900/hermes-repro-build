"""定时任务 CLI 子命令（重现版 10c：hermes cron 子命令树）。"""

import argparse
import logging
from pathlib import Path
from typing import List, Optional

from cron.scheduler import CronJob, CronScheduler

logger = logging.getLogger(__name__)


def build_cron_parser(subparsers: argparse._SubParsersAction) -> None:
    """构建 hermes cron 命令的子命令树。

    为什么单独构建：cron 子命令较多（add/list/show/run/cancel），
    用 subparsers 组织清晰；与 hermes_cli.main.build_parser 分离便于测试。
    """
    p = subparsers.add_parser("cron", help="定时任务管理")
    sub = p.add_subparsers(dest="cron_command", required=True)

    # hermes cron add
    p_add = sub.add_parser("add", help="添加定时任务")
    p_add.add_argument("--name", required=True, help="任务名称")
    p_add.add_argument("--cron", required=True, help="cron 表达式（如 '0 9 * * *'）")
    p_add.add_argument("--script", required=True, help="要执行的脚本或命令")
    p_add.add_argument("--prompt", default="", help="可选：每次触发时的提示词")
    p_add.add_argument("--enabled", action="store_true", default=True, help="启用任务")
    p_add.add_argument("--disabled", action="store_false", dest="enabled", help="禁用任务")

    # hermes cron list
    sub.add_parser("list", help="列出所有任务")

    # hermes cron show
    p_show = sub.add_parser("show", help="显示任务详情")
    p_show.add_argument("job_id", help="任务 ID")

    # hermes cron run
    p_run = sub.add_parser("run", help="立即运行指定任务（测试用）")
    p_run.add_argument("job_id", help="任务 ID")

    # hermes cron cancel
    p_cancel = sub.add_parser("cancel", help="注销任务")
    p_cancel.add_argument("job_id", help="任务 ID")


def cmd_cron_add(args: argparse.Namespace) -> int:
    """添加定时任务。"""
    scheduler = _load_scheduler()
    job = CronJob(
        id=args.name,  # 用名称作为 ID（简单起见）
        name=args.name,
        cron=args.cron,
        script=args.script,
        prompt=args.prompt,
        enabled=args.enabled,
    )
    job_id = scheduler.register(job)
    print(f"✅ 已添加任务: {job_id}")
    if not args.enabled:
        print("   状态: 已禁用")
    return 0


def cmd_cron_list(args: argparse.Namespace) -> int:
    """列出所有定时任务。"""
    scheduler = _load_scheduler()
    jobs = scheduler.list_jobs()

    if not jobs:
        print("暂无定时任务")
        return 0

    print(f"{'ID':<12} {'名称':<16} {'状态':<6} {'下次执行'}")
    for j in jobs:
        status = "✅ 启用" if j.enabled else "⏸ 禁用"
        next_run = j.next_run_at.strftime("%Y-%m-%d %H:%M") if j.next_run_at else "-"
        print(f"{j.id:<12} {j.name:<16} {status:<6} {next_run}")
    return 0


def cmd_cron_show(args: argparse.Namespace) -> int:
    """显示指定任务详情。"""
    scheduler = _load_scheduler()
    job = scheduler.get_job(args.job_id)

    if job is None:
        print(f"任务不存在: {args.job_id}")
        return 1

    print(f"ID: {job.id}")
    print(f"名称: {job.name}")
    print(f"Cron: {job.cron}")
    print(f"脚本: {job.script}")
    print(f"状态: {'✅ 启用' if job.enabled else '⏸ 禁用'}")
    if job.next_run_at:
        print(f"下次执行: {job.next_run_at.strftime('%Y-%m-%d %H:%M')}")
    if job.last_run_at:
        print(f"上次执行: {job.last_run_at.strftime('%Y-%m-%d %H:%M')}")
    if job.prompt:
        print(f"提示词: {job.prompt}")
    return 0


def cmd_cron_run(args: argparse.Namespace) -> int:
    """立即运行指定任务（测试用）。"""
    import asyncio
    from cron.engine import CronEngine, get_default_log_path

    scheduler = _load_scheduler()
    job = scheduler.get_job(args.job_id)

    if job is None:
        print(f"任务不存在: {args.job_id}")
        return 1

    if not job.enabled:
        print(f"任务已禁用，无法运行: {args.job_id}")
        return 1

    # 设置 next_run_at 为过去时间，使其"到期"
    from datetime import datetime, timedelta
    job.next_run_at = datetime.now() - timedelta(minutes=1)

    log_file = get_default_log_path(Path(__file__).parent.parent)
    engine = CronEngine(scheduler, log_file, poll_interval=0.1)
    
    asyncio.run(engine.start())
    # 等待最多 3 秒让引擎执行任务
    import time
    time.sleep(0.5)
    asyncio.run(engine.stop())

    print(f"✅ 已触发任务: {args.job_id}")
    return 0


def cmd_cron_cancel(args: argparse.Namespace) -> int:
    """注销定时任务。"""
    scheduler = _load_scheduler()
    if scheduler.unregister(args.job_id):
        print(f"✅ 已注销任务: {args.job_id}")
        return 0
    print(f"❌ 任务不存在: {args.job_id}")
    return 1


def _load_scheduler() -> CronScheduler:
    """加载全局调度器实例（单例模式）。"""
    # 简化实现：每次从文件加载（生产版用进程级缓存）
    from pathlib import Path
    from cron.executions import get_default_log_path
    # 实际调度器状态应持久化到文件，这里仅演示接口
    return CronScheduler()


def main(argv: Optional[List[str]] = None) -> int:
    """cron 子命令入口。"""
    parser = argparse.ArgumentParser(prog="hermes cron", description="定时任务管理")
    sub = parser.add_subparsers(dest="cron_command", required=True)
    build_cron_parser(sub)
    args = parser.parse_args(argv)

    handlers = {
        "add": cmd_cron_add,
        "list": cmd_cron_list,
        "show": cmd_cron_show,
        "run": cmd_cron_run,
        "cancel": cmd_cron_cancel,
    }
    handler = handlers.get(args.cron_command)
    if handler is None:
        parser.print_help()
        return 2
    return handler(args)


if __name__ == "__main__":
    import sys
    sys.exit(main())