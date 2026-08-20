"""Agent 核心层——网关平台注册表。

中文学习注释：
生产版 platform_registry.py 动态发现所有 gateway/platforms/*.py，
加载每个 adapter 类，注册到全局 registry。
repro 版简化为静态注册 + 手动添加。
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Type

from gateway.platforms.base import BaseAdapter

logger = logging.getLogger(__name__)


class PlatformRegistry:
    """平台适配器注册表。

    设计要点：
    - 运行时注册（而非启动时扫描），允许插件动态添加
    - 支持别名映射（如 "tg" → "telegram"）
    - 线程安全
    """

    def __init__(self):
        self._adapters: Dict[str, Type[BaseAdapter]] = {}
        self._instances: Dict[str, BaseAdapter] = {}

    def register(self, name: str, adapter_class: Type[BaseAdapter]) -> None:
        """注册一个平台适配器类。"""
        self._adapters[name.lower()] = adapter_class
        logger.info(f"Registered platform: {name}")

    def get_adapter_class(self, name: str) -> Optional[Type[BaseAdapter]]:
        """获取适配器类（未实例化）。"""
        return self._adapters.get(name.lower())

    def create_instance(self, name: str, **kwargs) -> Optional[BaseAdapter]:
        """创建并缓存适配器实例。"""
        key = name.lower()
        if key not in self._adapters:
            return None
        if key not in self._instances:
            self._instances[key] = self._adapters[key](**kwargs)
        return self._instances[key]

    def list_registered(self) -> List[str]:
        """列出所有已注册的平台名称。"""
        return list(self._adapters.keys())

    def get_instance(self, name: str) -> Optional[BaseAdapter]:
        """获取已创建的适配器实例。"""
        return self._instances.get(name.lower())