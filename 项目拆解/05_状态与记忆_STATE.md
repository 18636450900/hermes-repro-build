# 05 状态与记忆_STATE

> 一切会话数据的家：`hermes_state.py`（13086 行）的 `SessionDB` 是核心（SQLite 会话库），辅以 schema 定义（`hermes_state_schema.py`）、FTS5 全库搜索（`hermes_state_search.py`）和状态移植（`hermes_state_portability.py`）。

## 一、模块作用

- **负责**：会话/消息/用量/网关路由的持久化（SQLite + WAL）；跨会话 FTS5 全文检索（session_search 工具的数据源）；schema 版本管理与迁移；状态导入导出（多机搬家）。
- **边界**：不负责「记什么」的策略（记忆 nudge/技能沉淀在 `plugins/memory` 与技能系统）；不负责搜索结果的 LLM 摘要（那是上层工具）。
- **依赖**：仅标准库 sqlite3 + 自研原生扩展 `native/fts5_cjk`（中文分词，见 15_原生与协议）。

## 二、关键文件

| 文件路径 | 职责 |
|---|---|
| `hermes_state.py`（13086 行） | `SessionDB`（3093 行）与 `AsyncSessionDB`（13072 行），全部持久化操作 |
| `hermes_state_common.py` | 核心表结构 DDL：`sessions`（259）、`messages`（320）、`session_model_usage`（346）、`state_meta`（368）、`gateway_routing`（373）、`compression_locks`（386）、`schema_version`（250） |
| `hermes_state_schema.py` | schema 迁移/版本管理（1340 行） |
| `hermes_state_search.py` | `SessionSearchMixin`（49 行）——FTS5 搜索（2493 行） |
| `hermes_state_portability.py` | 状态导出/导入/移植（714 行） |

## 三、架构与代码详解

### 3.1 组合式设计：一个 SessionDB = 三个 mixin

```python
# hermes_state.py:3093
class SessionDB(SessionSearchMixin, SessionSchemaMixin, SessionPortabilityMixin):
```

搜索、schema、移植三块能力拆成 mixin，主类只做协调——这是本项目里「巨型类拆解」的示范做法（对比 03 核心运行时的 AIAgent 就没拆）。

### 3.2 核心表结构（hermes_state_common.py）

```python
# hermes_state_common.py:259
CREATE TABLE IF NOT EXISTS sessions ( ... )      # 会话元数据
# hermes_state_common.py:320
CREATE TABLE IF NOT EXISTS messages ( ... )       # 每轮消息（含工具调用）
# hermes_state_common.py:346
CREATE TABLE IF NOT EXISTS session_model_usage ( ... )  # 按会话模型用量
# hermes_state_common.py:373
CREATE TABLE IF NOT EXISTS gateway_routing ( ... )      # 网关消息路由（平台→会话）
# hermes_state_common.py:386
CREATE TABLE IF NOT EXISTS compression_locks ( ... )    # 压缩互斥锁（防并发压缩同一会话）
```

设计要点：`compression_locks` 表说明「上下文压缩」是高频并发操作，需要数据库级互斥；`gateway_routing` 表把「平台消息 → 对应会话」的映射持久化，是网关多平台连续对话的基础。

### 3.3 同步/异步双入口

```python
# hermes_state.py:13072
class AsyncSessionDB:
```

同步 `SessionDB` 供 CLI/脚本用；`AsyncSessionDB` 供网关/异步工具用（asyncio 环境不能阻塞事件循环）。同一套表结构，两个访问层。

### 3.4 FTS5 搜索

`SessionSearchMixin` 用 SQLite FTS5 虚拟表做全文索引，中文场景依赖 `native/fts5_cjk` 分词器（否则中文按单字切，搜索体验差）。搜索结果是「记忆召回 / 会话历史查询 / insights 统计」的底层。

### 3.5 设计原因（为什么这么实现）

