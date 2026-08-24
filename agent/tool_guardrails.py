"""工具护栏检查模块。

【作用】在执行工具调用前进行安全检查，防止恶意操作。
【为什么需要】生产版 tool_guardrails.py 核心安全模块。
【实现策略】路径安全检查 + 命令白名单 + 资源限制。
"""

import os
import re
from pathlib import Path
from typing import List, Optional, Set
from dataclasses import dataclass


@dataclass
class SafetyViolation:
    """安全违规记录。
    
    【作用】记录检测到的安全问题。
    """
    violation_type: str
    """违规类型。"""
    
    message: str
    """违规描述。"""
    
    severity: str = "medium"
    """严重程度：low/medium/high。"""
    
    def __str__(self) -> str:
        return f"[{self.severity.upper()}] {self.violation_type}: {self.message}"


class ToolGuardrails:
    """工具护栏检查器。
    
    【作用】在执行工具前验证安全性，防止恶意操作。
    【为什么这样设计】使用规则集合 + 配置项，便于扩展和定制。
    """
    
    # 危险路径模式
    DANGEROUS_PATH_PATTERNS = [
        r"^/etc/",           # 系统配置目录
        r"^/proc/",          # 进程信息
        r"^/sys/",           # 系统信息
        r"^/dev/",           # 设备文件
        r"\\.\\.\\.\\",       # 目录遍历
        r"/\\.\\.(/|$)",     # Unix 目录遍历
    ]
    
    # 危险命令白名单（反向：只有这些允许）
    ALLOWED_COMMANDS = {
        "read_file", "write_file", "edit_file",
        "list_directory", "create_directory", "delete_file",
        "run_command", "bash",
    }
    
    # 危险命令黑名单
    DANGEROUS_COMMANDS = {
        "rm -rf /", "format", "mkfs", "dd if=",
        "wget", "curl.*|.*sh", "chmod 777",
    }
    
    def __init__(self, safe_dirs: Optional[List[str]] = None):
        """初始化。
        
        Args:
            safe_dirs: 允许访问的安全目录列表。
        """
        self.safe_dirs = [Path(d).resolve() for d in (safe_dirs or ["."])]
        self.violations: List[SafetyViolation] = []
    
    def reset_violations(self):
        """重置违规记录。"""
        self.violations.clear()
    
    def is_path_safe(self, path: str) -> tuple[bool, Optional[SafetyViolation]]:
        """检查路径是否安全。
        
        Args:
            path: 文件路径。
            
        Returns:
            tuple: (是否安全, 违规记录)
        """
        # 检查绝对路径是否在安全目录内
        try:
            resolved = Path(path).resolve()
            
            # 如果是相对路径（以 . 开头或没有盘符），默认允许
            is_relative = path.startswith('.') or (len(path) > 0 and path[0] not in '/\\')
            if is_relative:
                return True, None
            
            # 检查是否在安全目录内（处理跨平台路径比较）
            safe_dir_strs = [str(d).rstrip('\\/') for d in self.safe_dirs]
            resolved_str = str(resolved).rstrip('\\/')
            in_safe_dir = any(
                resolved_str == d or resolved_str.startswith(d + '\\') or resolved_str.startswith(d + '/')
                for d in safe_dir_strs
            )
            
            if not in_safe_dir:
                violation = SafetyViolation(
                    violation_type="path_outside_safe_dir",
                    message=f"路径 {path} 不在安全目录内",
                    severity="high"
                )
                self.violations.append(violation)
                return False, violation
            
            # 检查危险模式
            for pattern in self.DANGEROUS_PATH_PATTERNS:
                if re.search(pattern, str(resolved)):
                    violation = SafetyViolation(
                        violation_type="dangerous_path",
                        message=f"路径匹配危险模式: {pattern}",
                        severity="high"
                    )
                    self.violations.append(violation)
                    return False, violation
            
            return True, None
            
        except (OSError, ValueError):
            violation = SafetyViolation(
                violation_type="invalid_path",
                message=f"无法解析路径: {path}",
                severity="medium"
            )
            self.violations.append(violation)
            return False, violation
    
    def is_command_safe(self, command: str) -> tuple[bool, Optional[SafetyViolation]]:
        """检查命令是否安全。
        
        Args:
            command: 要执行的命令。
            
        Returns:
            tuple: (是否安全, 违规记录)
        """
        # 检查黑名单
        for dangerous in self.DANGEROUS_COMMANDS:
            if re.search(dangerous, command, re.IGNORECASE):
                violation = SafetyViolation(
                    violation_type="dangerous_command",
                    message=f"命令包含危险模式: {dangerous}",
                    severity="high"
                )
                self.violations.append(violation)
                return False, violation
        
        return True, None
    
    def is_tool_safe(self, tool_name: str, args: dict) -> tuple[bool, Optional[SafetyViolation]]:
        """检查工具调用是否安全。
        
        Args:
            tool_name: 工具名称。
            args: 工具参数。
            
        Returns:
            tuple: (是否安全, 违规记录)
        """
        # 检查工具名称是否在白名单
        if tool_name not in self.ALLOWED_COMMANDS:
            violation = SafetyViolation(
                violation_type="unknown_tool",
                message=f"未知工具: {tool_name}",
                severity="medium"
            )
            self.violations.append(violation)
            return False, violation
        
        # 检查路径参数
        if "path" in args:
            return self.is_path_safe(args["path"])
        
        if "command" in args:
            return self.is_command_safe(args["command"])
        
        return True, None
    
    def get_violations(self) -> List[SafetyViolation]:
        """获取所有违规记录。
        
        Returns:
            List[SafetyViolation]: 违规列表。
        """
        return self.violations.copy()
    
    def has_violations(self) -> bool:
        """检查是否有违规。
        
        Returns:
            bool: 有违规返回 True。
        """
        return len(self.violations) > 0
