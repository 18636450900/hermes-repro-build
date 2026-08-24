# Git 消息规范化 - 最终方案

> 经过多次尝试，自动化方案因 Windows git 路径问题失败。以下是手动操作指南。

---

## 一、当前状态

| 项目 | 状态 |
|------|------|
| **分支** | main |
| **Commits** | 56 |
| **测试** | 358 通过 ✅ |
| **备份** | backup/original-56commits, backup/final-save-v2 |
| **工作区** | 干净 |

---

## 二、自动化尝试记录

| 方案 | 问题 | 结果 |
|------|------|------|
| filter-branch | Windows MSYS 路径转换问题 | ❌ 失败 |
| git rebase -i | 需要交互式操作 | ❌ 无法自动化 |
| 软重置重建 | Python 导入路径冲突 | ❌ 失败 |
| GIT_EDITOR 脚本 | 路径解析错误 | ❌ 失败 |

---

## 三、手动 Rebase 步骤

### 步骤 1：备份
```bash
cd H:/ai_project/hermes-repro-build
git branch manual-rebase-target
```

### 步骤 2：启动交互式 Rebase
```bash
git rebase -i 68a521a~1
```

### 步骤 3：修改序列
将所有 `pick` 改为 `reword`（或 `r`）：
```
reword 68a521a Commit 1: 项目骨架...
reword 5fdc91d feat: 状态层...
reword 2221520 feat: 提供商注册层...
...
```

### 步骤 4：逐个编辑消息
按照消息映射表编辑每个 commit 的消息。

---

## 四、消息映射表

