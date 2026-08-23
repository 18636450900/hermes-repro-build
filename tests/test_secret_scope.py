"""密钥作用域管理模块测试。"""

import pytest
from agent.secret_scope import (
    SecretScope,
    SecretEntry,
    SecretScopeManager,
    get_secret_manager,
    reset_secret_manager,
)


class TestSecretScope:
    """测试 SecretScope 枚举。"""

    def test_scopes_exist(self):
        """所有作用域应存在。"""
        assert hasattr(SecretScope, "GLOBAL")
        assert hasattr(SecretScope, "SESSION")
        assert hasattr(SecretScope, "TOOL")
        assert hasattr(SecretScope, "TEMPORARY")


class TestSecretEntry:
    """测试 SecretEntry 数据类。"""

    def test_create_entry(self):
        """应能创建条目。"""
        entry = SecretEntry(
            key_id="test_key",
            key_value="secret123",
            scope=SecretScope.GLOBAL,
        )
        assert entry.key_id == "test_key"
        assert entry.is_active is True
        assert entry.usage_count == 0

    def test_expired_entry(self):
        """过期条目应标记为已过期。"""
        entry = SecretEntry(
            key_id="test_key",
            key_value="secret",
            scope=SecretScope.GLOBAL,
            expires_at=0.0,  # 已过期
        )
        assert entry.is_expired is True

    def test_non_expired_entry(self):
        """未过期条目应标记为有效。"""
        entry = SecretEntry(
            key_id="test_key",
            key_value="secret",
            scope=SecretScope.GLOBAL,
            expires_at=9999999999.0,  # 未来
        )
        assert entry.is_expired is False

    def test_ttl_calculation(self):
        """TTL 计算应正确。"""
        entry = SecretEntry(
            key_id="test_key",
            key_value="secret",
            scope=SecretScope.GLOBAL,
            expires_at=None,
        )
        assert entry.ttl is None


class TestSecretScopeManager:
    """测试 SecretScopeManager 类。"""

    def setup_method(self, method):
        """每个测试前创建新管理器。"""
        self.manager = SecretScopeManager()

    def test_register_and_get(self):
        """注册和获取应正常工作。"""
        self.manager.register("key1", "secret1", "global")
        entry = self.manager.get("key1")
        assert entry is not None
        assert entry.key_id == "key1"
        assert entry.key_value == "secret1"

    def test_get_nonexistent(self):
        """获取不存在的密钥应返回 None。"""
        entry = self.manager.get("nonexistent")
        assert entry is None

    def test_usage_count_increases(self):
        """使用次数应随调用增加。"""
        self.manager.register("key1", "secret1", "global")
        self.manager.get("key1")
        self.manager.get("key1")
        entry = self.manager.get("key1")
        assert entry.usage_count == 3

    def test_scope_restriction(self):
        """作用域限制应生效。"""
        self.manager.register("key1", "secret1", "tool")
        # TOOL 密钥不应在 SESSION 作用域使用
        assert self.manager.use_in_scope("key1", SecretScope.SESSION) is False

    def test_global_scope_allowed_anywhere(self):
        """全局密钥应在任何作用域可用。"""
        self.manager.register("key1", "secret1", "global")
        assert self.manager.use_in_scope("key1", SecretScope.TOOL) is True
        assert self.manager.use_in_scope("key1", SecretScope.SESSION) is True

    def test_mark_leaked(self):
        """标记泄露应使密钥不可用。"""
        self.manager.register("key1", "secret1", "global")
        self.manager.mark_leaked("key1")
        entry = self.manager.get("key1")
        assert entry is None

    def test_cleanup_expired(self):
        """清理过期密钥应移除过期条目。"""
        self.manager.register(
            "key1", "secret1", "global",
            ttl_seconds=-1  # 已过期
        )
        count = self.manager.cleanup_expired()
        assert count >= 1
        assert self.manager.get("key1") is None

    def test_get_active_keys(self):
        """获取活跃密钥应返回正确列表。"""
        self.manager.register("key1", "secret1", "global")
        self.manager.register("key2", "secret2", SecretScope.TOOL)
        active = self.manager.get_active_keys()
        assert "key1" in active
        assert "key2" in active

    def test_usage_stats(self):
        """使用统计应正确返回。"""
        self.manager.register("key1", "secret1", "global")
        self.manager.get("key1")
        stats = self.manager.get_usage_stats("key1")
        assert stats["usage_count"] == 1
        assert stats["is_active"] is True
        assert stats["scope"] == SecretScope.GLOBAL


class TestGlobalFunctions:
    """测试全局函数。"""

    def teardown_method(self, method):
        """每个测试后重置全局状态。"""
        reset_secret_manager()

    def test_get_singleton(self):
        """应返回单例实例。"""
        manager1 = get_secret_manager()
        manager2 = get_secret_manager()
        assert manager1 is manager2

    def test_reset_clears_singleton(self):
        """重置后应创建新实例。"""
        manager1 = get_secret_manager()
        reset_secret_manager()
        manager2 = get_secret_manager()
        assert manager1 is not manager2
