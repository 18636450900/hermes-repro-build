"""SSL/TLS 防护模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 agent/ssl_guard.py。
【作用】验证证书链、检测过期证书、防止中间人攻击。
【为什么需要】生产版 HTTPS 通信安全基础。
【实现策略】证书验证 + 过期检测 + 证书指纹匹配。
"""

import logging
import ssl
import socket
import certifi
from datetime import datetime
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class SSLVerificationResult:
    """SSL 验证结果。"""

    def __init__(self, valid: bool, errors: List[str] = None, warnings: List[str] = None):
        self.valid = valid
        self.errors = errors or []
        self.warnings = warnings or []

    @property
    def is_safe(self) -> bool:
        """是否安全（无错误且有警告时谨慎）。"""
        return len(self.errors) == 0 and len(self.warnings) == 0

    def to_dict(self) -> Dict:
        return {
            "valid": self.valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "is_safe": self.is_safe,
        }


class SSLGuard:
    """SSL/TLS 安全守卫。

    为什么独立类：便于测试和替换（如 mock 证书验证）。
    """

    def __init__(self, verify_mode: bool = True,
                 ca_certs: Optional[str] = None,
                 check_expiry: bool = True):
        self.verify_mode = verify_mode
        self.ca_certs = ca_certs or certifi.where()
        self.check_expiry = check_expiry

    def verify_host(self, host: str, port: int = 443,
                    timeout: float = 5.0) -> SSLVerificationResult:
        """验证主机 SSL 证书。

        Args:
            host: 主机名
            port: 端口号（默认 443）
            timeout: 连接超时（秒）

        Returns:
            SSLVerificationResult: 验证结果
        """
        errors = []
        warnings = []

        try:
            # 创建 SSL 上下文
            context = ssl.create_default_context()
            context.check_hostname = self.verify_mode
            context.verify_mode = ssl.CERT_REQUIRED if self.verify_mode else ssl.CERT_NONE

            # 连接并获取证书
            with socket.create_connection((host, port), timeout=timeout) as sock:
                with context.wrap_socket(sock, server_hostname=host) as ssock:
                    cert = ssock.getpeercert()

                    # 验证证书信息
                    if not cert:
                        errors.append("无法获取服务器证书")
                        return SSLVerificationResult(valid=False, errors=errors, warnings=warnings)

                    # 检查过期时间
                    if self.check_expiry:
                        expiry_errors = self._check_certificate_expiry(cert)
                        errors.extend(expiry_errors)

                    # 检查证书指纹
                    fingerprint_warnings = self._check_certificate_fingerprint(cert, host)
                    warnings.extend(fingerprint_warnings)

                    logger.debug(f"SSL 验证完成: host={host}, valid={len(errors) == 0}")

        except ssl.SSLCertVerificationError as e:
            errors.append(f"证书验证失败: {str(e)}")
        except socket.timeout:
            errors.append(f"连接超时: {host}:{port}")
        except Exception as e:
            errors.append(f"SSL 验证异常: {str(e)}")

        return SSLVerificationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
        )

    def _check_certificate_expiry(self, cert: Dict) -> List[str]:
        """检查证书过期时间。

        Args:
            cert: 证书字典

        Returns:
            List[str]: 错误列表
        """
        errors = []

        # 解析有效期
        not_after = cert.get("notAfter")
        if not not_after:
            errors.append("证书缺少过期时间")
            return errors

        try:
            expiry_date = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z")
            days_until_expiry = (expiry_date - datetime.utcnow()).days

            if days_until_expiry < 0:
                errors.append(f"证书已过期 {abs(days_until_expiry)} 天")
            elif days_until_expiry < 7:
                errors.append(f"证书将在 {days_until_expiry} 天内过期")
            elif days_until_expiry < 30:
                logger.warning(f"证书即将过期（{days_until_expiry} 天）")

        except ValueError:
            errors.append("证书过期时间格式无效")

        return errors

    def _check_certificate_fingerprint(self, cert: Dict, host: str) -> List[str]:
        """检查证书指纹是否与已知指纹匹配。

        Args:
            cert: 证书字典
            host: 主机名

        Returns:
            List[str]: 警告列表
        """
        warnings = []

        # 简化版：只检查证书是否存在
        # 生产版会检查指纹白名单
        subject = cert.get("subject")
        if not subject:
            warnings.append("证书缺少主题信息")

        return warnings

    def create_ssl_context(self, verify: Optional[bool] = None) -> ssl.SSLContext:
        """创建 SSL 上下文。

        Args:
            verify: 是否验证证书（可选，默认使用 self.verify_mode）

        Returns:
            ssl.SSLContext: SSL 上下文
        """
        context = ssl.create_default_context()
        # 优先使用传入参数，否则使用实例的 verify_mode
        use_verify = verify if verify is not None else self.verify_mode

        # ⚠️ Windows 特殊处理：必须先禁用 check_hostname 才能设置 CERT_NONE
        if use_verify:
            context.check_hostname = True
            context.verify_mode = ssl.CERT_REQUIRED
        else:
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE

        if verify and self.ca_certs:
            context.load_verify_locations(self.ca_certs)

        return context


# 全局守卫实例
_guard: Optional[SSLGuard] = None


def get_ssl_guard() -> SSLGuard:
    """获取全局 SSL 守卫实例。"""
    global _guard
    if _guard is None:
        _guard = SSLGuard()
    return _guard


def reset_ssl_guard():
    """重置全局 SSL 守卫（用于测试）。"""
    global _guard
    _guard = None


def is_https_safe(url: str, timeout: float = 5.0) -> bool:
    """快速检查 URL 是否安全。

    Args:
        url: 完整 URL
        timeout: 超时时间

    Returns:
        bool: 是否安全
    """
    import re
    from urllib.parse import urlparse

    parsed = urlparse(url)
    if parsed.scheme != "https":
        return False

    guard = get_ssl_guard()
    result = guard.verify_host(parsed.hostname or "", parsed.port or 443, timeout)
    return result.is_safe


# 导出公共接口
__all__ = [
    "SSLGuard",
    "SSLVerificationResult",
    "get_ssl_guard",
    "reset_ssl_guard",
    "is_https_safe",
]
