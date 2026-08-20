"""交互式 CLI（重现版 7b：prompt_toolkit 会话）。"""

from typing import Optional

from prompt_toolkit import prompt
from prompt_toolkit.history import InMemoryHistory

from hermes_constants import VERSION

# ============================================================
# 中文学习注释：
# 作用：hermes chat 的交互版——多轮对话 + slash 命令（/model /new /help /quit）。
# 为什么 prompt_toolkit：多行编辑/历史/补全开箱即用（生产版同款，见 04 文档）。
# 为什么每次输入都新建 AIAgent：重现版以「会话即进程」简化——AIAgent
#   绑定会话库，多轮历史靠 SessionDB 自动加载（run_conversation 加载历史）。
# ============================================================


def _print_help() -> None:
    print(
        "可用命令:\n"
        "  /model <provider:<model>>  切换模型（示例: /model openrouter:gpt-4o）\n"
        "  /model --list              列出提供商\n"
        "  /skills --list             列出所有技能\n"
        "  /skills --show <name>      显示指定技能内容\n"
        "  /new                       清空当前会话\n"
        "  /help                      显示本帮助\n"
        "  /quit                      退出\n"
        "  直接输入文字即可对话"
    )


def run_interactive(
    provider: str = "openai",
    model: str = "",
    api_key: Optional[str] = None,
) -> int:
    """交互循环：读输入 → 处理 slash 命令 → 调引擎 → 打印回复。

    为什么 slash 命令在 CLI 层处理而非引擎：命令是「用户界面的意图」，
    引擎只关心对话；切换模型/清会话是 UI 对引擎的调用（switch_model/
    reset_session_state），职责分层清晰。
    """
    from run_agent import AIAgent

    print(f"🤖 Hermes {VERSION}（provider={provider}，输入 /help 看命令）")

    current = AIAgent(provider=provider, model=model or None, api_key=api_key)
    history = InMemoryHistory()

    while True:
        try:
            line = prompt("你> ", history=history)
        except (EOFError, KeyboardInterrupt):
            print("\n👋 再见")
            return 0

        text = (line or "").strip()
        if not text:
            continue

        if text == "/quit":
            print("👋 再见")
            return 0
        if text == "/help":
            _print_help()
            continue
        if text == "/new":
            current.reset_session_state()
            print("🆕 已开启新会话")
            continue
        if text == "/model --list":
            from providers import list_providers

            for p in list_providers():
                print(f"  {p.describe()}")
            continue
        if text.startswith("/model"):
            # /model <provider[:model]> —— 7b 简化版：仅切换提供商档案
            spec = text.split(" ", 1)[1].strip() if " " in text else ""
            if not spec or ":" not in spec:
                print("用法: /model <provider>:<model>（如 /model openrouter:gpt-4o）")
                continue
            new_provider, new_model = spec.split(":", 1)
            current.switch_model(new_model, new_provider)
            print(f"✅ 已切换: {new_provider}:{new_model}")
            continue
        if text == "/skills --list":
            # 8c: 列出所有技能
            from skill_loader import SkillIndex, load_skills
            from pathlib import Path
            skills_dir = Path("skills")
            idx = SkillIndex(load_skills(skills_dir))
            print(f"\n{'名称':<20} {'描述'}")
            for s in idx.list():
                print(f"  {s.name:<20} {s.description}")
            print()
            continue
        if text.startswith("/skills --show"):
            # 8c: 显示指定技能
            from skill_loader import SkillIndex, load_skills
            from pathlib import Path
            skill_name = text.replace("/skills --show", "").strip()
            skills_dir = Path("skills")
            idx = SkillIndex(load_skills(skills_dir))
            skill = idx.get(skill_name)
            if skill is None:
                print(f"技能不存在: {skill_name}")
            else:
                print(f"\n# {skill.name}")
                print(f"描述: {skill.description}")
                print(f"触发: {skill.trigger}")
                print("\n" + skill.body + "\n")
            continue
        if text.startswith("/"):
            print(f"未知命令: {text}（/help 查看）")
            continue

        # 普通对话
        result = current.run_conversation(text)
        print(f"\n🤖 {result['final_response']}\n")
        if result.get("tool_calls"):
            names = ", ".join(t["name"] for t in result["tool_calls"])
            print(f"🔧 调用工具: {names}\n")