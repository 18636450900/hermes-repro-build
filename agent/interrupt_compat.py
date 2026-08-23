"""中断兼容性模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 agent/interrupt_compat.py。
【作用】处理 Ctrl+C、信号、超时等各种中断情况。
【为什么需要】生产版优雅退出和状态恢复。
【实现策略】信号处理器 + 状态保存 + 优雅恢复。
"""

import logging
import signal
import sys
import threading
import time
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)

# 中断状态枚举
class InterruptState:
    """中断状态机。

    为什么使用状态机：清晰管理中断流程，避免竞态条件。
    """
    IDLE = "idle"
    INTERRUPTING = "interrupting"
    INTERRUPTED = "interrupted"
    RESTORING = "restoring"
    RESTORED = "restored"


class InterruptHandler:
    """中断处理器。

    为什么独立类：便于测试和替换（如 mock 信号）。
    """

    def __init__(self, timeout: float = 5.0):
        self.timeout = timeout
        self._state = InterruptState.IDLE
        self._interrupt_callback: Optional[Callable] = None
        self._restore_callback: Optional[Callable] = None
        self._interrupt_time: float = 0.0
        self._lock = threading.Lock()

    def set_interrupt_callback(self, callback: Callable):
        """设置中断回调函数。

        Args:
            callback: 中断时调用的函数
        """
        self._interrupt_callback = callback

    def set_restore_callback(self, callback: Callable):
        """设置恢复回调函数。

        Args:
            callback: 恢复时调用的函数
        """
        self._restore_callback = callback

    def request_interrupt(self):
        """请求中断。

        为什么独立方法：便于测试和手动触发。
        """
        with self._lock:
            if self._state == InterruptState.IDLE:
                logger.info("收到中断请求，准备退出...")
                self._state = InterruptState.INTERRUPTING
                self._interrupt_time = time.time()

                if self._interrupt_callback:
                    try:
                        self._interrupt_callback()
                    except Exception as e:
                        logger.error(f"中断回调执行失败: {e}")

    def check_timeout(self) -> bool:
        """检查是否超时。

        Returns:
            bool: True 如果已超时
        """
        with self._lock:
            if self._state == InterruptState.INTERRUPTING:
                elapsed = time.time() - self._interrupt_time
                if elapsed > self.timeout:
                    logger.warning(f"中断超时（{self.timeout}s），强制退出")
                    self._state = InterruptState.INTERRUPTED
                    return True
            return False

    def complete_interrupt(self):
        """完成中断流程。"""
        with self._lock:
            self._state = InterruptState.INTERRUPTED

    def restore_state(self):
        """恢复状态（用于中断后的清理）。"""
        with self._lock:
            self._state = InterruptState.RESTORING

            if self._restore_callback:
                try:
                    self._restore_callback()
                except Exception as e:
                    logger.error(f"恢复回调执行失败: {e}")

            self._state = InterruptState.RESTORED

    @property
    def state(self) -> str:
        """获取当前中断状态。"""
        with self._lock:
            return self._state

    @property
    def is_interrupted(self) -> bool:
        """检查是否已中断。"""
        return self._state in (InterruptState.INTERRUPTED, InterruptState.RESTORED)


def setup_signal_handlers(handler: InterruptHandler):
    """设置系统信号处理器。

    为什么独立函数：一次设置，全局生效。
    
    Args:
        handler: InterruptHandler 实例
    """
    def sigint_handler(signum, frame):
        logger.info(f"收到 SIGINT ({signum})，调用中断处理器...")
        handler.request_interrupt()

    def sigterm_handler(signum, frame):
        logger.info(f"收到 SIGTERM ({signum})，调用中断处理器...")
        handler.request_interrupt()

    # 注册信号处理器
    signal.signal(signal.SIGINT, sigint_handler)
    signal.signal(signal.SIGTERM, sigterm_handler)

    logger.info("信号处理器已设置")


class GracefulShutdown:
    """优雅关闭管理器。

    为什么独立类：组合多个关闭步骤，确保有序执行。
    """

    def __init__(self):
        self._steps: list = []
        self._interrupt_handler = InterruptHandler()

    def add_step(self, name: str, callback: Callable):
        """添加关闭步骤。

        Args:
            name: 步骤名称
            callback: 步骤回调函数
        """
        self._steps.append({"name": name, "callback": callback})

    def shutdown(self):
        """执行关闭流程。

        Returns:
            bool: 是否成功关闭
        """
        logger.info(f"开始优雅关闭，共 {len(self._steps)} 个步骤")

        for step in self._steps:
            try:
                logger.info(f"执行关闭步骤: {step['name']}")
                step["callback"]()
            except Exception as e:
                logger.error(f"关闭步骤 {step['name']} 失败: {e}")
                return False

        logger.info("优雅关闭完成")
        return True

    @property
    def interrupt_handler(self) -> InterruptHandler:
        """获取中断处理器。"""
        return self._interrupt_handler


# 全局中断处理器
_global_handler: Optional[InterruptHandler] = None


def get_interrupt_handler() -> InterruptHandler:
    """获取全局中断处理器实例。

    Returns:
        InterruptHandler: 全局中断处理器
    """
    global _global_handler
    if _global_handler is None:
        _global_handler = InterruptHandler()
    return _global_handler


def reset_interrupt_handler():
    """重置全局中断处理器（用于测试）。"""
    global _global_handler
    _global_handler = None


# 导出公共接口
__all__ = [
    "InterruptState",
    "InterruptHandler",
    "GracefulShutdown",
    "setup_signal_handlers",
    "get_interrupt_handler",
    "reset_interrupt_handler",
]
