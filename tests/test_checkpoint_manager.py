"""检查点管理器测试。"""

import pytest
import tempfile
import json
from pathlib import Path
from tools.checkpoint_manager import CheckpointManager, get_checkpoint_manager, reset_checkpoint_manager


class TestCheckpointManager:
    """测试 CheckpointManager 类。"""

    def setup_method(self, method):
        """每个测试前创建临时目录。"""
        self.temp_dir = tempfile.mkdtemp()
        self.manager = CheckpointManager(storage_dir=self.temp_dir)

    def test_create_and_restore(self):
        """创建和恢复检查点应正常工作。"""
        session_id = "test-session-123"
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"},
        ]

        checkpoint_id = self.manager.create_checkpoint(session_id, messages)
        assert checkpoint_id is not None

        restored = self.manager.restore_checkpoint(checkpoint_id)
        assert restored is not None
        assert restored["session_id"] == session_id
        assert len(restored["messages"]) == 2

    def test_list_checkpoints(self):
        """列出检查点应返回正确结果。"""
        # 创建多个检查点（带小延迟确保时间戳不同）
        import time
        for i in range(3):
            self.manager.create_checkpoint(f"session-{i}", [{"role": "user", "content": f"Msg {i}"}])
            time.sleep(0.01)  # 确保时间戳不同

        checkpoints = self.manager.list_checkpoints()
        assert len(checkpoints) == 3

    def test_list_checkpoints_by_session(self):
        """按会话过滤应正确工作。"""
        import time
        self.manager.create_checkpoint("session-1", [{"role": "user", "content": "A"}])
        time.sleep(0.01)
        self.manager.create_checkpoint("session-2", [{"role": "user", "content": "B"}])

        checkpoints = self.manager.list_checkpoints(session_id="session-1")
        assert len(checkpoints) == 1
        assert checkpoints[0]["session_id"] == "session-1"

    def test_delete_checkpoint(self):
        """删除检查点应成功。"""
        checkpoint_id = self.manager.create_checkpoint("session-1", [])
        assert self.manager.delete_checkpoint(checkpoint_id) is True
        assert self.manager.restore_checkpoint(checkpoint_id) is None

    def test_delete_nonexistent(self):
        """删除不存在的检查点应返回 False。"""
        assert self.manager.delete_checkpoint("nonexistent") is False

    def test_cleanup_old_checkpoints(self):
        """清理旧检查点应工作。"""
        # 创建检查点
        for i in range(5):
            self.manager.create_checkpoint("session-1", [])

        # 清理（保留 2 个）
        cleaned = self.manager.cleanup_old_checkpoints(max_count_per_session=2)
        # 清理后应保留 2 个
        checkpoints = self.manager.list_checkpoints()
        assert len(checkpoints) == 2

    def test_get_stats(self):
        """统计信息应正确。"""
        self.manager.create_checkpoint("session-1", [{"role": "user", "content": "Hello"}])

        stats = self.manager.get_stats()
        assert stats["total_checkpoints"] == 1
        assert stats["total_sessions"] == 1


class TestGlobalFunctions:
    """测试全局函数。"""

    def teardown_method(self, method):
        """每个测试后重置全局状态。"""
        reset_checkpoint_manager()

    def test_get_singleton(self):
        """应返回单例实例。"""
        mgr1 = get_checkpoint_manager()
        mgr2 = get_checkpoint_manager()
        assert mgr1 is mgr2

    def test_reset_clears_singleton(self):
        """重置后应创建新实例。"""
        mgr1 = get_checkpoint_manager()
        reset_checkpoint_manager()
        mgr2 = get_checkpoint_manager()
        assert mgr1 is not mgr2
