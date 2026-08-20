"""ACP 协议（Agent Communication Protocol）——消息格式 + 解析。

中文学习注释：
生产版 ACP 是 VS Code/Zed/JetBrains 与 Hermes ACP server 之间的通信协议，
支持工具调用、流式响应、结构化输出。重现版只实现消息格式基础。
"""

import json
import logging
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class ACPMessage:
    """一条 ACP 消息。"""

    id: str                                        # 消息 ID（请求/响应配对用）
    type: str                                      # request / response / error / notification
    payload: Dict[str, Any] = field(default_factory=dict)  # 具体内容
    result: Optional[Dict[str, Any]] = None        # 成功响应结果
    error: Optional[str] = None                    # 错误信息

    @property
    def action(self) -> Optional[str]:
        """快捷访问 payload.action。"""
        return self.payload.get("action")

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


def parse_acp_message(raw: str) -> Optional[ACPMessage]:
    """解析 JSON 字符串为 ACPMessage。"""
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        logger.warning(f"Failed to parse ACP message: {raw[:80]}")
        return None

    return ACPMessage(
        id=data.get("id", ""),
        type=data.get("type", "request"),
        payload=data.get("payload", {}),
        result=data.get("result"),
        error=data.get("error"),
    )


def build_acp_response(
    request_id: str,
    result: Optional[Dict[str, Any]] = None,
    error: Optional[str] = None,
) -> ACPMessage:
    """构建响应消息。"""
    if error:
        return ACPMessage(id=request_id, type="error", error=error)
    return ACPMessage(id=request_id, type="response", result=result or {})