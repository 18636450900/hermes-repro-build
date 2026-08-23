"""技能使用账本模块（复现版补充）。

⚠️ [REPRO-ADDED] 此文件为复现版补充，生产版为 tools/skill_ledger.py。
【作用】追踪每个技能的使用次数、耗时、效果评分。
【为什么需要】生产版技能分析功能。
【实现策略】使用记录 + 统计分析 + 质量评分。
"""

import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# 技能使用记录
@dataclass
class SkillUsageRecord:
    """技能使用记录。"""
    skill_name: str
    used_at: float
    duration_seconds: float
    success: bool
    tool_calls: int = 0
    feedback_score: Optional[float] = None  # 1-5 分
    notes: str = ""

    def to_dict(self) -> Dict:
        return {
            "skill_name": self.skill_name,
            "used_at": self.used_at,
            "datetime": datetime.fromtimestamp(self.used_at).isoformat(),
            "duration_seconds": self.duration_seconds,
            "success": self.success,
            "tool_calls": self.tool_calls,
            "feedback_score": self.feedback_score,
            "notes": self.notes,
        }


class SkillLedger:
    """技能使用账本。

    为什么独立类：便于测试和持久化存储。
    """

    def __init__(self, storage_path: Optional[str] = None):
        self.storage_path = Path(storage_path or "~/.hermes/skill_ledger.json").expanduser()
        self._records: Dict[str, List[SkillUsageRecord]] = {}
        self._load()

    def _load(self):
        """加载历史记录。"""
        if not self.storage_path.exists():
            return

        try:
            data = json.loads(self.storage_path.read_text())
            for skill_name, records in data.items():
                self._records[skill_name] = [
                    SkillUsageRecord(**r) for r in records
                ]
        except Exception as e:
            logger.warning(f"加载技能账本失败: {e}")

    def _save(self):
        """保存历史记录。"""
        try:
            data = {
                name: [r.to_dict() for r in records]
                for name, records in self._records.items()
            }
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)
            self.storage_path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        except Exception as e:
            logger.error(f"保存技能账本失败: {e}")

    def record_usage(self, skill_name: str, duration: float, success: bool,
                     tool_calls: int = 0, feedback_score: Optional[float] = None,
                     notes: str = ""):
        """记录技能使用情况。

        Args:
            skill_name: 技能名称
            duration: 使用时长（秒）
            success: 是否成功
            tool_calls: 工具调用次数
            feedback_score: 用户反馈评分（1-5）
            notes: 备注
        """
        record = SkillUsageRecord(
            skill_name=skill_name,
            used_at=time.time(),
            duration_seconds=duration,
            success=success,
            tool_calls=tool_calls,
            feedback_score=feedback_score,
            notes=notes,
        )

        self._records.setdefault(skill_name, []).append(record)
        self._save()

        logger.debug(f"记录技能使用: {skill_name}, 时长={duration:.1f}s, 成功={success}")

    def get_skill_stats(self, skill_name: str) -> Dict:
        """获取技能统计。

        Args:
            skill_name: 技能名称

        Returns:
            Dict: 统计信息
        """
        records = self._records.get(skill_name, [])

        if not records:
            return {
                "skill_name": skill_name,
                "usage_count": 0,
                "success_rate": 0.0,
                "avg_duration": 0.0,
                "avg_feedback": 0.0,
                "last_used": None,
            }

        total = len(records)
        success_count = sum(1 for r in records if r.success)
        durations = [r.duration_seconds for r in records]
        feedbacks = [r.feedback_score for r in records if r.feedback_score is not None]

        return {
            "skill_name": skill_name,
            "usage_count": total,
            "success_rate": success_count / total,
            "avg_duration": sum(durations) / total,
            "max_duration": max(durations),
            "min_duration": min(durations),
            "avg_feedback": sum(feedbacks) / len(feedbacks) if feedbacks else 0.0,
            "last_used": records[-1].used_at,
            "recent_records": [r.to_dict() for r in records[-5:]],
        }

    def list_all_skills(self) -> List[str]:
        """列出所有技能。

        Returns:
            List[str]: 技能名称列表
        """
        return list(self._records.keys())

    def get_top_skills(self, limit: int = 10,
                       by: str = "usage_count") -> List[Dict]:
        """获取使用最多的技能。

        Args:
            limit: 最大数量
            by: 排序依据（usage_count/success_rate/avg_duration）

        Returns:
            List[Dict]: 技能列表
        """
        skills = []
        for skill_name in self._records.keys():
            stats = self.get_skill_stats(skill_name)
            skills.append(stats)

        # 排序
        if by == "usage_count":
            skills.sort(key=lambda x: x["usage_count"], reverse=True)
        elif by == "success_rate":
            skills.sort(key=lambda x: x["success_rate"], reverse=True)
        elif by == "avg_duration":
            skills.sort(key=lambda x: x["avg_duration"])

        return skills[:limit]

    def cleanup_old_records(self, max_age_days: int = 30) -> int:
        """清理旧记录。

        Args:
            max_age_days: 最大保留天数

        Returns:
            int: 清理的记录数
        """
        cutoff_time = time.time() - (max_age_days * 86400)
        cleaned = 0

        for skill_name in list(self._records.keys()):
            original_count = len(self._records[skill_name])
            self._records[skill_name] = [
                r for r in self._records[skill_name]
                if r.used_at >= cutoff_time
            ]
            cleaned += original_count - len(self._records[skill_name])

            # 删除空记录
            if not self._records[skill_name]:
                del self._records[skill_name]

        self._save()
        return cleaned

    def get_total_stats(self) -> Dict:
        """获取总体统计。

        Returns:
            Dict: 总体统计信息
        """
        total_records = sum(len(r) for r in self._records.values())
        total_success = sum(
            sum(1 for r in records if r.success)
            for records in self._records.values()
        )

        return {
            "total_skills": len(self._records),
            "total_usages": total_records,
            "overall_success_rate": total_success / total_records if total_records else 0.0,
        }


# 全局账本实例
_ledger: Optional[SkillLedger] = None


def get_skill_ledger() -> SkillLedger:
    """获取全局技能账本实例。"""
    global _ledger
    if _ledger is None:
        _ledger = SkillLedger()
    return _ledger


def reset_skill_ledger():
    """重置全局技能账本（用于测试）。"""
    global _ledger
    _ledger = None


# 导出公共接口
__all__ = [
    "SkillLedger",
    "SkillUsageRecord",
    "get_skill_ledger",
    "reset_skill_ledger",
]
