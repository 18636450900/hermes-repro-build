# 08 插件系统_PLUGINS

> Hermes 的插件系统没有统一框架式 API，而是「按领域分化 + 约定式注册」：18 个内建插件目录各管一类扩展点（web 搜索后端、image_gen 后端、memory provider、平台适配器、cron provider、dashboard auth、观测），共享 `plugin_storage.py` 的数据持久化约定与 `plugin_utils.py` 的线程安全原语，并通过 `docs/rfcs/2026-07-plugin-architecture-lessons-pi-opencode.md` 持续吸收外部系统的教训。

## 一、模块作用

- **负责**：把「可替换的后端/供应商/适配器」从核心代码中拆成独立插件目录，每个插件自带 `__init__.py`（自注册）+ `plugin.yaml`（manifest）+ 领域实现。
- **边界**：不做统一插件运行时/事件总线（RFC 里的 #64161/#64164 尚在提案阶段）；通用 PluginManager（启停、审计）在 `hermes_cli/plugins.py`，`plugins/` 目录本身几乎只有领域注册逻辑。
- **依赖**：各领域注册表（`agent/image_gen_registry.py`、`providers/__init__.py`、`plugins/memory/__init__.py`）在 import 时被插件填充；核心工具通过注册表查询，不反向 import 插件。

## 二、关键文件

| 文件路径 | 职责 |
|---|---|
| `plugins/plugin_storage.py` | 每插件持久化约定：`plugin_data_dir(name)` / `plugin_db(name)`，数据放 `<hermes home>/plugin-data/<name>/`，与安装目录隔离 |
| `plugins/plugin_utils.py` | `lazy_singleton` 装饰器与 `SingletonSlot`：线程安全懒单例，防多线程 TOCTOU |
| `plugins/image_gen/fal/__init__.py` | 图像生成后端插件范例：`FalImageGenProvider(ImageGenProvider)` + `plugin.yaml`（`kind: backend`, `requires_env: [FAL_KEY]`） |
| `plugins/memory/__init__.py` | Memory provider 四源发现 + 刻意反转的优先级（bundled 赢）；`MemoryProvider` ABC |
| `plugins/model-providers/` | 30 个推理提供商 profile 插件（`nous`、`deepseek`、`xai`、`bedrock`…），注册进 `providers/_REGISTRY` |
| `plugins/platforms/` | 16 个消息平台适配器（telegram、slack、discord、feishu、whatsapp…） |
| `plugins/web/` | 8 个搜索后端（tavily、exa、firecrawl、ddgs、brave_free…） |
| `plugins/kanban/` | 看板协调前端（`dashboard/` 静态资源）+ `systemd/hermes-kanban-dispatcher.service` |
| `docs/rfcs/2026-07-plugin-architecture-lessons-pi-opencode.md` | 对 Pi 与 OpenCode 源码级调研（#64180），四个维度对照表 + 教训 |
| `docs/rfcs/plugin-config-state-bridge.md` | 插件配置↔状态桥接 RFC |

## 三、架构与代码详解

**注册方式没有统一入口**：`plugins/__init__.py` 只有一行注释（`# Hermes plugins package`），真正的注册中心散在各领域注册表。两类典型：

**① 图像生成后端（注册适配器模式）**——插件是薄壳，转发到核心模块的 canonical 实现：

```python
# plugins/image_gen/fal/__init__.py
class FalImageGenProvider(ImageGenProvider):
    """FAL.ai image generation backend.
    Delegates to ``tools.image_generation_tool.image_generate_tool`` so
    the in-tree FAL implementation (model catalog, payload builder,
    managed-gateway selection, Clarity Upscaler chaining) is the single
    source of truth. Everything is resolved at call time via the
    ``_it`` indirection so tests can monkey-patch the legacy module.
    """
```
关键决策是 **call-time indirection**（`import tools.image_generation_tool as _it` 在每个调用点做）：既有测试（`tests/tools/test_image_generation.py`）继续 patch `image_tool._submit_fal_request` 而不用改，磁盘上只有一条 canonical FAL 代码路径。插件只是注册表入口：

