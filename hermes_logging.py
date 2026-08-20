"""统一日志基础设施（重现版）。"""

import logging
import sys
from pathlib import Path

# ============================================================
# 中文学习注释：
# 作用：所有模块共用的日志配置——格式统一、控制台+文件双输出。
# 为什么独立成文件：CLI/网关/定时任务多进程都要记日志，
#   集中配置保证格式一致、轮转不打架（生产版还处理 Windows 多进程锁）。
# ============================================================

_DEFAULT_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"


def setup_logging(
    level: int = logging.INFO,
    log_file: str | None = None,
) -> None:
    """全局日志配置：控制台 + 可选文件输出。

    为什么做成函数而非模块级直接配置：测试环境/子进程可独立调用，
    避免 import 时副作用。
    """
    root = logging.getLogger()
    root.setLevel(level)

    if not root.handlers:
        fmt = logging.Formatter(_DEFAULT_FORMAT)
        console = logging.StreamHandler(sys.stderr)
        console.setFormatter(fmt)
        root.addHandler(console)

        if log_file:
            # 文件输出（生产版用 RotatingFileHandler + 跨进程锁，
            # 重现版用最简写文件，见 18_复现环境 的 Windows 轮转坑说明）
            Path(log_file).parent.mkdir(parents=True, exist_ok=True)
            fh = logging.FileHandler(log_file, encoding="utf-8")
            fh.setFormatter(fmt)
            root.addHandler(fh)