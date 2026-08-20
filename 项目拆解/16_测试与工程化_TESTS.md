# 16 测试与工程化_TESTS

> Hermes 的质量底座：`tests/`（3180 文件）按模块镜像组织，`tests-js/` 管前端，`.github/workflows/` 15+ 条 CI 流水线，`evals/` 做能力评估——「每个模块都有可运行代码证据」的工程保障。

## 一、模块作用

- **负责**：Python 单测/集成/e2e（tests/）、前端测试（tests-js/ + 各 npm 包的 vitest）、CI 编排（GitHub Actions）、代码质量门禁（ruff/ty/eslint）、沙箱测试（scripts/sandbox/）、工具性能基准（scripts/toolperf_abeval/）、模型能力评估（evals/）。
- **边界**：不负责运行时逻辑；测试覆盖的是 03-15 全部模块。
- **依赖**：pytest + pytest-asyncio（`[dev]` extra）、vitest、各模块被测代码。

## 二、关键文件

| 文件路径 | 职责 |
|---|---|
| `tests/` | 3180 文件，目录与源码模块镜像（acp/ agent/ cli/ cron/ gateway/ hermes_cli/ hermes_state/ plugins/ providers/ run_agent/ skills/…） |
| `tests/conftest.py` | pytest 共享 fixture |
| `tests/fixtures/` + `tests/fakes/` | 测试数据与假对象（不联网、不调真 API） |
| `tests/e2e/` / `integration/` / `stress/` / `manual/` | 端到端 / 集成 / 压力 / 手工测试分层 |
| `tests-js/` | JS 测试 |
| `.github/workflows/` | ci.yaml、js-tests.yml、docker.yml、install-e2e.yml、e2e-desktop.yml 等 15+ 流水线 |
| `scripts/run_tests.sh` | 本地一键跑测试 |
| `scripts/sandbox/` | 沙箱化测试环境（容器隔离） |
| `scripts/toolperf_abeval/` | 工具性能 A/B 基准 |
| `evals/` | 模型/代理能力评估（如 read-tool eval A/B harness） |

## 三、架构与代码详解

### 3.1 测试目录镜像源码结构

`tests/` 顶层目录与源码模块一一对应（acp → acp_adapter、run_agent → run_agent.py、hermes_state → hermes_state*.py）——找某模块的测试 = 去同名目录，规则无脑。另有按性质分层：`e2e/`（完整用户路径）、`integration/`（模块间协作）、`stress/`（并发/压力）、`manual/`（需人工）。

### 3.2 依赖隔离策略

```python
# tests/fakes/  tests/fixtures/
```

测试不碰真实 LLM/网络/密钥：fakes 提供假传输与假工具 handler，fixtures 提供固化数据（会话快照、schema 样本）。`tests/fakes/` 的存在说明核心路径（agent 循环、工具分发）可以在无 API key 的 CI 里全量跑。

### 3.3 CI 流水线（.github/workflows/）

| 流水线 | 职责 |
|---|---|
| `ci.yaml` | 主 CI：lint（ruff/ty）+ Python 测试矩阵 |
| `js-tests.yml` | 前端：typecheck + vitest + lint |
| `docker.yml` + `docker-lint.yml` | 镜像构建与 hadolint 检查 |
| `install-e2e.yml` / `installer-tests.yml` | 安装器端到端 |
| `e2e-desktop.yml` | 桌面应用 Playwright e2e |
| `deploy-site.yml` / `docs-site-checks.yml` | 官网与文档站构建 |

### 3.4 评估（evals/）

`evals/` 做能力级评估，例如 read-tool eval（README 里描述的 A/B harness）：比较不同配置下 `read_file` 类工具的效果——这是「工具性能 A/B 基准」（toolperf_abeval）的上层应用，为模型/工具调优提供数据。

### 3.4 设计原因（为什么这么实现）

1. **测试目录镜像源码结构**：tests/ 顶层与模块 1:1——找测试零成本，新增模块自动继承约定，3180 文件的规模必须靠结构约束而非文档约束。
2. **fakes/fixtures 隔离外部依赖**：无 API key 无网络也能全量跑核心逻辑——CI 可重复、可并行、无 flakes。fake 的代价是可能与真实 SDK 漂移（缺点 2），取舍是「CI 确定性优先」。
3. **五层测试金字塔**：单测/集成/e2e/压力/手工——风险等级决定验证成本，不是一刀切全 e2e。
4. **CI 覆盖发布链路每环**：docker lint、安装器 e2e、桌面 Playwright、文档站——「测试」不止跑用例，发布风险点全部自动化。
5. **工具性能 A/B（toolperf_abeval/evals）**：连「工具用得好不好」都量化评估——质量体系从「不崩」延伸到「好用」。

## 四、✨ 优点

### 1. 测试与源码同构
- 模块目录 ↔ 测试目录 1:1，新人找测试零成本；3180 文件的规模说明覆盖深。

### 2. 无外部依赖可跑
- fakes/fixtures 隔离 LLM 与网络，CI 无密钥也能全量验证核心逻辑——这是「可复现证据」的工程保证。

### 3. 分层完整
- 单测/集成/e2e/压力/手工五层齐备，不同风险等级用不同成本验证。

### 4. 前后端双测
- pytest（Python）+ vitest（TS）+ Playwright（桌面 e2e），全栈都有门禁。

### 5. CI 覆盖供应链环节
- docker lint、安装器 e2e、文档站检查——不只是跑测试，发布链路每环都有自动验证。

## 五、⚠️ 缺点

### 1. 测试规模带来的运行时间
- **具体**：3180 文件全量跑耗时长，CI 矩阵成本高。
- **影响**：本地开发常只跑子集，全量回归依赖 CI。
- **绕开**：`pytest tests/<模块>/` 定向跑。

### 2. fakes 与真实行为漂移风险
- **具体**：假传输/假 handler 行为与真实 SDK 可能不一致，fake 通过≠真实通过。
- **影响**：跨 SDK 升级时出现「测试绿、生产挂」。
- **绕开**：关键路径保留少量真实 API 冒烟测试（integration/）。

### 3. 压力测试覆盖有限
- **具体**：stress/ 目录规模小于单测，多进程并发场景（CLI+网关+TUI 同时连同一 DB）覆盖不全。

### 4. 手工测试不可自动化
- **具体**：manual/ 依赖人，回归时易漏。

## 六、🛠️ 优化方向

### 短期（1-2 周）
- **分级测试 tag**：pytest marker 分 fast/slow，本地默认 fast，CI 跑全量（对应缺点 1）。

### 中期（1-2 月）
- **契约测试补强**：对 transports/ 建 golden fixture 锁住 SDK 行为，减少 fake 漂移（对应缺点 2）。
- **stress 覆盖多进程场景**：补 CLI+网关并发连同一会话库的压测（对应缺点 3）。

### 长期（3+ 月）
- **测试报告可视化**：CI 产出覆盖率/耗时趋势图，接入仪表盘可观测（对齐 monitoring 体系）。

## 七、运行/使用示例

```bash
# 单模块测试
"H:/ai_project/hermes-repro-venv/Scripts/python.exe" -m pytest tests/run_agent/ -x -q

# 全量（耗时）
"H:/ai_project/hermes-repro-venv/Scripts/python.exe" -m pytest tests/ -q

# 前端
cd ui-tui && npm run check
```