"""Commit 3 验收测试：提供商注册中心。"""

from providers import get_provider_profile, list_providers, register_provider
from providers.base import ProviderProfile


def test_builtin_providers_registered():
    """内置三个提供商预注册成功。"""
    names = {p.name for p in list_providers()}
    assert {"openai", "openrouter", "local"} <= names


def test_get_profile():
    p = get_provider_profile("openai")
    assert p is not None
    assert p.default_model.startswith("gpt")
    assert p.requires_api_key is True
    assert p.base_url.startswith("https://api.openai.com")


def test_local_provider_no_key():
    p = get_provider_profile("local")
    assert p is not None
    assert p.requires_api_key is False  # 本地端点免密钥


def test_register_overrides_and_adds():
    """注册新提供商；同名注册应覆盖旧档案。"""
    register_provider(
        ProviderProfile(name="my-vendor", default_model="m1", base_url="https://x/v1")
    )
    assert get_provider_profile("my-vendor").default_model == "m1"

    register_provider(
        ProviderProfile(name="my-vendor", default_model="m2", base_url="https://x/v1")
    )
    assert get_provider_profile("my-vendor").default_model == "m2"  # 覆盖生效


def test_missing_provider_returns_none():
    assert get_provider_profile("不存在的提供商") is None


def test_describe_human_readable():
    p = get_provider_profile("openai")
    text = p.describe()
    assert "openai" in text and "gpt-4o" in text