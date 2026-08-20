"""澄清提问工具（重现版 6c）。"""

from tools.registry import register

# ============================================================
# 中文学习注释：
# 作用：任务信息不足时向用户提问（多选/开放题），而不是瞎猜。
# 为什么是教学案例：它是「自注册工具」的标准写法——文件末尾一段
#   registry.register(...) 完成声明，零样板（生产版同款 clarify_tool）。
# 6c 实现为「返回提问内容」的占位语义：真实交互（暂停等待用户回答）
#   属 Commit 7 CLI/网关的接入范围。
# ============================================================

_ASK_USER_SCHEMA = {
    "type": "object",
    "properties": {
        "question": {"type": "string", "description": "要问用户的问题"},
        "choices": {
            "type": "array",
            "items": {"type": "string"},
            "description": "可选答案（多选时提供）",
        },
    },
    "required": ["question"],
}


def ask_user(arguments: dict) -> str:
    """向用户提问并返回占位结果。

    为什么返回占位而非真正等待：本步只保证工具可被注册/调用/回填，
    真正阻塞等待用户输入需要 UI 层配合（Commit 7 接入）。
    """
    question = arguments.get("question", "")
    choices = arguments.get("choices") or []
    hint = f"（选项: {' / '.join(choices)}）" if choices else ""
    return f"[需用户回答] {question}{hint}"


register(
    name="ask_user",
    toolset="safe",
    schema=_ASK_USER_SCHEMA,
    handler=ask_user,
    description="向用户提问以澄清需求（信息不足时用）",
)