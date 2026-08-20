# 04 命令行入口_CLI

> 用户最常打交道的门面：`cli.py`（20767 行）是交互式对话界面（prompt_toolkit 驱动），`hermes_cli/`（288 文件）是子命令调度体系——`hermes` 一个命令挂 40+ 个子命令。

## 一、模块作用

- **负责**：①交互对话（多行编辑、slash 命令、流式输出、会话切换）；②全部管理子命令（model/tools/gateway/cron/doctor/setup…）；③Web 仪表盘后端路由（`hermes_cli/web_routers/`）。
- **边界**：不负责模型推理（调用 `run_agent.AIAgent`）；不负责平台消息（那是 gateway）。
- **依赖**：`hermes_state.py`（会话）、`model_tools.py`/`toolsets.py`（工具）、`run_agent.py`（代理循环）、`providers/`。

## 二、关键文件

| 文件路径 | 职责 |
|---|---|
| `hermes`（根目录启动器） | 7 行脚本，`from hermes_cli.main import main; main()` |
| `hermes_cli/main.py` | 命令分发中枢：`cmd_chat`（2930 行）起，40+ `cmd_*` 函数 |
| `cli.py`（20767 行） | 交互式对话 UI：提示符、slash 命令、富文本渲染 |
| `hermes_cli/subcommands/` | 独立子命令实现（model/tools/gateway/cron/doctor/setup…40+ 文件） |
| `hermes_cli/web_routers/` | 仪表盘 FastAPI 路由（sessions/skills/tools/cron/mcp/profiles/git） |
| `hermes_cli/observability/` | 遥测与共享指标（relay 运行时） |

## 三、架构与代码详解

### 3.1 入口点与分发

```python
# pyproject.toml
[project.scripts]
hermes = "hermes_cli.main:main"
```

`hermes_cli/main.py` 用 argparse 建命令树，每个子命令一个 `cmd_*`：

```python
# hermes_cli/main.py:2930
def cmd_chat(args):
# hermes_cli/main.py:5586
def cmd_doctor(args):      # 一键诊断环境
# hermes_cli/main.py:5637
def cmd_config(args):      # 读写配置
# hermes_cli/main.py:11051
def cmd_dashboard(args):   # 启动 Web 仪表盘
```

子命令体系双轨并存：老命令直接在 `main.py` 里（如 `cmd_setup:3509`、`cmd_model:3516`），新命令拆到 `hermes_cli/subcommands/` 单文件（如 `model.py`、`tools.py`、`gateway.py`、`cron.py`、`memory.py`、`skills.py`），避免 main.py 继续膨胀。

### 3.2 交互对话层 cli.py

cli.py 开头大量 `def` 是运行时从 `run_agent`/`hermes_state` 转发的别名（如 `def AIAgent(*args, **kwargs)` 在 898 行），把重型实现留在引擎、UI 只做薄壳。核心是 prompt_toolkit 的输入循环：多行编辑、补全、slash 命令解析、流式渲染工具输出。

### 3.3 典型子命令职责

| 子命令 | 一句话职责 |
|---|---|
| `hermes model` | 切换提供商/模型（见 11_模型提供商） |
| `hermes tools` | 配置启用哪些工具/工具集 |
| `hermes gateway setup/start` | 配置并启动消息网关 |
| `hermes cron` | 定时任务管理（见 10_定时任务） |
| `hermes doctor` | 环境诊断 |
| `hermes setup` | 全量配置向导 |
| `hermes memory` | 记忆管理 |
| `hermes skills` | 技能浏览/管理（见 09_技能系统） |
| `hermes dashboard` | 启动 Web 仪表盘（见 13_Web仪表盘） |

### 3.4 设计原因（为什么这么实现）

1. **cli.py 大量转发别名（`def X(*args, **kwargs)`）**：历史演化产物——早期 cli.py 是上帝文件（god-file），后来重型实现下沉到 run_agent/hermes_state 时用别名转发保持入口稳定。代价是跳转链长，正在被 subcommands 拆分逐步替代。
2. **新旧命令双轨并存**：main.py 内 `cmd_*` 与 subcommands/ 单文件并行——新命令强制走单文件，老命令迁移是渐进的，避免一次性大爆炸重构（Phase 2 正在按模块搬运）。
3. **argparse 全树统一**：所有子命令共享 help/校验/补全基础设施，`--help` 即文档，对 40+ 命令的规模这是省维护的关键。
4. **web_routers/ 与 CLI 同仓**：仪表盘后端复用 CLI 的配置/会话代码，前后端契约随主仓演进——避免双仓漂移（常见于前后端分离项目）。

## 四、✨ 优点

### 1. 巨型 CLI 与瘦 UI 分层
- 20 万行级交互逻辑放 `cli.py`，但推理/状态全部转发给引擎，UI 层无业务状态——换 UI（TUI/Web）不动引擎。

### 2. 子命令渐进式拆分
- 新命令强制走 `subcommands/` 单文件，老命令留在 main.py 兼容——迁移是渐进的，不搞一次性大爆炸重构。

### 3. argparse 全树统一
- 所有子命令共享 help/参数校验/补全基础设施，`--help` 即文档。

### 4. 命令与文档强一致
- `hermes doctor` 把环境问题结构化输出，排障不必翻文档。

### 5. 与仪表盘同仓
- `web_routers/` 复用 CLI 的配置/会话代码，前后端契约随主仓演进，无双仓漂移。

## 五、⚠️ 缺点

### 1. cli.py 仍是 2 万行单文件
- **具体**：大量转发别名函数（`def estimate_usage_cost(*args, **kwargs)` 这种无逻辑转发有 20+ 处）。
- **影响**：阅读时跳转链长，IDE 无法静态追踪。
- **绕开**：grep 目标函数名后去 `run_agent.py` 找真身。

### 2. 新旧子命令两套风格并存
- **具体**：main.py 内 `cmd_*` 与 subcommands/ 文件参数解析方式不完全一致。
- **影响**：新贡献者容易选错落点。

### 3. argparse 树规模大后启动变慢
- **具体**：import 链长，`hermes version` 这类轻命令也要加载全部命令模块。
- **影响**：冷启动数百 ms。

### 4. slash 命令与子命令双命名空间
- **具体**：对话内 `/model` 与终端 `hermes model` 语义需手动保持同步。

## 六、🛠️ 优化方向

### 短期（1-2 周）
- **消灭转发别名**：`cli.py` 中 `def X(*args, **kwargs)` 全部改为 `from run_agent import X`（对应缺点 1）。

### 中期（1-2 月）
- **子命令注册表化**：用装饰器/插件入口自动收集 `cmd_*`，淘汰手写 argparse 树（对应缺点 3）。

### 长期（3+ 月）
- **slash 命令与子命令共用定义**：单源定义、双入口生成（对应缺点 4）。

## 七、运行/使用示例

```bash
# 交互对话
"H:/ai_project/hermes-repro-venv/Scripts/hermes.exe"

# 子命令
"H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" doctor
"H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" model
"H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" --help
```