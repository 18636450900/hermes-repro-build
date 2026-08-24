"""Webhook 平台适配器的测试。

注意：由于 WebhookAdapter 是抽象类，这些测试主要验证常量和非抽象方法。
"""

import pytest
import hashlib
import hmac as hmac_module


class TestWebhookConstants:
    """Webhook 常量测试类。"""
    
    def test_default_port(self):
        """测试默认端口。"""
        from gateway.platforms.webhook import DEFAULT_PORT
        assert DEFAULT_PORT == 8644
    
    def test_insecure_constant(self):
        """测试不安全认证常量。"""
        from gateway.platforms.webhook import _INSECURE_NO_AUTH
        assert _INSECURE_NO_AUTH == "INSECURE_NO_AUTH"
    
    def test_module_imports(self):
        """测试模块可以正常导入。"""
        import gateway.platforms.webhook as webhook_module
        
        assert hasattr(webhook_module, 'WebhookAdapter')
        assert hasattr(webhook_module, 'DEFAULT_PORT')
        assert hasattr(webhook_module, '_INSECURE_NO_AUTH')


class TestWebhookHMAC:
    """HMAC 验证测试类。"""
    
    def test_hmac_verification_logic(self):
        """测试 HMAC 验证逻辑（独立于类）。"""
        secret = "test-secret"
        body = b"test body"
        
        # 计算正确签名
        correct_signature = hmac_module.new(
            secret.encode(), body, hashlib.sha256
        ).hexdigest()
        
        # 计算错误签名
        wrong_signature = "invalid_hash"
        
        assert correct_signature != wrong_signature
        assert len(correct_signature) == 64  # SHA256 输出长度
    
    def test_hmac_compare_digest(self):
        """测试 HMAC 比较函数。"""
        import hmac
        
        secret = "test-secret"
        body = b"test body"
        correct = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        
        assert hmac.compare_digest(correct, correct) is True
        assert hmac.compare_digest(correct, "wrong") is False


class TestWebhookModuleStructure:
    """Webhook 模块结构测试类。"""
    
    def test_webhook_module_exists(self):
        """测试 webhook 模块存在。"""
        from gateway.platforms import webhook
        
        assert webhook is not None
    
    def test_message_deduplicator_import(self):
        """测试可以导入 MessageDeduplicator。"""
        from gateway.platforms.helpers import MessageDeduplicator
        
        dedup = MessageDeduplicator()
        assert dedup.is_duplicate("test") is False
    
    def test_webhook_adapter_is_abstract(self):
        """测试 WebhookAdapter 是抽象类。"""
        from gateway.platforms.webhook import WebhookAdapter
        from abc import ABC
        
        assert issubclass(WebhookAdapter, ABC)
