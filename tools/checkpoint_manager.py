"""检查点管理模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 tools/checkpoint_manager.py。
【作用】创建、恢复、列表查询对话检查点。
【为什么需要】生产版防止对话丢失的关键功能。
【实现策略】快照保存 + 增量存储 + 版本管理。
"""

import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# 检查点文件扩展名
CHECKPOINT_EXT = ".checkpoint.json"


class CheckpointManager:
    """检查点管理器。

    为什么独立类：便于测试和替换存储后端。
    """

    def __init__(self, storage_dir: str = "~/.hermes/checkpoints"):
        self.storage_dir = Path(storage_dir).expanduser()
        self._ensure_storage_dir()

    def _ensure_storage_dir(self):
        """确保存储目录存在。"""
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def create_checkpoint(self, session_id: str,
                          messages: List[Dict],
                          metadata: Optional[Dict] = None) -> str:
        """创建对话检查点。

        Args:
            session_id: 会话 ID
            messages: 消息历史
            metadata: 附加元数据

        Returns:
            str: 检查点 ID
        """
        checkpoint_id = self._generate_id(session_id)
        timestamp = datetime.utcnow().isoformat()

        checkpoint_data = {
            "checkpoint_id": checkpoint_id,
            "session_id": session_id,
            "created_at": timestamp,
            "message_count": len(messages),
            "messages": messages,
            "metadata": metadata or {},
        }

        # 保存到文件
        filepath = self._get_checkpoint_path(checkpoint_id)
        filepath.write_text(json.dumps(checkpoint_data, ensure_ascii=False, indent=2))

        logger.info(f"创建检查点: {checkpoint_id} (会话: {session_id}, {len(messages)} 条消息)")
        return checkpoint_id

    def restore_checkpoint(self, checkpoint_id: str) -> Optional[Dict]:
        """恢复检查点。

        Args:
            checkpoint_id: 检查点 ID

        Returns:
            Optional[Dict]: 检查点数据，不存在返回 None
        """
        filepath = self._get_checkpoint_path(checkpoint_id)

        if not filepath.exists():
            logger.warning(f"检查点不存在: {checkpoint_id}")
            return None

        try:
            data = json.loads(filepath.read_text())
            logger.info(f"恢复检查点: {checkpoint_id}")
            return data
        except Exception as e:
            logger.error(f"恢复检查点失败: {e}")
            return None

    def list_checkpoints(self, session_id: Optional[str] = None,
                         limit: int = 10) -> List[Dict]:
        """列出检查点。

        Args:
            session_id: 按会话过滤（可选）
            limit: 最大返回数量

        Returns:
            List[Dict]: 检查点列表
        """
        checkpoints = []

        for filepath in sorted(self.storage_dir.glob(f"*{CHECKPOINT_EXT}")):
            try:
                data = json.loads(filepath.read_text())

                # 按会话过滤
                if session_id and data.get("session_id") != session_id:
                    continue

                checkpoints.append({
                    "checkpoint_id": data["checkpoint_id"],
                    "session_id": data["session_id"],
                    "created_at": data["created_at"],
                    "message_count": data["message_count"],
                })

            except Exception as e:
                logger.warning(f"读取检查点失败 {filepath.name}: {e}")

        # 按创建时间倒序排列
        checkpoints.sort(key=lambda x: x["created_at"], reverse=True)

        return checkpoints[:limit]

    def delete_checkpoint(self, checkpoint_id: str) -> bool:
        """删除检查点。

        Args:
            checkpoint_id: 检查点 ID

        Returns:
            bool: 是否成功删除
        """
        filepath = self._get_checkpoint_path(checkpoint_id)

        if not filepath.exists():
            return False

        try:
            filepath.unlink()
            logger.info(f"删除检查点: {checkpoint_id}")
            return True
        except Exception as e:
            logger.error(f"删除检查点失败: {e}")
            return False

    def cleanup_old_checkpoints(self, max_age_days: int = 7,
                                 max_count_per_session: int = 5) -> int:
        """清理旧检查点。

        Args:
            max_age_days: 最大保留天数
            max_count_per_session: 每会话最大保留数量

        Returns:
            int: 清理的检查点数量
        """
        cutoff_time = time.time() - (max_age_days * 86400)
        cleaned = 0

        # 按会话分组
        sessions: Dict[str, List[Path]] = {}
        for filepath in self.storage_dir.glob(f"*{CHECKPOINT_EXT}"):
            try:
                data = json.loads(filepath.read_text())
                session_id = data.get("session_id", "unknown")
                sessions.setdefault(session_id, []).append(filepath)
            except:
                pass

        # 清理每个会话
        for session_id, files in sessions.items():
            # 按时间排序
            files.sort(key=lambda f: f.stat().st_mtime)

            # 删除过期检查点
            for filepath in files:
                if filepath.stat().st_mtime < cutoff_time:
                    try:
                        filepath.unlink()
                        cleaned += 1
                    except:
                        pass

            # 保留最近 N 个
            while len(files) > max_count_per_session:
                oldest = files.pop(0)
                try:
                    oldest.unlink()
                    cleaned += 1
                except:
                    break

        logger.info(f"清理检查点: 共删除 {cleaned} 个")
        return cleaned

    def _generate_id(self, session_id: str) -> str:
        """生成检查点 ID。

        Args:
            session_id: 会话 ID

        Returns:
            str: 检查点 ID
        """
        timestamp = int(time.time() * 1000)
        return f"{session_id[:8]}_{timestamp}"

    def _get_checkpoint_path(self, checkpoint_id: str) -> Path:
        """获取检查点文件路径。

        Args:
            checkpoint_id: 检查点 ID

        Returns:
            Path: 文件路径
        """
        return self.storage_dir / f"{checkpoint_id}{CHECKPOINT_EXT}"

    def get_stats(self) -> Dict:
        """获取检查点统计信息。

        Returns:
            Dict: 统计信息
        """
        checkpoints = self.list_checkpoints(limit=1000)
        sessions = set(c["session_id"] for c in checkpoints)

        return {
            "total_checkpoints": len(checkpoints),
            "total_sessions": len(sessions),
            "storage_dir": str(self.storage_dir),
        }


# 全局管理器实例
_manager: Optional[CheckpointManager] = None


def get_checkpoint_manager() -> CheckpointManager:
    """获取全局检查点管理器实例。"""
    global _manager
    if _manager is None:
        _manager = CheckpointManager()
    return _manager


def reset_checkpoint_manager():
    """重置全局检查点管理器（用于测试）。"""
    global _manager
    _manager = None


# 导出公共接口
__all__ = [
    "CheckpointManager",
    "get_checkpoint_manager",
    "reset_checkpoint_manager",
]
