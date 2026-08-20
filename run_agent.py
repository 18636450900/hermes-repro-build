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

        import tools  # noqa: F401  触发工具自注册（6c 起引擎持有完整工具表）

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
        # 8b: 记录最新一轮用户输入（_load_skills 触发词匹配用）
        self._last_user_message = ""

    # ---- 对话 ----

    def chat(self, message: str) -> str:
        """一问一答：发消息、拿最终回复文本（5a 最小可用，无工具循环）。"""
        return self.run_conversation(message)["final_response"]

    def run_conversation(self, user_message: str) -> Dict[str, Any]:
        """单轮对话 + 工具调用循环：思考→工具→回填→再思考，直到模型停。

        循环终止条件：模型不再返回工具调用，或达到 max_iterations 上限。
        为什么工具结果要回填：工具的执行结果（role=tool 消息）是模型
        继续推理的上下文——不回填模型就不知道工具返回了什么。
        为什么无 handler 不中断：工具未注册时给模型一个占位结果，
        让它自己决定下一步（而不是整轮对话崩溃）。
        为什么限 max_iterations：防止模型陷入无限工具循环烧钱。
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
        self._last_user_message = user_message  # 8b: 更新最新输入用于技能匹配
        messages.append({"role": "user", "content": user_message})

        # 8b: 注入匹配的技能内容到系统消息（首次进入循环前）
        skills_context = self._load_skills()
        if skills_context:
            # 检查是否已有 system 消息
            has_system = any(m["role"] == "system" for m in messages)
            if has_system:
                # 追加到现有 system 消息末尾
                for m in messages:
                    if m["role"] == "system":
                        m["content"] += f"\n\n[技能注入]\n{skills_context}"
                        break
            else:
                # 插入到 messages 开头
                messages.insert(0, {"role": "system", "content": f"[技能注入]\n{skills_context}"})

        iterations = 0
        all_tool_calls: List[Dict[str, Any]] = []

        while iterations < self.max_iterations:
            iterations += 1
            # 3) 调 LLM
            result = self.transport.complete(messages)
            final_text = result["text"]
            tool_calls = result.get("tool_calls", [])

            usage = result.get("usage", {})
            self.db.add_usage(
                self.session_id,
                usage.get("input_tokens", 0),
                usage.get("output_tokens", 0),
            )

            # 4) 有工具调用 → 执行 → 回填 → 继续循环
            if tool_calls:
                all_tool_calls.extend(tool_calls)
                # 助手消息（含工具调用声明）先落库，保证会话可重建
                self.db.append_message(self.session_id, "assistant", final_text)
                for tc in tool_calls:
                    tool_result = self._execute_tool(tc)
                    # 工具结果以 role=tool 消息回填进对话上下文
                    messages.append(
                        {
                            "role": "assistant",
                            "content": final_text,
                            "tool_calls": [
                                {
                                    "id": tc["id"],
                                    "name": tc["name"],
                                    "arguments": tc.get("arguments", {}),
                                }
                            ],
                        }
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc["id"],
                            "content": tool_result,
                        }
                    )
                    self.db.append_message(
                        self.session_id, "tool", tool_result, tool_name=tc["name"]
                    )
                continue  # 回填完毕，进入下一轮思考

            # 5) 无工具调用 → 对话结束，回写最终回复
            self.db.append_message(self.session_id, "assistant", final_text)
            return {
                "final_response": final_text,
                "tool_calls": all_tool_calls,
                "iterations": iterations,
            }

        # 达到 max_iterations 仍未结束：返回已累积的最终文本（不抛错）
        return {
            "final_response": final_text,  # noqa: F821 循环内必有赋值
            "tool_calls": all_tool_calls,
            "iterations": iterations,
            "truncated": True,
        }

    def _execute_tool(self, tool_call: Dict[str, Any]) -> str:
        """执行一个工具调用，返回字符串结果。

        优先级：① 注入的 self.tool_registry（dict，测试/临时替换用）
        ② 编排层 model_tools.dispatch（走真实注册表，6c 起默认路径）。
        为什么保留注入优先：测试可注入假执行器验证循环逻辑，
        生产路径则完全走注册表——两全。
        """
        name = tool_call.get("name", "")
        injected = getattr(self, "tool_registry", None)
        if isinstance(injected, dict) and name in injected:
            try:
                result = injected[name](tool_call.get("arguments", {}))
                return result if isinstance(result, str) else str(result)
            except Exception as exc:  # 工具异常回填错误而非中断对话
                return f"工具 <{name}> 执行失败: {exc}"

        # 默认路径：真实注册表（tools 包已在 __init__ 触发自注册）
        from model_tools import dispatch

        return dispatch(name, tool_call.get("arguments", {}))

    # ---- 会话管理 ----

    def _load_skills(self) -> str:
        """加载并拼接当前会话可用的技能内容（注入到对话上下文）。

        为什么按对话文本匹配而非硬编码：技能是通用知识，
        只在用户输入「命中触发词」时才注入，避免上下文被无关内容稀释。
        8b 实现「触发词粗匹配」；生产版会做 embedding 向量化召回（见 09_技能系统_SKILLS.md）。
        """
        from pathlib import Path

        from skill_loader import SkillIndex, load_skills

        skills_dir = Path(__file__).parent / "skills"
        idx = SkillIndex(load_skills(skills_dir))
        if not self._last_user_message:
            return ""
        hits = idx.match(self._last_user_message)
        if not hits:
            return ""
        sections = []
        for s in hits:
            sections.append(f"# 激活技能: {s.name}\n{s.description}\n---\n{s.body}\n")
        return "\n".join(sections)

    def switch_model(self, new_model: str, new_provider: Optional[str] = None) -> None:
        """运行中切换模型（/model 命令）。

        为什么能「不重启切换」：只重建传输实例（transport），
        会话/工具注册全部保留——生产版同语义（见 03 文档 switch_model）。
        7b 简化：沿用当前 api_key；仅支持 OpenAI 兼容传输。
        """
        from providers import get_provider_profile

        provider = new_provider or self.provider
        profile = get_provider_profile(provider)
        if profile is None:
            raise ValueError(f"未知提供商: {provider}")
        if profile.requires_api_key and not self.transport.api_key:
            raise ValueError(f"提供商 {provider} 需要 api_key")

        from agent.transports.chat_completions import ChatCompletionsTransport

        self.transport = ChatCompletionsTransport(
            model=new_model or profile.default_model,
            api_key=self.transport.api_key,
            base_url=profile.base_url,
        )
        self.provider = provider
        self.model = new_model or profile.default_model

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


def main(
    query: str = None,
    model: str = "",
    provider: str = "openai",
    api_key: str = None,
    base_url: str = "",
    max_turns: int = 10,
    list_tools: bool = False,
    verbose: bool = False,
):
    """命令行入口（fire 包装）：`python run_agent.py --query "你好" --provider local`。

    为什么用 fire 而非 argparse：fire 把函数签名自动转成 CLI 标志
    （--query/--model/...），省去手写解析代码（生产版同款，见 02 指南）。
    为什么 max_turns 默认 10 而引擎 max_iterations 默认 90：CLI 单跑
    更保守——交互会话才需要长循环，命令行一次问答不该烧太多 token。
    """
    import logging

    if verbose:
        logging.basicConfig(level=logging.DEBUG)

    if list_tools:
        # 6c：真实工具清单（tools 包自注册后 registry 即就绪）。
        # 为什么在构造 AIAgent 之前：列出工具不需要模型/密钥，
        # 提前返回避免无 key 环境误报（真实踩坑）。
        import tools  # noqa: F401 触发自注册
        from tools.registry import list_tools as _list

        for t in _list():
            print(f"  {t.name:<16} [{t.toolset}] {t.description}")
        return

    agent = AIAgent(
        provider=provider,
        model=model or None,
        api_key=api_key,
        base_url=base_url or None,
        max_iterations=max_turns,
    )

    if not query:
        print("用法: python run_agent.py --query \"你的问题\" --provider openai")
        return

    result = agent.run_conversation(query)
    print(f"\n💬 {result['final_response']}")
    if result.get("tool_calls"):
        print(f"🔧 本轮调用工具: {', '.join(t['name'] for t in result['tool_calls'])}")
    if result.get("truncated"):
        print("⚠️ 达到最大轮数被截断")


if __name__ == "__main__":
    import fire

    fire.Fire(main)