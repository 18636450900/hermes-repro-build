"""`hermes` 命令入口（重现版 7a：命令树骨架）。"""

import argparse
import sys
from typing import List, Optional

from hermes_constants import VERSION

# ============================================================
# 中文学习注释：
# 作用：hermes 命令的命令树——version/model/config/chat 四个子命令。
# 为什么 argparse 而非 fire：CLI 是多子命令结构（一层命令树），
#   argparse 的 subparsers 语义更清晰；引擎单入口才用 fire（run_agent）。
# 7a 范围：命令树 + 各子命令最小实现；7b 补交互式对话（cli.py）。
# ============================================================


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hermes", description="重现版 Hermes Agent")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("version", help="显示版本")
    sub.add_parser("list-tools", help="列出已注册工具")

    p_model = sub.add_parser("model", help="查看/选择模型提供商")
    p_model.add_argument("--list", action="store_true", help="列出全部提供商")
    p_model.add_argument("name", nargs="?", help="提供商名称（切换用，7a 仅展示）")

    p_config = sub.add_parser("config", help="查看配置")
    p_config.add_argument("--show", action="store_true", help="打印当前配置")

    p_chat = sub.add_parser("chat", help="发起对话（一次性问答）")
    p_chat.add_argument("query", help="问题内容")
    p_chat.add_argument("--provider", default="openai", help="模型提供商")
    p_chat.add_argument("--model", default="", help="模型名")
    p_chat.add_argument("--api-key", default=None, help="API 密钥")

    p_skills = sub.add_parser("skills", help="技能管理")
    p_skills.add_argument("--list", action="store_true", help="列出全部技能")
    p_skills.add_argument("--show", metavar="NAME", help="显示指定技能内容")
    return parser


def cmd_version(args: argparse.Namespace) -> int:
    print(f"hermes {VERSION}")
    return 0


def cmd_list_tools(args: argparse.Namespace) -> int:
    import tools  # noqa: F401 触发自注册
    from tools.registry import list_tools

    for t in list_tools():
        print(f"  {t.name:<16} [{t.toolset}] {t.description}")
    return 0


def cmd_model(args: argparse.Namespace) -> int:
    from providers import list_providers

    if args.list:
        for p in list_providers():
            print(f"  {p.describe()}")
        return 0
    print("用法: hermes model --list  （切换模型将在后续版本支持）")
    return 0


def cmd_config(args: argparse.Namespace) -> int:
    from hermes_constants import DEFAULT_STATE_DB

    print(f"  state_db: {DEFAULT_STATE_DB}")
    return 0


def cmd_chat(args: argparse.Namespace) -> int:
    """一次性问答（7a 简化版：不保留会话，7b 补交互）。

    为什么 7a 先做一次性：先打通「hermes chat 能出结果」，
    交互式多轮（/model /new）在 7b 的 cli.py 里做。
    """
    from run_agent import AIAgent

    agent = AIAgent(
        provider=args.provider,
        model=args.model or None,
        api_key=args.api_key,
    )
    result = agent.run_conversation(args.query)
    print(f"💬 {result['final_response']}")
    if result.get("tool_calls"):
        print(f"🔧 调用工具: {', '.join(t['name'] for t in result['tool_calls'])}")
    return 0


def cmd_skills(args: argparse.Namespace) -> int:
    """技能管理：--list 全部；--show 单技能内容（8b）。"""
    from pathlib import Path

    from skill_loader import SkillIndex, load_skills

    skills_dir = Path(__file__).resolve().parent.parent / "skills"
    idx = SkillIndex(load_skills(skills_dir))

    if args.show:
        skill = idx.get(args.show)
        if skill is None:
            print(f"技能不存在: {args.show}")
            return 1
        print(f"# {skill.name}\n描述: {skill.description}\n触发: {skill.trigger}\n")
        print(skill.body)
        return 0

    # 默认/--list：表格输出
    print(f"{'名称':<20} {'描述'}")
    for s in idx.list():
        print(f"  {s.name:<20} {s.description}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    """命令入口。返回进程退出码（0 成功）。"""
    parser = build_parser()
    args = parser.parse_args(argv)

    handlers = {
        "version": cmd_version,
        "list-tools": cmd_list_tools,
        "model": cmd_model,
        "config": cmd_config,
        "chat": cmd_chat,
    }
    handler = handlers.get(args.command)
    if handler is None:
        parser.print_help()
        return 2
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())