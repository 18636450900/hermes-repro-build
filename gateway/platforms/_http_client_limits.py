"""HTTP 客户端配置优化（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 gateway/platforms/_http_client_limits.py（84行）。
【作用】为长期运行的网关适配器提供优化的 httpx.Limits 配置。
【为什么需要】httpx 默认的 keepalive_expiry 是 5 秒，
在代理环境下 CLOSE_WAIT 连接可能堆积，导致文件描述符耗尽。

参考生产版 gateway/platforms/_http_client_limits.py。
"""

import os
from typing import Optional

try:
    import httpx
except ImportError:  # pragma: no cover
    httpx = None  # type: ignore


def platform_httpx_limits() -> Optional["httpx.Limits"]:
    """返回针对持久化平台适配器的 httpx.Limits 配置。

    【参数调整】
    - max_keepalive_connections=10：每个适配器足够，很少并行
    - keepalive_expiry=2.0：主动关闭空闲连接，避免代理 CLOSE_WAIT 堆积

    【环境变量覆盖】
    - HERMES_GATEWAY_HTTPX_KEEPALIVE_EXPIRY
    - HERMES_GATEWAY_HTTPX_MAX_KEEPALIVE
    """
    if httpx is None:
        return None

    def _env_float(name: str, default: float) -> float:
        raw = os.environ.get(name, "").strip()
        if not raw:
            return default
        try:
            val = float(raw)
        except (TypeError, ValueError):
            return default
        return val if val > 0 else default

    def _env_int(name: str, default: int) -> int:
        raw = os.environ.get(name, "").strip()
        if not raw:
            return default
        try:
            val = int(raw)
        except (TypeError, ValueError):
            return default
        return val if val > 0 else default

    keepalive_expiry = _env_float(
        "HERMES_GATEWAY_HTTPX_KEEPALIVE_EXPIRY", 2.0
    )
    max_keepalive = _env_int(
        "HERMES_GATEWAY_HTTPX_MAX_KEEPALIVE", 10
    )

    return httpx.Limits(
        max_keepalive_connections=max_keepalive,
        keepalive_expiry=keepalive_expiry,
    )
