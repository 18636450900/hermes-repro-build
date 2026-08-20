"""Commit 11a 验收测试：插件系统发现与注册。"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock

from plugins import discover_plugins, get_plugin, list_plugins, register_all_plugins


def test_discover_plugins_empty(tmp_path):
    """空目录不报错。"""
    plugins_dir = tmp_path / "plugins"
    plugins_dir.mkdir()
    plugins = discover_plugins(plugins_dir)
    assert plugins == []


def test_discover_plugins_finds_valid_plugin(tmp_path):
    """找到有效的插件包。"""
    plugins_dir = tmp_path / "plugins"
    plugins_dir.mkdir()
    plugin_dir = plugins_dir / "test-plugin"
    plugin_dir.mkdir()
    (plugin_dir / "__init__.py").write_text(
        'def register(ctx):\n    ctx["plugin_loaded"] = True\n'
    )
    plugins = discover_plugins(plugins_dir)
    assert len(plugins) == 1
    assert plugins[0].name == "test-plugin"


def test_discover_plugins_skips_non_packages(tmp_path):
    """跳过非包目录（无 __init__.py）。"""
    plugins_dir = tmp_path / "plugins"
    plugins_dir.mkdir()
    no_init = plugins_dir / "no-init"
    no_init.mkdir()
    (no_init / "anything.py").write_text("pass")

    normal = plugins_dir / "normal"
    normal.mkdir()
    (normal / "__init__.py").write_text("def register(c): pass")

    plugins = discover_plugins(plugins_dir)
    names = [p.name for p in plugins]
    assert "normal" in names
    assert "no-init" not in names


def test_register_and_get():
    """注册后可按名查询。"""
    import plugins as reg

    plugin = MagicMock()
    plugin.name = "my-plugin"
    reg.register_plugin(plugin)

    assert reg.get_plugin("my-plugin") is plugin
    assert "my-plugin" in [p.name for p in reg.list_plugins()]


def test_register_all_counts(tmp_path):
    """register_all_plugins 返回正确数量。"""
    import plugins as reg

    # 清空
    reg._plugins.clear()

    plugins_dir = tmp_path / "plugins"
    plugins_dir.mkdir()
    p1 = plugins_dir / "plugin-a"
    p1.mkdir()
    (p1 / "__init__.py").write_text('def register(c): pass\n')
    p2 = plugins_dir / "plugin-b"
    p2.mkdir()
    (p2 / "__init__.py").write_text('def register(c): pass\n')

    context = {"loaded": []}
    count = reg.register_all_plugins(plugins_dir, context)
    assert count == 2
    assert len(reg.list_plugins()) == 2