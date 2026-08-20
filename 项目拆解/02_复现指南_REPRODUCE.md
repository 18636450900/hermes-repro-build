# 02 复现指南_REPRODUCE

> 从零复现 Hermes Agent v0.20.4：环境准备 → 安装依赖 → 冒烟验证 → 配置 → 运行 → 测试。
> 每步都标注「🔍 为什么」——不仅教你怎么做，更讲清为什么要这么做。
> 全部命令在本机（Windows 10，PowerShell/git-bash 双兼容）实测验证。

---

## 一、复现目标

复现分四个等级，按需选择：

| 等级 | 内容 | 耗时估算 |
|---|---|---|
| L1 跑起来 | 装 Python 依赖 + 冒烟测试 | 5-10 分钟 |
| L2 聊起来 | L1 + 配置 LLM 密钥 + 启动 CLI | +5 分钟 |
| L3 全家桶 | L2 + 网关（Telegram） + 仪表盘 | +20 分钟 |
| L4 开发模式 | L3 + 可编辑安装 + 跑测试套件 | +30 分钟 |

## 二、环境准备（L1 前置）

### 2.1 检查工具

```powershell
python --version   # 需要 3.11.x
uv --version       # 需要 uv（Astral 的 Python 包管理器）
git --version
node --version     # L3/L4 需要（TUI/Web/桌面）
```

本机实测：`Python 3.11.5`、`uv 0.11.31` 就绪。

🔍 **为什么先查工具版本**
- pyproject 写死 `requires-python = ">=3.11,<3.14"`。**3.14 绝不能碰**：Rust 传递依赖（pydantic-core 等）尚无 cp314 wheel，装了会触发 maturin 源码编译失败——这是项目作者在 pyproject 注释里明确标注的「承重墙」。
- 先用 python/uv 的正式版本，不如先用 uv（README/CI/安装脚本钦定 uv 管理环境）。

> ⚠️ **Windows 注意事项（实测踩坑）**：
> 1. uv 对 MSYS 风格路径 `/h/...` 会误解析成相对盘符路径（生成 `H:\h\ai_project\...` 这种双 h 目录）。**给 uv 传路径一律用 Windows 原生形式 `H:/...`**（正斜杠，不带前导 `/`）。🔍 原因：uv 是 Windows 原生 exe，MSYS 的路径转换对它不生效。
> 2. Python 上限 <3.14 的原因同上（Rust wheel 缺失），用 3.11 最稳。

### 2.2 创建虚拟环境（venv 放仓库外）

```powershell
cd H:\ai_project\hermes-agent-main          # 进入仓库
uv venv "H:/ai_project/hermes-repro-venv" --python 3.11
```

实测输出：

```
Using CPython 3.11.5 interpreter at: D:\develop\anaconda3\python.exe
Creating virtual environment at: H:\ai_project\hermes-repro-venv
```

🔍 **为什么这套「隔离三原则」**
1. **独立 venv**：不污染已装的 Hermes / anaconda / 系统 Python——复现环境的一切改动（装包、删包）都被关在 venv 里，删掉 venv 即恢复原状。这是硬约束（用户要求）。
2. **放仓库外**：README 官方警告——venv 若建在 agent 自己操作的目录里，可能被 agent 的相对路径命令（如清理脚本 `rm -rf .`）误删。仓库外 = agent 的清理命令够不着。
3. **只建一次**：`uv venv` 跑在**已存在**的 venv 目录上 = **清空重建**（不是跳过！）。2026-08-20 真实事故：重跑一次，site-packages 从 60+ 包变 3 个，pip 和 hermes.exe 全消失。确认状态用：
   ```powershell
   (Get-ChildItem H:\ai_project\hermes-repro-venv\Lib\site-packages).Count   # 建完 2-3 个，装完 60+
   ```

## 三、安装依赖（L1 核心）

### 3.1 最小安装（base + dev）——实测可行路径

> ⚠️ **不要用 `uv pip install -e ".[dev]"`**（原因见下）。

```powershell
# ① uv 给 venv 装 pip（uv venv 默认不含 pip）
uv pip install pip --python "H:/ai_project/hermes-repro-venv/Scripts/python.exe"

# ② pip 从阿里云镜像安装
H:/ai_project/hermes-repro-venv/Scripts/python.exe -m pip install -e ".[dev]" -i https://mirrors.aliyun.com/pypi/simple/
```

🔍 **为什么是「uv 装 pip + pip 装依赖」这个组合**

