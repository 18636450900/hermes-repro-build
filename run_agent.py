"""核心引擎（重现版 5a：引擎骨架——最小可用）。

中文学习注释：
生产版 run_agent.py ~3000行，实现：
- AIAgent 类：驱动对话循环
- run_conversation()：工具调用循环
- chat()：快捷单轮问答
- switch_model()：运行时切换模型
- main()：CLI 入口（fire 包装）

repro 版简化为：~315行，核心逻辑完整。

【为什么分层设计】——引擎 vs 传输 vs 工具：
- 引擎（run_agent.py）：业务逻辑，知道「要做什么」
- 传输（agent/transports/）：协议细节，知道「怎么通信」
- 工具（tools/）：能力扩展，知道「能做什么」
这种分层让每层可以独立演进，互不影响
"""

from typing import Any, Dict, List, Optional

from hermes_constants import DEFAULT_STATE_DB
from hermes_state import SessionDB

class AIAgent:
    """AI 代理：驱动一轮「思考→回复」的最小实现（5a）。

    【核心职责】：
    1. 管理对话上下文（消息历史）
    2. 协调工具调用（发现→执行→回填）
    3. 持久化会话（SQLite 存储）
    4. 统计用量（token 计数）

    【状态机】：
    IDLE → RUNNING → IDLE（单轮）
    IDLE → RUNNING → TOOLS → RUNNING → IDLE（多工具）
    """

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
        """初始化 AIAgent。

        【参数优先级】：
        1. 构造函数参数（显式传入）
        2. 提供商档案（从注册中心读取）
        3. 环境变量（兜底）

        【为什么先查注册中心】——解耦设计：
        - 引擎不硬编码任何提供商信息
        - 新增提供商 = 注册中心加一条档案
        - 引擎代码零改动（符合开闭原则）
        """
        # 1) 提供商 → 传输构造：查注册中心拿档案，缺省值从档案补齐。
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
        self.db = SessionDB(db_path)
        self.session_id = session_id or self.db.create_session(title=f"{provider}:{model}")
        self._last_user_message = ""

    def chat(self, message: str) -> str:
        """一问一答：发消息、拿最终回复文本（5a 最小可用，无工具循环）。

        【chat() vs run_conversation()】：
        - chat(): 快捷方法，返回文本字符串
        - run_conversation(): 完整方法，返回 dict（含工具调用信息）
        生产版两者都保留，repro 版简化为只调 run_conversation
        """
        return self.run_conversation(message)["final_response"]

    def run_conversation(self, user_message: str) -> Dict[str, Any]:
        """单轮对话 + 工具调用循环：思考→工具→回填→再思考，直到模型停。

        【循环逻辑详解】：
        1. 加载历史消息（连续对话）
        2. 追加用户消息
        3. 调 LLM 获取响应
        4. 如果有工具调用：
           a. 执行工具
           b. 将工具结果作为新消息加入上下文
           c. 回到步骤 3（继续调 LLM）
        5. 如果没有工具调用，结束循环

        【为什么先落库用户消息】——崩溃恢复：
        - 如果调 LLM 时崩溃，用户输入已经持久化
        - 下次启动可 resume，不丢对话
        - 这是「会话持久化」设计的基本原则

        【max_iterations 安全阀】：
        - 默认 90 次迭代（工具调用轮数）
        - 防止模型陷入无限循环烧钱
        - 达到上限返回已累积的结果（不抛错）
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
        self._last_user_message = user_message
        messages.append({"role": "user", "content": user_message})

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
                    messages.append({
                        "role": "assistant",
                        "content": final_text,
                        "tool_calls": [{"id": tc["id"], "name": tc["name"], "arguments": tc.get("arguments", {})}]
                    })
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": tool_result,
                    })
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
            "final_response": final_text,
            "tool_calls": all_tool_calls,
            "iterations": iterations,
            "truncated": True,
        }

    def _execute_tool(self, tool_call: Dict[str, Any]) -> str:
        """执行一个工具调用，返回字符串结果。

        【优先级】：
        1. 注入的 self.tool_registry（测试/临时替换用）
        2. 编排层 model_tools.dispatch（走真实注册表）

        【为什么保留注入优先】——测试友好：
        - 测试时可注入假 handler 验证循环逻辑
        - 生产路径完全走注册表
        - 两全其美
        """
        name = tool_call.get("name", "")
        injected = getattr(self, "tool_registry", None)
        if isinstance(injected, dict) and name in injected:
            try:
                result = injected[name](tool_call.get("arguments", {}))
                return result if isinstance(result, str) else str(result)
            except Exception as exc:
                return f"工具 <{name}> 执行失败: {exc}"

        from model_tools import dispatch
        return dispatch(name, tool_call.get("arguments", {}))

    def switch_model(self, new_model: str, new_provider: Optional[str] = None) -> None:
        """运行中切换模型（/model 命令）。

        【为什么能「不重启切换」】——只重建传输实例：
        - transport 是独立的 HTTP 客户端
        - 重建 transport 不影响会话/工具注册
        - 生产版同语义（见 03_核心运行时_AGENT.md）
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
        """重置会话级状态（/new 命令）。

        【为什么需要清空消息】——不同会话不应共享上下文：
        - 实例复用时（网关切会话、/new），不清空会导致历史串会话
        - 生产版同语义（见 03_核心运行时_AGENT.md）
        """
        rows = self.db.get_messages(self.session_id)
        for m in rows:
            self.db.conn.execute("DELETE FROM messages WHERE id=?", (m["id"],))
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

    【为什么用 fire 而非 argparse】——约定优于配置：
    - fire 把函数签名自动转成 CLI 标志
    - 省去手写解析代码
    - 生产版同款（见 02_复现指南.md）

    【max_turns 默认 10】——安全考虑：
    - CLI 单跑更保守
    - 交互会话才需要长循环
    - 命令行一次问答不该烧太多 token
    """
    import logging

    if verbose:
        logging.basicConfig(level=logging.DEBUG)

    if list_tools:
        # 6c：真实工具清单（tools 包自注册后 registry 即就绪）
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
