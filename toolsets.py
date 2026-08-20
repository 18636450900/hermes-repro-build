"""工具集定义（重现版 6b）。"""

from typing import Dict, List, Set

# ============================================================
# 中文学习注释：
# 作用：把工具按场景分组（safe/web/debugging）——TOOLSETS 静态定义 +
#   resolve_toolset()（含 include 递归展开）。
# 为什么分组：所有工具 schema 全暴露给模型 = 上下文爆炸 + 选错率上升；
#   按场景暴露子集是控制「模型可见工具范围」的关键设计（生产版同思路）。
# 为什么 include 递归：工具集可引用其他工具集（如 debugging 内含 safe），
#   组合出粒度合适的场景集合。
# ============================================================

# 工具集定义：名称 → 该工具集包含的工具名（+ 可选的 include 列表）
TOOLSETS: Dict[str, Dict[str, List[str]]] = {
    "safe": {"tools": ["echo", "get_weather"]},
    "web": {"tools": ["fetch_url"], "include": ["safe"]},
    "debugging": {"tools": ["run_python"], "include": ["safe"]},
}

_include_cache: Dict[str, Set[str]] = {}


def resolve_toolset(name: str) -> List[str]:
    """解析一个工具集为完整的工具名列表（include 递归展开，带缓存）。

    为什么缓存：解析是纯函数且频繁调用（引擎每轮都要拿工具列表），
    重复计算浪费；注册表变化时（6c 动态注册）由调用方决定是否信任缓存。
    """
    if name in _include_cache:
        return sorted(_include_cache[name])

    result: Set[str] = set()
    visited: Set[str] = set()

    def _walk(toolset_name: str) -> None:
        if toolset_name in visited:
            return  # 防循环 include（A 包含 B、B 包含 A）
        visited.add(toolset_name)
        spec = TOOLSETS.get(toolset_name)
        if not spec:
            return
        result.update(spec.get("tools", []))
        for inc in spec.get("include", []):
            _walk(inc)

    _walk(name)
    _include_cache[name] = result
    return sorted(result)


def get_all_toolsets() -> List[str]:
    """全部工具集名（CLI 列表展示用）。"""
    return list(TOOLSETS.keys())