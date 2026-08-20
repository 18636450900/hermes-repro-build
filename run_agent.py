"""核心引擎（重现版 5a：引擎骨架——最小可用）。"""

from typing import Any, Dict, List, Optional

from hermes_constants import DEFAULT_STATE_DB
from hermes_state import SessionDB

# ============================================================
# 中文学习注释：
# Commit 5a 范围：AIAgent 类骨架——
#   __init__（提供商→传输构造、会话绑定）+ chat() 单轮问答。
# 5b 将加入：工具调用循环（工具→执行→回填→再请求）。
# 5c 将加入：main() 命令行入口（fire）。
# 为什么先骨架：让「能问答」先通（对话的最小闭环），
#   再在稳定骨架上加循环逻辑——小步提交、每步可验证。
# ============================================================


class AIAgent:
    """AI 代理：驱动一轮「思考→回复」的最小实现（5a）。"""

    def __init__(
        self,
        provider: str = "openai",
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        max_iterations: int = 90,
        session_id: Optional[str] = None,
        db_path: str = DEFAULT_STATE_DB,
    ):
        # 1) 提供商 → 传输构造：查注册中心拿档案，缺省值从档案补齐。
        #    为什么依赖注册中心而不是硬编码：新增提供商 = 注册一个档案，
        #    引擎零改动（Commit 3 的设计兑现）。
        from providers import get_provider_profile

        profile = get_provider_profile(provider)
        if profile is None:
            raise ValueError(f"未知提供商: {provider}（可用: 见 providers.list_providers()）")
        model = model or profile.default_model
        base_url = base_url or profile.base_url
        if profile.requires_api_key and not api_key:
            raise ValueError(f"提供商 {provider} 需要 api_key（可传 api_key= 或设环境变量）")

        from agent.transports.chat_completions import ChatCompletionsTransport

        self.transport = ChatCompletionsTransport(
            model=model, api_key=api_key, base_url=base_url
        )
        self.provider = provider
        self.model = model
        self.max_iterations = max_iterations

        # 2) 会话绑定：无 session_id 则新建——所有对话写入该会话。
        #    为什么绑定会话：消息持久化是「记忆/连续对话」的地基（Commit 2）。
        self.db = SessionDB(db_path)
        self.session_id = session_id or self.db.create_session(title=f"{provider}:{model}")

    # ---- 对话 ----

    def chat(self, message: str) -> str:
        """一问一答：发消息、拿最终回复文本（5a 最小可用，无工具循环）。"""
        return self.run_conversation(message)["final_response"]

    def run_conversation(self, user_message: str) -> Dict[str, Any]:
        """单轮对话：组装消息 → 传输补全 → 回写会话 → 返回结果。

        5b 将把这里扩展成「工具调用循环」——先以最简形态打通数据流：
        历史加载 → 追加用户消息 → 调 LLM → 回写助手消息 → 记用量。
        """
        # 1) 加载历史（连续对话：每次从会话库取全量上下文）
        history = self.db.get_messages(self.session_id)
        messages: List[Dict[str, Any]] = [
            {"role": m["role"], "content": m["content"] or ""}
            for m in history
            if m["role"] in ("user", "assistant")
        ]

        # 2) 持久化用户消息（先落库再调模型——崩溃也不丢输入）
        self.db.append_message(self.session_id, "user", user_message)
        messages.append({"role": "user", "content": user_message})

        # 3) 调 LLM（5a：非流式补全）
        result = self.transport.complete(messages)
        final_text = result["text"]

        # 4) 回写助手消息 + 记录用量
        self.db.append_message(self.session_id, "assistant", final_text)
        usage = result.get("usage", {})
        self.db.add_usage(
            self.session_id,
            usage.get("input_tokens", 0),
            usage.get("output_tokens", 0),
        )

        return {"final_response": final_text, "tool_calls": result.get("tool_calls", [])}

    # ---- 会话管理 ----

    def reset_session_state(self) -> None:
        """重置会话级状态（5a：清空当前会话消息，等价 /new 效果）。

        为什么需要：实例复用时（网关切会话、/new），不清空会导致
        历史串会话——计数与消息都得归零（生产版同语义，见 03 文档）。
        """
        rows = self.db.get_messages(self.session_id)
        for m in rows:
            self.db.conn.execute(
                "DELETE FROM messages WHERE id=?", (m["id"],)
            )
        self.db.conn.commit()