"""插件系统（重现版 11a：插件发现与注册）。"""

from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

# ============================================================
# 中文学习注释：
# 作用：插件发现与注册——扫描 plugins/ 目录，加载每个插件的 register() 函数。
# 为什么插件机制：Hermes 的核心是「窄腰」，能力在边缘——
#   工具、技能、平台适配器都可以通过插件扩展，不用改核心代码（生产版同款）。
# 11a 范围：插件发现 + 注册表；11b 补插件钩子（hook）。
# ============================================================


class Plugin:
    """一个已加载的插件。"""

    def __init__(self, name: str, path: Path, register_fn: Callable[[Any], None]):
        self.name = name
        self.path = path
        self.register_fn = register_fn
        self._registered = False

    def register(self, context: Any) -> None:
        """调用插件的注册函数（传入上下文对象）。"""
        if self._registered:
            return
        self.register_fn(context)
        self._registered = True

    def __repr__(self) -> str:
        return f"Plugin({self.name}, {self.path})"


# 全局插件注册表
_plugins: Dict[str, Plugin] = {}


def discover_plugins(plugins_dir: Path) -> List[Plugin]:
    """扫描插件目录，发现所有可加载插件。

    为什么扫描 __init__.py：Python 包的入口，方便调用其 register() 函数。
    为什么宽容加载：单个插件失败不应影响整个系统。
    """
    discovered: List[Plugin] = []
    if not plugins_dir.exists():
        return discovered

    for plugin_dir in sorted(plugins_dir.iterdir()):
        if not plugin_dir.is_dir():
            continue
        init_py = plugin_dir / "__init__.py"
        if not init_py.exists():
            continue

        name = plugin_dir.name
        try:
            spec = __import__("importlib.util").util.spec_from_file_location(
                name, init_py
            )
            module = __import__("importlib.util").util.module_from_spec(spec)
            spec.loader.exec_module(module)

            if hasattr(module, "register"):
                discovered.append(Plugin(name, plugin_dir, module.register))
        except Exception as exc:
            print(f"Warning: failed to load plugin '{name}': {exc}")

    return discovered


def register_plugin(plugin: Plugin) -> None:
    """注册一个已发现的插件到全局表。"""
    _plugins[plugin.name] = plugin


def get_plugin(name: str) -> Optional[Plugin]:
    """按名取插件。"""
    return _plugins.get(name)


def list_plugins() -> List[Plugin]:
    """列出所有已注册插件。"""
    return list(_plugins.values())


def register_all_plugins(plugins_dir: Path, context: Any) -> int:
    """发现并注册所有插件，返回注册的插件数量。"""
    discovered = discover_plugins(plugins_dir)
    count = 0
    for plugin in discovered:
        register_plugin(plugin)
        plugin.register(context)
        count += 1
    return count