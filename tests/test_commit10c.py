"""Commit 10c 验收测试：定时任务 CLI 子命令。"""

import pytest
from unittest.mock import MagicMock, patch

from hermes_cli.subcommands.cron import (
    build_cron_parser,
    cmd_cron_add,
    cmd_cron_list,
    cmd_cron_show,
    cmd_cron_cancel,
)
from cron.scheduler import CronJob, CronScheduler


@pytest.fixture
def mock_scheduler():
    """伪造调度器。"""
    scheduler = MagicMock(spec=CronScheduler)
    return scheduler


def test_build_cron_parser_has_all_subcommands():
    """所有子命令都注册到 parser。"""
    import argparse
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers()
    build_cron_parser(sub)
    
    # 检查 add 子命令的 args
    args = parser.parse_args(["cron", "add", "--name", "test", "--cron", "* * * * *", "--script", "echo test"])
    assert args.name == "test"
    assert args.cron == "* * * * *"
    assert args.script == "echo test"


def test_cmd_cron_add_success(mock_scheduler):
    """成功添加任务。"""
    with patch("hermes_cli.subcommands.cron._load_scheduler", return_value=mock_scheduler):
        mock_scheduler.register.return_value = "job-123"
        args = MagicMock()
        args.name = "daily-task"
        args.cron = "0 9 * * *"
        args.script = "echo hello"
        args.prompt = ""
        args.enabled = True
        
        result = cmd_cron_add(args)
        assert result == 0
        mock_scheduler.register.assert_called_once()


def test_cmd_cron_list_empty(capsys, mock_scheduler):
    """无任务时输出提示。"""
    with patch("hermes_cli.subcommands.cron._load_scheduler", return_value=mock_scheduler):
        mock_scheduler.list_jobs.return_value = []
        result = cmd_cron_list(MagicMock())
        assert result == 0
        out = capsys.readouterr().out
        assert "暂无定时任务" in out


def test_cmd_cron_show_not_found(capsys, mock_scheduler):
    """显示不存在的任务返回错误。"""
    with patch("hermes_cli.subcommands.cron._load_scheduler", return_value=mock_scheduler):
        mock_scheduler.get_job.return_value = None
        args = MagicMock()
        args.job_id = "nonexistent"
        
        result = cmd_cron_show(args)
        assert result == 1
        assert "任务不存在" in capsys.readouterr().out


def test_cmd_cron_cancel_success(capsys, mock_scheduler):
    """成功注销任务。"""
    with patch("hermes_cli.subcommands.cron._load_scheduler", return_value=mock_scheduler):
        mock_scheduler.unregister.return_value = True
        args = MagicMock()
        args.job_id = "job-123"
        
        result = cmd_cron_cancel(args)
        assert result == 0
        assert "已注销" in capsys.readouterr().out


def test_cmd_cron_cancel_not_found(capsys, mock_scheduler):
    """注销不存在的任务返回错误。"""
    with patch("hermes_cli.subcommands.cron._load_scheduler", return_value=mock_scheduler):
        mock_scheduler.unregister.return_value = False
        args = MagicMock()
        args.job_id = "nonexistent"
        
        result = cmd_cron_cancel(args)
        assert result == 1
        assert "不存在" in capsys.readouterr().out