```python
# plugins/image_gen/fal/plugin.yaml
name: fal
version: 1.0.0
description: "FAL.ai image generation backend (flux-2-klein, ...)"
author: NousResearch
kind: backend
requires_env:
  - FAL_KEY
```
注册目标 `agent/image_gen_registry.py` 是带锁的进程内 map，`register_provider(provider, scope=None)` 按名字覆盖，`scope` 支持 per-profile 覆盖。

**② Memory provider（优先级反转）**——`plugins/memory/__init__.py` 扫描四源（bundled → user → project → entry point），但优先级与通用 PluginManager 的 later-wins **刻意相反**：

```python
# plugins/memory/__init__.py docstring
# These are the same four sources the general PluginManager scans, but the
# precedence is deliberately the reverse of its later-source-wins order: here
# **bundled wins**, then user, then project, then entry point. A memory provider
# is activated by name, so letting a directory dropped into the working tree
# shadow a shipped provider would silently redirect the agent's memory.
# Changing this order is a breaking change, not a cleanup.
```
理由：memory provider 按名字激活，若工作区目录能 shadow 内建 provider，等于静默重定向 agent 的记忆（安全边界）。

**③ 数据持久化约定**——插件最常踩的坑是「把用户数据写进安装目录」（`hermes plugins remove` 会删掉它）：

```python
# plugins/plugin_storage.py docstring
# That tree is the plugin *install* dir — ``hermes plugins remove`` deletes it
# and ``hermes plugins update`` git-pulls into it — so user data parked there
# dies with the code that wrote it.
#
# This module is the sanctioned alternative: one data root per plugin under
# ``<hermes home>/plugin-data/<name>/``, owned by the user, untouched by
# install/update/remove.
```
`plugin_db(name)` 返回 WAL 模式 SQLite（`PRAGMA journal_mode=WAL` + `check_same_thread=False`），注释明确「dashboard 读 + agent 工具写共存」是多线程 FastAPI/工具环境的真实运行条件；`_NAME_RE = ^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$` 防路径穿越。

**④ 架构演化**：RFC `2026-07-plugin-architecture-lessons-pi-opencode.md` 对 Pi 与 OpenCode 做了源码级对照，结论是「这两系统在 Hermes 开放的四个设计轴上近乎完美对立」：Pi 有 per-delta 流式 hook（内联 await、无超时），OpenCode 结构性缺失；Pi 的 veto 是类型化结果词汇表，OpenCode 是 veto-by-throw（bug 与安全拒分不清）；**两者都没有 hook 超时且都因此出过 hang-class 事故**——这是报告里最强的跨系统教训，直接喂给 #64161/#64162 提案。

### 3.4 设计原因（为什么这么实现）

1. **插件 = 独立目录 + 注册**：每个插件自带注册与钩子，主程序不认识插件细节——扩展系统功能不需要改主仓核心（docs/rfcs 2026-07 插件架构教训文档记录了从 OpenClaw 迁移中学到的事故案例）。
2. **plugin_storage.py 集中管理状态**：插件状态读写统一走存储层，避免各插件各自落盘导致的状态漂移（plugin-config-state-bridge RFC 专门讨论配置与状态桥接）。
3. **18 个内建插件覆盖「能力型」而非「修饰型」**：kanban（工作流）、memory（记忆策略）、image_gen（文生图）、web（网页能力）都是功能插件——说明插件的定位是「按需挂载的核心能力分片」，不是玩具扩展点。
4. **插件与技能协同**：插件可注册技能（plugins/memory 参与技能生命周期），说明插件是技能系统之上的能力载体——技能管「知识」，插件管「代码能力」。

## 四、✨ 优点

