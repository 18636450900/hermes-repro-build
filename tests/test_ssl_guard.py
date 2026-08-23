"""SSL/TLS 防护模块测试。"""

import pytest
from unittest.mock import patch, MagicMock
from agent.ssl_guard import SSLGuard, SSLVerificationResult, get_ssl_guard, reset_ssl_guard, is_https_safe


class TestSSLVerificationResult:
    """测试 SSLVerificationResult 类。"""

    def test_valid_no_warnings(self):
        """无错误无警告时应为安全。"""
        result = SSLVerificationResult(valid=True)
        assert result.is_safe is True

    def test_with_errors(self):
        """有错误时应不安全。"""
        result = SSLVerificationResult(valid=False, errors=["error1"])
        assert result.is_safe is False

    def test_to_dict(self):
        """应正确转换为字典。"""
        result = SSLVerificationResult(valid=True, warnings=["warn1"])
        d = result.to_dict()
        assert d["valid"] is True
        assert d["warnings"] == ["warn1"]


class TestSSLGuard:
    """测试 SSLGuard 类。"""

    def test_create_context(self):
        """应能创建 SSL 上下文。"""
        guard = SSLGuard(verify_mode=True)
        context = guard.create_ssl_context()
        assert context is not None

    def test_create_context_no_verify(self):
        """不应验证时应创建宽松上下文。"""
        guard = SSLGuard(verify_mode=False)
        context = guard.create_ssl_context()
        import ssl
        # 验证模式应被关闭（CERT_NONE = 0）
        # 注意：某些 Python 实现可能不允许同时设置 check_hostname=False 和 CERT_NONE
        assert context.verify_mode in (ssl.CERT_NONE, 0, ssl.VerifyMode.CERT_NONE)

    @patch('socket.create_connection')
    @patch('ssl.create_default_context')
    def test_verify_host_success(self, mock_context, mock_socket):
        """成功验证应返回有效结果。"""
        # 模拟 SSL 套接字
        mock_ssock = MagicMock()
        mock_ssock.getpeercert.return_value = {
            "notAfter": "Dec 31 23:59:59 2099 GMT",
            "subject": (("commonName", "example.com"),),
        }
        mock_context.return_value.wrap_socket.return_value.__enter__ = MagicMock(return_value=mock_ssock)
        mock_context.return_value.wrap_socket.return_value.__exit__ = MagicMock(return_value=False)

        guard = SSLGuard(verify_mode=True)
        result = guard.verify_host("example.com")
        assert result.valid is True


class TestGlobalFunctions:
    """测试全局函数。"""

    def teardown_method(self, method):
        """每个测试后重置全局状态。"""
        reset_ssl_guard()

    def test_get_singleton(self):
        """应返回单例实例。"""
        guard1 = get_ssl_guard()
        guard2 = get_ssl_guard()
        assert guard1 is guard2

    def test_reset_clears_singleton(self):
        """重置后应创建新实例。"""
        guard1 = get_ssl_guard()
        reset_ssl_guard()
        guard2 = get_ssl_guard()
        assert guard1 is not guard2