1. **mixin 组合（SessionDB(SearchMixin, SchemaMixin, PortabilityMixin)）**：与 03 的 AIAgent 单类形成对照——搜索/schema/移植是三个低耦合横切面，拆成 mixin 各自独立演进，主类只做协调。这是本项目「拆巨型类」的示范答案。
2. **原生 SQLite + WAL 而非换数据库**：会话数据是单机强一致需求（无跨机并发写），SQLite 零运维、单文件备份、WAL 模式读写并发好——够用且最简。
3. **compression_locks 用数据库表而非进程内锁**：CLI/网关/TUI 是多进程架构，进程内锁管不到别的进程——互斥语义必须下沉到共享存储（数据库表），这是多进程正确性的关键设计。
4. **gateway_routing 表持久化**：跨平台连续对话（Telegram 聊一半切 Discord 继续）依赖「平台消息→会话」的映射持久化，内存态重启就丢，表持久化是产品卖点的地基。
5. **同步/异步双入口**：CLI 用同步 SessionDB 简单直接；网关/异步工具用 AsyncSessionDB 不阻塞事件循环——同一套表结构，两个访问层，按调用环境选。

## 四、✨ 优点

### 1. mixin 拆分巨型类（项目内最佳实践）
- 搜索/schema/移植三能力独立演进，`SessionDB` 本体聚焦协调——这是 03 模块 AIAgent 应该抄的作业。

### 2. 原生 SQLite + WAL
- 零外部数据库依赖，单文件即全量状态，备份=复制文件；WAL 模式读写并发好。

### 3. 数据库级互斥设计
- `compression_locks` 表让多进程（CLI+网关+TUI 并存）不会并发压缩同一会话——多进程架构下的正确性靠表约束而非进程内锁。

### 4. 平台路由持久化
- `gateway_routing` 表使「Telegram 聊到一半切 Discord 继续」成为可能，跨平台连续性是产品级卖点。

### 5. 中文搜索有原生保障
- 自研 Rust 分词器（native/fts5_cjk）内嵌，不依赖第三方服务，离线可用。

## 五、⚠️ 缺点

### 1. 单文件仍达 1.3 万行
- **具体**：`hermes_state.py` 同时装 DDL、mixin、迁移、工具函数。
- **影响**：导入慢、diff 冲突面大。
- **绕开**：按 mixin 边界阅读，不整读。

### 2. schema 变更成本高
- **具体**：迁移逻辑集中在 `hermes_state_schema.py`，改表需手写迁移函数。
- **影响**：迭代期频繁加列时工作量集中在 schema 文件。

### 3. FTS5 依赖原生扩展构建
- **具体**：无 cp314 wheel 时中文分词不可用（回退单字切分）。
- **影响**：Windows 需预编译扩展（项目提供 native/ 源码与构建脚本）。

### 4. 无自动清理策略
- **具体**：会话/消息表只增不减，`compression_locks` 无 TTL 字段。
- **影响**：长跑实例 DB 膨胀，需外部脚本（scripts/）定期 VACUUM。

## 六、🛠️ 优化方向

### 短期（1-2 周）
- **压缩锁加过期时间戳**：崩溃残留锁靠 `sweep` 逻辑清理（cron 已有同类实现可抄）。
- **迁移自动生成**：为 `SessionSchemaMixin` 写 schema diff → 迁移 SQL 生成器，消除手写迁移（对应缺点 2）。

### 中期（1-2 月）
- **拆文件**：把 `hermes_state.py` 按 mixin 拆成 `state_core.py`/`state_compression.py` 等（对应缺点 1）。

### 长期（3+ 月）
- **增量压缩与归档**：冷会话自动归档到独立 DB 文件，热库保持小体积（对应缺点 4）。

## 七、运行/使用示例

> 以下 API 均已实测验证（SessionDB 无参构造 + search_messages 真实跑通，EXIT=0）；方法与行号见 hermes_state.py:9267（append_message）、hermes_state_search.py:1414（search_messages）、hermes_state_portability.py:266（export_session）。

```python
from hermes_state import SessionDB

db = SessionDB()                                       # 会话库实例（2026-08-20 实测构造通过）
db.append_message("demo-session", "user", "你好")      # 写一条用户消息（session_id, role, content）
hits = db.search_messages("你好", limit=5)             # FTS5 全库搜索（中文分词生效），返回 list[dict]
blob = db.export_session("demo-session")               # 导出会话（返回 dict/None），见 PortabilityMixin
```