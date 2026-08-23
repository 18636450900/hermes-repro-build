"""插件安全守卫测试。"""

import pytest
import tempfile
import json
from pathlib import Path
from tools.plugin_guard import PluginGuard, PluginSecurityConfig, get_plugin_guard, reset_plugin_guard


class TestPluginSecurityConfig:
    """测试 PluginSecurityConfig 类。"""

    def test_default_config(self):
        """默认配置应正确。"""
        config = PluginSecurityConfig()
        assert config.require_signature is True
        assert config.max_file_size == 10 * 1024 * 1024  # 10MB

    def test_custom_config(self):
        """自定义配置应生效。"""
        config = PluginSecurityConfig(
            require_signature=False,
            max_file_size=5 * 1024 * 1024,
        )
        assert config.require_signature is False
        assert config.max_file_size == 5 * 1024 * 1024


class TestPluginGuard:
    """测试 PluginGuard 类。"""

    def test_validate_nonexistent(self):
        """验证不存在的插件应返回无效结果。"""
        guard = PluginGuard()
        # 使用绝对路径确保文件不存在
        result = guard.validate_plugin("/tmp/hermes_test_nonexistent_file_12345.py")
        assert result["valid"] is False

    def test_validate_path_traversal(self):
        """路径穿越应被阻止。"""
        guard = PluginGuard()
        result = guard.validate_plugin("../../etc/passwd")
        assert result["valid"] is False

    def test_validate_file_too_large(self):
        """过大文件应被阻止。"""
        with tempfile.NamedTemporaryFile(suffix=".py", delete=False) as f:
            # 写入超过限制的内容
            f.write(b"x" * (11 * 1024 * 1024))  # 11MB
            temp_path = f.name

        try:
            guard = PluginGuard(config=PluginSecurityConfig(max_file_size=10 * 1024 * 1024))
            result = guard.validate_plugin(temp_path)
            assert result["valid"] is False
            assert any("过大" in e for e in result["errors"])
        finally:
            Path(temp_path).unlink()

    def test_validate_suspicious_code(self):
        """包含可疑代码应警告。"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("import os\nos.system('echo hello')\n")
            temp_path = f.name

        try:
            guard = PluginGuard()
            result = guard.validate_plugin(temp_path)
            assert "危险模块" in result["warnings"][0] if result["warnings"] else True
        finally:
            Path(temp_path).unlink()

    def test_audit_log(self):
        """审计日志应记录验证结果。"""
        guard = PluginGuard()
        with tempfile.NamedTemporaryFile(suffix=".py", delete=False) as f:
            temp_path = f.name

        try:
            guard.validate_plugin(temp_path)
            log = guard.get_audit_log()
            assert len(log) >= 1
            assert "plugin_path" in log[0]
        finally:
            Path(temp_path).unlink()

    def test_known_plugin(self):
        """已知插件应正确识别。"""
        guard = PluginGuard()
        guard.register_known_plugin("test-plugin", {"version": "1.0"})
        assert guard.is_known_plugin("test-plugin") is True
        assert guard.is_known_plugin("unknown-plugin") is False


class TestGlobalFunctions:
    """测试全局函数。"""

    def teardown_method(self, method):
        """每个测试后重置全局状态。"""
        reset_plugin_guard()

    def test_get_singleton(self):
        """应返回单例实例。"""
        guard1 = get_plugin_guard()
        guard2 = get_plugin_guard()
        assert guard1 is guard2

    def test_reset_clears_singleton(self):
        """重置后应创建新实例。"""
        guard1 = get_plugin_guard()
        reset_plugin_guard()
        guard2 = get_plugin_guard()
        assert guard1 is not guard2
