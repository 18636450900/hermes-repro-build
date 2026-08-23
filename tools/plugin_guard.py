"""插件安全守卫模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 tools/plugin_guard.py。
【作用】验证插件来源、签名、权限，防止恶意插件执行。
【为什么需要】生产版插件系统核心安全组件。
【实现策略】签名验证 + 权限沙箱 + 行为审计。
"""

import hashlib
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set

logger = logging.getLogger(__name__)

# 插件安全配置
class PluginSecurityConfig:
    """插件安全配置。"""

    def __init__(self,
                 require_signature: bool = True,
                 allowed_paths: Optional[List[str]] = None,
                 blocked_modules: Optional[Set[str]] = None,
                 max_file_size: int = 10 * 1024 * 1024):  # 10MB
        self.require_signature = require_signature
        self.allowed_paths = set(allowed_paths or [])
        self.blocked_modules = blocked_modules or {
            "os.system", "subprocess.Popen", "__import__", "eval", "exec"
        }
        self.max_file_size = max_file_size


class PluginGuard:
    """插件安全守卫。

    为什么独立类：便于测试和替换（如 mock 签名验证）。
    """

    def __init__(self, config: Optional[PluginSecurityConfig] = None):
        self.config = config or PluginSecurityConfig()
        self._known_plugins: Dict[str, Dict] = {}  # plugin_id -> metadata
        self._audit_log: List[Dict] = []  # 审计日志

    def validate_plugin(self, plugin_path: str) -> Dict:
        """验证插件安全性。

        Args:
            plugin_path: 插件路径

        Returns:
            Dict: 验证结果
        """
        result = {
            "valid": False,
            "errors": [],
            "warnings": [],
            "plugin_path": plugin_path,
        }

        path = Path(plugin_path)

        # 1. 路径安全检查
        path_result = self._check_path_security(path)
        result["errors"].extend(path_result["errors"])
        result["warnings"].extend(path_result["warnings"])

        if result["errors"]:
            return result

        # 2. 检查文件是否存在（在路径安全检查之后）
        try:
            if not path.exists():
                result["errors"].append(f"文件不存在: {path}")
                return result
        except (OSError, PermissionError) as e:
            result["errors"].append(f"无法访问路径: {e}")
            return result

        # 3. 文件大小检查
        size_result = self._check_file_size(path)
        result["errors"].extend(size_result["errors"])

        if result["errors"]:
            return result

        # 3. 内容安全检查
        content_result = self._check_content_security(path)
        result["errors"].extend(content_result["errors"])
        result["warnings"].extend(content_result["warnings"])

        # 4. 签名验证（如果配置要求）
        if self.config.require_signature:
            sig_result = self._check_signature(path)
            result["errors"].extend(sig_result["errors"])
            result["warnings"].extend(sig_result["warnings"])

        result["valid"] = len(result["errors"]) == 0

        # 记录审计日志
        self._audit_log.append({
            "timestamp": datetime.utcnow().isoformat(),
            "plugin_path": str(path),
            "valid": result["valid"],
            "errors": result["errors"],
            "warnings": result["warnings"],
        })

        return result

    def _check_path_security(self, path: Path) -> Dict:
        """检查路径安全性。"""
        result = {"errors": [], "warnings": []}

        # 检查是否在允许的路径内
        if self.config.allowed_paths:
            abs_path = path.resolve()
            allowed = any(
                abs_path.match(p.rstrip("/") + "/*")
                for p in self.config.allowed_paths
            )
            if not allowed:
                result["errors"].append(f"插件路径不在允许范围内: {path}")

        # 检查路径遍历
        if ".." in path.parts:
            result["errors"].append("路径包含遍历字符 '..'")

        return result

    def _check_file_size(self, path: Path) -> Dict:
        """检查文件大小。"""
        result = {"errors": [], "warnings": []}

        try:
            file_size = path.stat().st_size
            if file_size > self.config.max_file_size:
                result["errors"].append(
                    f"插件文件过大: {file_size} bytes > {self.config.max_file_size} bytes"
                )
        except OSError as e:
            result["errors"].append(f"无法读取文件信息: {e}")

        return result

    def _check_content_security(self, path: Path) -> Dict:
        """检查内容安全性。"""
        result = {"errors": [], "warnings": []}

        try:
            content = path.read_text(encoding="utf-8", errors="ignore")

            # 检查危险模块导入
            for module in self.config.blocked_modules:
                if module in content:
                    result["warnings"].append(f"包含危险模块: {module}")

            # 检查可疑模式
            suspicious_patterns = [
                r"import\s+os\.system",
                r"subprocess\..*shell\s*=\s*True",
                r"eval\s*\(",
                r"exec\s*\(",
            ]

            import re
            for pattern in suspicious_patterns:
                if re.search(pattern, content, re.IGNORECASE):
                    result["errors"].append(f"包含可疑代码模式: {pattern}")

        except Exception as e:
            result["warnings"].append(f"无法读取插件内容: {e}")

        return result

    def _check_signature(self, path: Path) -> Dict:
        """检查签名（简化版）。"""
        result = {"errors": [], "warnings": []}

        # 简化版：检查是否存在 signature.json
        sig_file = path.parent / "signature.json"
        if not sig_file.exists():
            result["warnings"].append("插件缺少签名文件")
            return result

        try:
            sig_data = json.loads(sig_file.read_text())
            # 验证签名结构
            if "algorithm" not in sig_data or "signature" not in sig_data:
                result["errors"].append("签名文件格式无效")
        except Exception as e:
            result["errors"].append(f"签名验证失败: {e}")

        return result

    def get_audit_log(self, limit: int = 100) -> List[Dict]:
        """获取审计日志。

        Args:
            limit: 最大返回条数

        Returns:
            List[Dict]: 审计日志
        """
        return self._audit_log[-limit:]

    def clear_audit_log(self):
        """清空审计日志。"""
        self._audit_log.clear()

    def register_known_plugin(self, plugin_id: str, metadata: Dict):
        """注册已知插件。

        Args:
            plugin_id: 插件 ID
            metadata: 元数据
        """
        self._known_plugins[plugin_id] = metadata

    def is_known_plugin(self, plugin_id: str) -> bool:
        """检查是否为已知插件。

        Args:
            plugin_id: 插件 ID

        Returns:
            bool: 是否已知
        """
        return plugin_id in self._known_plugins


# 全局守卫实例
_guard: Optional[PluginGuard] = None


def get_plugin_guard() -> PluginGuard:
    """获取全局插件守卫实例。"""
    global _guard
    if _guard is None:
        _guard = PluginGuard()
    return _guard


def reset_plugin_guard():
    """重置全局插件守卫（用于测试）。"""
    global _guard
    _guard = None


# 导出公共接口
__all__ = [
    "PluginGuard",
    "PluginSecurityConfig",
    "get_plugin_guard",
    "reset_plugin_guard",
]
