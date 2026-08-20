"""定时任务执行记录（重现版 10b：执行日志 + 历史记录）。"""

import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class JobExecution:
    """一次任务执行的记录。"""

    job_id: str                           # 关联的任务 ID
    started_at: datetime                  # 开始时间
    finished_at: Optional[datetime] = None  # 结束时间
    status: str = "running"               # running/completed/failed
    exit_code: Optional[int] = None       # 进程退出码
    output: str = ""                      # 标准输出
    error: str = ""                       # 错误信息
    metadata: Dict[str, Any] = None       # 扩展元数据

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class ExecutionLog:
    """任务执行历史记录（文件持久化）。

    为什么用 JSON 文件：简单、可 diff、可被 LLM 读取分析，
    无需数据库依赖（生产版同思路，见 06_定时任务_CRON.md）。
    """

    def __init__(self, log_file: Path):
        self._log_file = log_file
        self._executions: List[JobExecution] = []
        self._load()

    def _load(self) -> None:
        """加载历史执行记录。"""
        if not self._log_file.exists():
            return
        try:
            with self._log_file.open("r", encoding="utf-8") as f:
                data = json.load(f)
            for record in data:
                # 保持字段名不变（snake_case），datetime 字符串自动解析
                record["started_at"] = datetime.fromisoformat(record["started_at"])
                if record.get("finished_at"):
                    record["finished_at"] = datetime.fromisoformat(record["finished_at"])
                rec = JobExecution(**record)
                self._executions.append(rec)
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            logger.warning(f"Failed to load execution log: {exc}")
            self._executions = []

    def _save(self) -> None:
        """保存执行记录到文件（datetime 序列化为 ISO 字符串）。"""
        self._log_file.parent.mkdir(parents=True, exist_ok=True)

        class DateTimeEncoder(json.JSONEncoder):
            """自定义 JSON 编码器，处理 datetime 对象。"""
            def default(self, obj):
                if isinstance(obj, datetime):
                    return obj.isoformat()
                return super().default(obj)

        with self._log_file.open("w", encoding="utf-8") as f:
            json.dump([asdict(e) for e in self._executions], f,
                      cls=DateTimeEncoder, ensure_ascii=False, indent=2)

    def add_execution(self, execution: JobExecution) -> None:
        """添加一条执行记录。"""
        self._executions.append(execution)
        self._save()

    def list_executions(
        self, job_id: Optional[str] = None, limit: int = 50
    ) -> List[JobExecution]:
        """列出执行记录（可按 job_id 过滤）。"""
        records = self._executions
        if job_id:
            records = [e for e in records if e.job_id == job_id]
        return records[-limit:]  # 最近 limit 条


def get_default_log_path(base_dir: Path) -> Path:
    """返回默认执行日志路径。"""
    return base_dir / "logs" / "cron_executions.json"