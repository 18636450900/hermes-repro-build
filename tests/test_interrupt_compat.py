"""中断兼容性模块测试。"""

import pytest
import signal
import threading
import time
from agent.interrupt_compat import (
    InterruptState,
    InterruptHandler,
    GracefulShutdown,
    setup_signal_handlers,
    get_interrupt_handler,
    reset_interrupt_handler,
)


class TestInterruptState:
    """测试 InterruptState 枚举。"""

    def test_states_exist(self):
        """所有状态应存在。"""
        assert hasattr(InterruptState, "IDLE")
        assert hasattr(InterruptState, "INTERRUPTING")
        assert hasattr(InterruptState, "INTERRUPTED")
        assert hasattr(InterruptState, "RESTORING")
        assert hasattr(InterruptState, "RESTORED")


class TestInterruptHandler:
    """测试 InterruptHandler 类。"""

    def test_initial_state(self):
        """初始状态应为 IDLE。"""
        handler = InterruptHandler()
        assert handler.state == InterruptState.IDLE

    def test_request_interrupt(self):
        """请求中断应改变状态。"""
        handler = InterruptHandler()
        handler.request_interrupt()
        assert handler.state == InterruptState.INTERRUPTING

    def test_callback_invoked(self):
        """回调函数应在中断时被调用。"""
        handler = InterruptHandler()
        called = []

        def callback():
            called.append(True)

        handler.set_interrupt_callback(callback)
        handler.request_interrupt()
        assert len(called) == 1

    def test_timeout_check(self):
        """超时检查应正确工作。"""
        handler = InterruptHandler(timeout=0.1)
        handler.request_interrupt()
        time.sleep(0.2)
        assert handler.check_timeout() is True

    def test_complete_interrupt(self):
        """完成中断应改变状态。"""
        handler = InterruptHandler()
        handler.request_interrupt()
        handler.complete_interrupt()
        assert handler.state == InterruptState.INTERRUPTED

    def test_restore_state(self):
        """恢复状态应正确执行。"""
        handler = InterruptHandler()
        handler.request_interrupt()
        handler.complete_interrupt()
        handler.restore_state()
        assert handler.state == InterruptState.RESTORED

    def test_is_interrupted_property(self):
        """is_interrupted 属性应正确反映状态。"""
        handler = InterruptHandler()
        assert handler.is_interrupted is False
        handler.request_interrupt()
        handler.complete_interrupt()
        assert handler.is_interrupted is True


class TestGracefulShutdown:
    """测试 GracefulShutdown 类。"""

    def test_create_instance(self):
        """应能创建实例。"""
        shutdown = GracefulShutdown()
        assert isinstance(shutdown, GracefulShutdown)

    def test_add_step(self):
        """应能添加关闭步骤。"""
        shutdown = GracefulShutdown()
        steps_called = []

        def step_callback():
            steps_called.append("step1")

        shutdown.add_step("step1", step_callback)
        assert len(shutdown._steps) == 1

    def test_shutdown_execution(self):
        """关闭流程应按顺序执行。"""
        shutdown = GracefulShutdown()
        executed = []

        def step1():
            executed.append(1)

        def step2():
            executed.append(2)

        shutdown.add_step("step1", step1)
        shutdown.add_step("step2", step2)
        result = shutdown.shutdown()

        assert result is True
        assert executed == [1, 2]

    def test_interrupt_handler_property(self):
        """应返回关联的中断处理器。"""
        shutdown = GracefulShutdown()
        handler = shutdown.interrupt_handler
        assert isinstance(handler, InterruptHandler)


class TestGlobalFunctions:
    """测试全局函数。"""

    def teardown_method(self, method):
        """每个测试后重置全局状态。"""
        reset_interrupt_handler()

    def test_get_singleton(self):
        """应返回单例实例。"""
        handler1 = get_interrupt_handler()
        handler2 = get_interrupt_handler()
        assert handler1 is handler2

    def test_reset_clears_singleton(self):
        """重置后应创建新实例。"""
        handler1 = get_interrupt_handler()
        reset_interrupt_handler()
        handler2 = get_interrupt_handler()
        assert handler1 is not handler2
