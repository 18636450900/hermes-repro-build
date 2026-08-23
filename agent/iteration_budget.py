"""迭代预算控制模块。

【作用】限制 agent 的工具调用轮次，防止无限循环消耗 token。
【为什么需要】生产版 conversation_loop.py (8298行) 中核心保护机制。
