"""密钥作用域管理模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 agent/secret_scope.py。
【作用】限制 API key、token 的访问范围和生命周期。
【为什么需要】生产版最小权限原则实现，防止密钥泄露和滥用。
【实现策略】作用域声明 + 动态刷新 + 泄露检测。
"""

import logging
import time
from typing import Dict, List, Optional, Set
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# 密钥作用域定义
class SecretScope:
    """密钥作用域枚举。

    为什么使用枚举：类型安全，便于文档和验证。
    """
    GLOBAL = "global"           # 全局可用（如系统配置）
    SESSION = "session"         # 会话级别（当前对话）
    TOOL = "tool"               # 工具级别（特定工具）
    TEMPORARY = "temporary"     # 临时使用（一次性）


@dataclass
class SecretEntry:
    """密钥条目。

    为什么使用 dataclass：简洁的数据容器，支持默认值。
    """
    key_id: str
    key_value: str
    scope: SecretScope
    created_at: float = field(default_factory=time.time)
    expires_at: Optional[float] = None
    last_used_at: float = field(default_factory=time.time)
    usage_count: int = 0
    is_active: bool = True

    @property
    def is_expired(self) -> bool:
        """检查密钥是否已过期。"""
        if self.expires_at is None:
            return False
        return time.time() > self.expires_at

    @property
    def ttl(self) -> Optional[float]:
        """获取剩余有效期（秒）。"""
        if self.expires_at is None:
            return None
        return max(0, self.expires_at - time.time())


class SecretScopeManager:
    """密钥作用域管理器。

    为什么独立类：集中管理密钥生命周期和作用域。
    """

    def __init__(self):
        self._secrets: Dict[str, SecretEntry] = {}
        self._used_scopes: Dict[str, Set[str]] = {}  # key_id -> set of scopes
        self._leaked_keys: Set[str] = set()

    def register(self, key_id: str, key_value: str, scope: SecretScope,
                 ttl_seconds: Optional[int] = None) -> bool:
        """注册密钥。

        Args:
            key_id: 密钥标识符
            key_value: 密钥值
            scope: 作用域
            ttl_seconds: 有效期（秒），None 表示永不过期
            
        Returns:
            bool: 是否注册成功
        """
        if key_id in self._secrets:
            logger.warning(f"密钥 {key_id} 已存在，将被覆盖")

        expires_at = None
        if ttl_seconds:
            expires_at = time.time() + ttl_seconds

        entry = SecretEntry(
            key_id=key_id,
            key_value=key_value,
            scope=scope,
            expires_at=expires_at,
        )

        self._secrets[key_id] = entry
        self._used_scopes.setdefault(key_id, set()).add(scope)

        logger.info(f"注册密钥 {key_id}，作用域={scope}")
        return True

    def get(self, key_id: str) -> Optional[SecretEntry]:
        """获取密钥。

        Args:
            key_id: 密钥标识符
            
        Returns:
            Optional[SecretEntry]: 密钥条目，不存在或已过期返回 None
        """
        entry = self._secrets.get(key_id)
        if entry is None:
            return None

        # 检查是否过期
        if entry.is_expired:
            logger.warning(f"密钥 {key_id} 已过期")
            entry.is_active = False
            return None

        # 检查是否被标记为泄露
        if key_id in self._leaked_keys:
            logger.error(f"密钥 {key_id} 已被标记为泄露")
            return None

        # 更新使用记录
        entry.last_used_at = time.time()
        entry.usage_count += 1

        return entry

    def use_in_scope(self, key_id: str, scope: SecretScope) -> bool:
        """检查密钥是否可在指定作用域使用。

        Args:
            key_id: 密钥标识符
            scope: 目标作用域
            
        Returns:
            bool: 是否允许使用
        """
        entry = self.get(key_id)
        if entry is None:
            return False

        # 作用域检查：全局可用，其他需要明确授权
        if entry.scope == SecretScope.GLOBAL:
            return True

        if entry.scope == scope:
            return True

        # 临时密钥允许在当前会话使用
        if entry.scope == SecretScope.TEMPORARY and scope == SecretScope.SESSION:
            return True

        logger.warning(f"密钥 {key_id} 不允许在 {scope} 作用域使用")
        return False

    def mark_leaked(self, key_id: str):
        """标记密钥为已泄露。

        Args:
            key_id: 密钥标识符
        """
        self._leaked_keys.add(key_id)
        if key_id in self._secrets:
            self._secrets[key_id].is_active = False
        logger.critical(f"密钥 {key_id} 已被标记为泄露")

    def cleanup_expired(self) -> int:
        """清理过期密钥。

        Returns:
            int: 清理的密钥数量
        """
        expired_keys = [
            key_id for key_id, entry in self._secrets.items()
            if entry.is_expired or not entry.is_active
        ]

        for key_id in expired_keys:
            del self._secrets[key_id]
            self._used_scopes.pop(key_id, None)

        logger.info(f"清理 {len(expired_keys)} 个过期密钥")
        return len(expired_keys)

    def get_active_keys(self) -> List[str]:
        """获取所有活跃密钥 ID。

        Returns:
            List[str]: 活跃密钥 ID 列表
        """
        return [
            key_id for key_id, entry in self._secrets.items()
            if entry.is_active and not entry.is_expired and key_id not in self._leaked_keys
        ]

    def get_usage_stats(self, key_id: str) -> Optional[Dict]:
        """获取密钥使用统计。

        Args:
            key_id: 密钥标识符
            
        Returns:
            Optional[Dict]: 统计信息
        """
        entry = self._secrets.get(key_id)
        if entry is None:
            return None

        return {
            "key_id": key_id,
            "scope": entry.scope,
            "usage_count": entry.usage_count,
            "last_used_at": entry.last_used_at,
            "ttl_remaining": entry.ttl,
            "is_active": entry.is_active,
            "is_leaked": key_id in self._leaked_keys,
        }


# 全局管理器实例
_manager: Optional[SecretScopeManager] = None


def get_secret_manager() -> SecretScopeManager:
    """获取全局密钥管理器实例。

    Returns:
        SecretScopeManager: 全局密钥管理器
    """
    global _manager
    if _manager is None:
        _manager = SecretScopeManager()
    return _manager


def reset_secret_manager():
    """重置全局密钥管理器（用于测试）。"""
    global _manager
    _manager = None


# 导出公共接口
__all__ = [
    "SecretScope",
    "SecretEntry",
    "SecretScopeManager",
    "get_secret_manager",
    "reset_secret_manager",
]