| 决策 | 原因 |
|---|---|
| 为什么先装 pip | `uv venv` 创建的环境**默认不含 pip**（uv 的设计取向：想让你全程用它）。`python -m pip` 直接报 `No module named pip`（实测踩过）。 |
| 为什么装依赖不用 uv | 项目带 `uv.lock` 时 uv 自动启用 exclude-newer 机制；国内镜像（阿里/清华/腾讯）元数据**缺 upload date 字段**，这类包必被过滤 → `No solution found: openai==2.24.0`（实测踩过）。**pip 没有这个机制**，镜像兼容。 |
| 为什么阿里源 | 官方 PyPI 直连实测卡死（8 分钟装 2 个包）；清华源对脚本 UA 返回 403；阿里实测 200 通畅。 |
| 为什么 `-e` | 可编辑安装：源码改动即时生效，不用反复重装——开发/学习场景必需。装完仓库根会多 `hermes_agent.egg-info`（必要元数据，勿删）。 |
| 为什么 `[dev]` 而非 `[all]` | `[dev]` = 核心依赖 + 测试工具（pytest/ruff/debugpy）。`[all]` 会拖语音（faster-whisper/onnxruntime 数百 MB）等重依赖。**最小化原则**：不用的不装（供应链攻击面小、装得快），需要时按 3.2 补。 |

依赖策略（pyproject 注释原话）：核心依赖全部精确锁 `==X.Y.Z`，无范围；provider 专属依赖在独立 extras，按需懒加载。

### 3.2 额外能力（可选 extras，用到才装）

> 全部用 pip + 阿里源写法。`PY` 为简化写法：`$PY = "H:/ai_project/hermes-repro-venv/Scripts/python.exe"`。

```powershell
# 单个 extras 示例（消息平台）
& $PY -m pip install -e ".[messaging]" -i https://mirrors.aliyun.com/pypi/simple/
```

| 用途           | extras        | 说明                                   |
| ------------ | ------------- | ------------------------------------ |
| 全部功能         | `[all]`       | 含语音/唤醒词等重依赖（Termux 建议 `[termux]`）    |
| 消息平台         | `[messaging]` | Telegram/Discord/Slack/aiohttp       |
| 官方 Anthropic | `[anthropic]` | 直连 Anthropic API（不走 OpenRouter 时）    |
| MCP 支持       | `[mcp]`       | MCP 客户端 + Starlette                  |
| ACP 协议       | `[acp]`       | Agent Client Protocol                |
| Windows 轮转日志 | base 已含       | concurrent-log-handler（win32 marker） |

🔍 **为什么 extras 按需装**：这是项目作者的架构决策——26+ 个 extras 把 provider SDK、平台 SDK 全部隔离在可选区，配上 `tools/lazy_deps.py` 惰性安装，实现「**小核心 + 大生态**」：核心依赖越小，下次供应链攻击（2026-05-12 Mini Shai-Hulud 蠕虫污染 PyPI mistralai）的爆炸半径越小。

### 3.3 冒烟测试（验证安装成功）

> ⚠️ **git-bash 用户必读**：Hermes 桌面会话注入 `PYTHONPATH` 指向已装 Hermes 的 site-packages，不 unset 则 import 命中别人的包（假阳性）。PowerShell 无此问题。

```powershell
# git-bash 先执行：
unset PYTHONPATH

# 完整冒烟（PowerShell / git-bash 通用）：
& "H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" version
cd H:\ai_project\hermes-agent-main
H:/ai_project/hermes-repro-venv/Scripts/python.exe -m pytest tests/test_project_metadata.py -x -q
```

预期：`version` → Python 3.11.5 / OpenAI SDK 2.24.0；`pytest` → `7 passed`。

🔍 **为什么必须验证、且这样验证**
1. **环境「感觉装好了」≠ 真装好了**：本次实测中就出现过 `SMOKE_OK`/`DEPS_OK` 假阳性——PYTHONPATH 指向已装 Hermes 时 import 全命中了别人的包。
2. **为什么用这两条命令**：`hermes version` 验证可执行文件与核心 SDK；`pytest` 真实跑通项目测试代码（比 import 更可信）。
3. **进阶防伪**：`python -c "import openai; print(openai.__file__)"`，输出必须是 `H:\ai_project\hermes-repro-venv\...` 才是真的。

## 四、配置（L2 前置）

### 4.1 生成配置目录

Hermes 运行时主目录默认：Windows `%LOCALAPPDATA%\hermes`；Linux/macOS `~/.hermes`。首次运行自动创建，可用 `HERMES_HOME` 覆盖。

🔍 **为什么要知道主目录**：复现版默认**复用已装 Hermes 的配置**（可能已有 API key/模型设置，直接可用）；想完全隔离（不碰已有环境）就设独立目录：`$env:HERMES_HOME = "H:\ai_project\hermes-repro-home"`。

### 4.2 配置 LLM 提供商

```powershell
# 方式 A：交互式向导（推荐）
& "H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" model

# 方式 B：手动配密钥（以 OpenAI 为例）
$env:OPENAI_API_KEY = "sk-..."
```