1. **数据与代码生命周期隔离**：`plugin-data/` 约定让插件状态在 update/remove 后存活，且每插件数据位置可预测、可检查；WAL + `check_same_thread=False` 是照真实并发场景（dashboard 读者 + agent 写者）设计的，不是教条。
2. **注册适配器而非平行实现**（image_gen/fal）：插件只有注册壳，业务逻辑留在 canonical 模块，测试 patch 点不变、磁盘上无重复 FAL 代码（#26241 迁移计划明说违反此规则会破坏测试兼容）。
3. **安全优先级建模**：memory provider「bundled 赢」与通用插件「later wins」的差异被写成显式设计决策（"Changing this order is a breaking change, not a cleanup"），安全敏感组件与普通扩展用不同覆盖语义，而不是一刀切。
4. **把常见竞态武器化进 API**：`plugin_utils.lazy_singleton`/`SingletonSlot` 用双检锁解决「多线程 agent 进程里懒单例 TOCTOU」——文档串里先展示了错误写法（两个线程同时过 `is not None` 守卫各自建实例、第二次写覆盖第一次），再给标准件，插件作者不用自己记。
5. **外部调研反哺架构**：plugins 方向有 RFC 级对标文档（Pi/OpenCode 按 commit 钉版本、带 file:line 引用），"ground rules from #64182 (additive-only, prompt-cache sacred, observer-first, fail-closed security)" 作为评审约束写明——扩展机制演进有纪律而不是随缘。

## 五、⚠️ 缺点

1. **无统一插件运行时**：注册逻辑散在 4+ 个领域注册表（image_gen / providers / memory / platforms / cron_providers），插件作者要按领域各自学习约定；`plugins/__init__.py` 空壳意味着没有包级入口可查。
2. **加载失败静默吞掉**：provider 发现里 `except Exception as exc: logger.warning(...)`（`providers/__init__.py:142`），镜像观察：插件坏了只留日志尾巴，用户无感知直到功能消失。RFC 的 fail-closed 原则只约束安全插件，普通插件没有「坏得响」的机制。
3. **manifest 契约不统一**：有 `plugin.yaml` 的（image_gen/web 系）与只有 `__init__.py` 的（memory、部分 model-provider）并存，`kind` 字段取值随意（`backend`、`platform`…），无 schema 校验；`hermes-achievements` 甚至没有 plugin.yaml。
4. **加载顺序隐含字母序**：发现路径 `for child in sorted(...)`，同名注册的胜负取决于目录名的字典序而非声明优先级——默认靠运气，行为正确只因为巧合没冲突。
5. **无 API 版本/兼容层**：RFC 对照里 Pi 的答案是「别名 shim + 热闹的 changelog + 自动迁移」，Hermes 目前同样没有插件 API 版本号，主仓升级可能无声破坏第三方插件；`plugin-config-state-bridge.md` 证明配置桥接也还在演化中。

## 六、🛠️ 优化方向

- **短期（1-2 周）**：给 `hermes plugins list` 增加 degraded 状态——把各领域注册表 catch 到的 warning 汇总成「插件 X 加载失败：原因」，把静默失败变可见（RFC #64229 Plugin Doctor 的最小落地版）。
- **中期（1-2 月）**：manifest v2（#64165）：统一 `kind` 枚举（provider/backend/platform/observer…）+ `permissions` 声明 + 插件 API 版本字段；在此基础上让 `plugin.yaml` 成为可选校验对象，缺 manifest 的插件给 deprecation 警告。
- **长期（3+ 月）**：按 RFC 落地事件总线（#64164 `ctx.emit`/`ctx.subscribe` 命名空间通道）与 hook 超时（#64161 观察者 per-delta + never-block 契约）——报告结论明确：无超时 hook 在两个被调研系统里都造成了 hang 级事故，这是插件机制里最值得抄的「别人摔过的坑」。插件沙箱/信任模型（project-trust 门）可随后评估。

## 七、运行/使用示例

```python
# 插件内获得持久化状态：数据在 <hermes home>/plugin-data/，不随卸载消失
from plugins.plugin_storage import plugin_data_dir, plugin_db

state_file = plugin_data_dir("my-plugin") / "state.json"

conn = plugin_db("my-plugin")             # <data dir>/data.db, WAL 模式
try:
    conn.execute("CREATE TABLE IF NOT EXISTS ...")
    conn.commit()
finally:
    conn.close()
```

```bash
# 插件生命周期命令（插件安装目录会被这些命令改动，数据请走 plugin-data）
hermes plugins install <name>
hermes plugins remove <name>
hermes plugins update <name>
```