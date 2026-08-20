"""tools 包：工具系统（重现版）。

中文学习注释：
自注册工具 + 工具集分组 + 编排层。6c：import 子模块触发工具自注册——
导入即注册（模块级 register() 调用），引擎 import 本包后 registry 即就绪。
"""

# 显式 import 触发各工具文件的模块级 register()（自注册模式的关键）
from tools import clarify_tool, file_tools  # noqa: F401
from tools.registry import (  # noqa: F401
    ToolEntry,
    get_tool,
    get_tool_to_toolset_map,
    list_tools,
    register,
)