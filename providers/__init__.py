"""提供商注册中心（重现版）。"""

from typing import Dict, List, Optional

from providers.base import ProviderProfile

# ============================================================
# 中文学习注释：
# 作用：register_provider / get_provider_profile / list_providers——
#   以 name 为键的注册表 + 内置提供商预注册。
# 为什么注册中心模式：引擎不硬编码「支持哪些提供商」，而是查询注册表——
#   新增提供商 = 注册一个 Profile（或插件动态注册），引擎零改动。
# 生产版扩展：三路发现（内置 + entry_points + 插件目录 _discover_providers）；
#   重现版先做「内置注册」这一路，插件路在 Commit 10 扩展。
# ============================================================

_registry: Dict[str, ProviderProfile] = {}


def register_provider(profile: ProviderProfile) -> None:
    """注册（或覆盖）一个提供商档案。"""
    _registry[profile.name] = profile


def get_provider_profile(name: str) -> Optional[ProviderProfile]:
    """按名称查提供商；不存在返回 None（传入引擎前应先校验）。"""
    return _registry.get(name)


def list_providers() -> List[ProviderProfile]:
    """按注册顺序列出全部提供商。"""
    return list(_registry.values())


def _register_builtin() -> None:
    """预注册内置提供商（写死后可被 register_provider 覆盖）。"""
    register_provider(
        ProviderProfile(
            name="openai",
            default_model="gpt-4o",
            base_url="https://api.openai.com/v1",
            requires_api_key=True,
            models=["gpt-4o", "gpt-4o-mini", "gpt-4.1"],
        )
    )
    register_provider(
        ProviderProfile(
            name="openrouter",
            default_model="anthropic/claude-sonnet-4",
            base_url="https://openrouter.ai/api/v1",
            requires_api_key=True,
            models=["anthropic/claude-sonnet-4", "openai/gpt-4o"],
        )
    )
    register_provider(
        ProviderProfile(
            name="local",
            default_model="local-model",
            base_url="http://localhost:30000/v1",
            requires_api_key=False,  # 本地端点（LM Studio / vLLM）免密钥
            models=["local-model"],
        )
    )


_register_builtin()