| # | 旧消息片段 | 新消息 |
|---|-----------|--------|
| 1 | Commit 1: 项目骨架 | `feat: 项目骨架——pyproject.toml + 日志/时间/常量模块` |
| 2 | Commit 2: 状态层 | `feat: 状态层——SQLite 会话库（含中文注释）` |
| 3 | Commit 3: 提供商注册层 | `feat: 提供商注册层——ProviderProfile + 注册中心` |
| 4 | Commit 4: 传输层 | `feat: 传输层——ProviderTransport ABC` |
| 5 | Commit 5: 引擎骨架 | `feat: 引擎骨架——AIAgent 最小可用` |
| 6 | Commit 6: 引擎工具循环 | `feat: 引擎工具循环——工具执行→回填→再请求` |
| 7 | Commit 7: 命令行入口 | `feat: 引擎命令行入口——main() fire 包装` |
| 8 | Commit 8: 工具注册中心 | `feat: 工具注册中心——registry.register` |
| 9 | Commit 9: 工具集分组 | `feat: 工具集分组 + 编排层` |
| 10 | Commit 10: 首批工具 | `feat: 首批真实工具——终端/文件/搜索` |
| 11 | Commit 11: CLI 命令树 | `feat: CLI 命令树——hermes version/model/config` |
| 12 | Commit 12: 交互式 CLI | `feat: 交互式 CLI——prompt_toolkit 会话` |
| 13 | Commit 13: Slash 命令 | `feat: Slash 命令系统——/help /quit/clear` |
| 14 | Commit 14: 技能系统 | `feat: 技能系统——SKILL.md 格式 + 加载器` |
| 15 | Commit 15: 技能命中 | `feat: 技能命中注入——_load_skills()` |
| 16 | Commit 16: 技能 Slash | `feat: 技能 Slash 命令——/skills --list/--show` |
| 17 | Commit 17: 网关基础 | `feat: 网关基础架构——平台适配器 ABC` |
| 18 | Commit 18: Telegram | `feat: Telegram 适配器——mock 模式支持` |
| 19 | Commit 19: Discord | `feat: Discord 适配器` |
| 20 | Commit 20: 网关 runner | `feat: 网关 runner——多平台协调 + 会话路由` |
| 21 | Commit 21: 消息处理 | `feat: 网关消息处理——process_message()` |
| 22 | Commit 22: 定时任务 | `feat: 定时任务调度器——CronJob + CronScheduler` |
| 23 | Commit 23: cron CLI | `feat: 定时任务 CLI——hermes cron 子命令` |
| 24 | Commit 24: cron 配置 | `feat: 定时任务配置——config.yaml cron section` |
| 25 | Commit 25: 插件框架 | `feat: 插件框架——插件发现与注册机制` |
| 26 | Commit 26: 插件发现 | `feat: 插件发现与注册——discover_plugins()` |
| 27 | Commit 27: 插件钩子 | `feat: 插件钩子系统——hook 注册与触发` |
| 28 | Commit 28: TUI 基础 | `feat: TUI 基础——Ink 组件架构` |
| 29 | Commit 29: TUI 组件 | `feat: TUI 状态展示——transcript + composer` |
| 30 | Commit 30: TUI 对话 | `feat: TUI 对话流——simple conversation loop` |
| 31 | Commit 31: Web API | `feat: Web 仪表盘 REST API——基础实现` |
| 32 | Commit 32: WebSocket | `feat: Web 仪表盘 WebSocket——实时推送` |
| 33 | Commit 33: Web 前端 | `feat: Web 仪表盘前端——React SPA` |
| 34 | Commit 34: 桌面后端 | `feat: 桌面应用 JSON-RPC 后端` |
| 35 | Commit 35: 桌面前端 | `feat: 桌面应用前端——Electron + React` |
| 36 | Commit 36: 速率限制 | `feat: 速率限制器——rate_limit_tracker.py` |
| 37 | Commit 37: 凭证池 | `feat: 凭证池管理——credential_pool.py` |
| 38 | Commit 38: 记忆管理 | `feat: 记忆管理器——memory_manager.py` |
| 39 | Commit 39: 错误分类 | `feat: 错误分类器——error_classifier.py` |
| 40 | Commit 40: 中断兼容 | `feat: 中断兼容层——interrupt_compat.py` |
| 41 | Commit 41: 显示逻辑 | `feat: 显示逻辑——display.py（spinner/banner）` |
| 42 | Commit 42: 浏览器工具 | `feat: 浏览器工具——browser_tool.py` |
| 43 | Commit 43: 搜索工具 | `feat: 搜索工具——web_search.py` |
| 44 | Commit 44: 图像生成 | `feat: 图像生成——image_gen_provider.py` |
| 45 | Commit 45: 语音识别 | `feat: 语音识别——transcription_provider.py` |
| 46 | Commit 46: MCP 工具 | `feat: MCP 工具——mcp_tool.py` |
| 47 | Commit 47: SSL 防护 | `feat: SSL/TLS 防护——ssl_guard.py` |
| 48 | Commit 48: 插件安全 | `feat: 插件安全守卫——plugin_guard.py` |
| 49 | Commit 49: 计费用量 | `feat: 计费用量追踪——billing_usage.py` |
| 50 | Commit 50: 用量定价 | `feat: 用量定价计算——usage_pricing.py` |
| 51 | Commit 51: 积分追踪 | `feat: 积分追踪器——credits_tracker.py` |
| 52 | Commit 52: 检查点管理 | `feat: 检查点管理——checkpoint_manager.py` |
| 53 | Commit 53: 空响应防护 | `feat: 空响应防护——empty_response_guard.py` |
| 54 | Commit 54: 重复防护 | `feat: 重复响应防护——repetition_guard.py` |
| 55 | Commit 55: 密钥作用域 | `feat: 密钥作用域——secret_scope.py` |
| 56 | Commit 56: 信息脱敏 | `feat: 敏感信息脱敏——redact.py` |

---

## 五、完成后验证

```bash
# 检查 commit 数
git log --oneline | wc -l

# 查看最新提交
git log --oneline -10

# 运行测试
python -m pytest tests/ -q

# 推送（如果需要）
git push --force-with-lease origin main
```

---

## 六、回滚方案

如果操作出错：
```bash
git rebase --abort
git reset --hard backup/original-56commits
```

---

## 七、建议

**推荐方案 A（接受现状）**：
- 当前 56 commits 已可用，测试通过
- 自动化尝试已证明技术限制
- 文档已清理规范
- 可直接推送到 GitHub

如果确实需要规范化消息，请使用上述手动步骤。