支持 10+ 提供商（Nous Portal/OpenRouter/OpenAI/Anthropic/Bedrock/Azure/本地端点）。🔍 **为什么能切换模型不重启**：传输层按会话创建（`agent/transports/`），`/model provider:model` 即时生效——见 11_模型提供商。

### 4.3 .env 示例

仓库根 `.env.example`（24KB）是全量参考。核心：`OPENAI_API_KEY`、`ANTHROPIC_API_KEY`、`TELEGRAM_BOT_TOKEN`、`HONCHO_API_KEY`。

## 五、运行（L2/L3）

### 5.1 CLI 入口（三个）

| 命令 | 入口函数 | 作用 |
|---|---|---|
| `hermes` | `hermes_cli.main:main` | 交互式对话 |
| `hermes-agent` | `run_agent:main` | 无界面代理运行 |
| `hermes-acp` | `acp_adapter.entry:main` | ACP 协议服务器 |

```powershell
& "H:/ai_project/hermes-repro-venv/Scripts/hermes.exe"              # 开聊
& "H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" doctor       # 诊断（联网探测慢是正常的，见 7.3）
& "H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" model        # 切换模型
```

### 5.2 其他入口（L3）

```powershell
& "H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" gateway setup   # 配置消息平台
& "H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" gateway start   # 启动网关
& "H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" dashboard       # Web 仪表盘
& "H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" cron add "每天早上9点给我发日报"
```

## 六、跑测试（L4）

```powershell
cd H:\ai_project\hermes-agent-main
H:/ai_project/hermes-repro-venv/Scripts/python.exe -m pytest tests/ -x -q
```

或 `scripts/run_tests.sh`（需先装 `[.all,dev]`）。前端测试：`cd ui-tui && npm install && npm run check`；`cd web && npm install && npm run check`。

## 七、实测结果与踩坑记录（2026-08-20）

### 7.1 冒烟结果

| 验证项 | 结果 |
|---|---|
| 依赖安装 | ✅ `pip install -e ".[dev]"`（阿里源）60+ 包，含 hermes-agent-0.20.4 |
| 核心依赖导入 | ✅ openai/pydantic/httpx/rich/fastapi/mcp/croniter 全部来自复现 venv（`__file__` 验证） |
| `hermes version` | ✅ Python 3.11.5 / OpenAI SDK 2.24.0 |
| 测试子集 | ✅ `pytest tests/test_project_metadata.py` → **7 passed in 1.17s** |

**完整命令序列**（复制即用）：

```powershell
cd H:\ai_project\hermes-agent-main
uv venv "H:/ai_project/hermes-repro-venv" --python 3.11
uv pip install pip --python "H:/ai_project/hermes-repro-venv/Scripts/python.exe"
H:/ai_project/hermes-repro-venv/Scripts/python.exe -m pip install -e ".[dev]" -i https://mirrors.aliyun.com/pypi/simple/
& "H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" version
```

### 7.2 踩坑清单（每条都带「为什么」）

| # | 坑 | 原因 | 解法 |
|---|---|---|---|
| 1 | MSYS 路径 `/h/...` 变 `H:\h\...` | uv 是 Windows 原生 exe，MSYS 路径转换对它不生效 | 用 `H:/...` 原生形式 |
| 2 | uv + 镜像必挂 `No solution found` | 镜像缺 upload date 字段 + uv exclude-newer 自动启用（uv.lock 触发） | 装依赖用 pip |
| 3 | `uv venv` 重跑清空环境 | uv venv 在已存在目录 = 清空重建 | venv 只建一次 |
| 4 | `No module named pip` | uv venv 默认不含 pip | `uv pip install pip` 先装 |
| 5 | 冒烟假阳性 | 会话 PYTHONPATH 指向已装 Hermes | unset + `__file__` 验证 |
| 6 | 清华源 403 | 脚本 UA 被镜像拒绝 | 用阿里云镜像 |
| 7 | venv 放仓库内被误删 | agent 相对路径命令可能清库 | venev 放仓库外 |
| 8 | doctor 卡在 API 探测 | 34 个端点并行联网检查，境外端点等满 10s 超时 | 环境验证靠 version+pytest，doctor 可选 |

### 7.3 doctor 命令说明

`hermes doctor` 会跑 34 个 API 端点连通性探测（每个 10s 超时），国内网络下境外端点等满超时，**看着像死机，实际是慢**——Ctrl+C 中断是正常的（KeyboardInterrupt），不会损坏环境。环境健康度以 `version` + `pytest` 为准。

## 八、遇到问题怎么办

```powershell
& "H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" doctor   # 诊断（耐心等或跳过联网部分）
```

或查 `docs/`（RFC/设计文档）与 `AGENTS.md`（开发规范）。环境问题优先查本文 7.2 踩坑清单与 18_复现环境。详细过程记录见 [17_拆解过程记录_PROCESS_LOG.md](./17_拆解过程记录_PROCESS_LOG.md)。