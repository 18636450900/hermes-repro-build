# 18 复现环境_ENV

> Hermes 的运行环境不是安装后才有，而是**代码定义出来的**：`pyproject.toml` 声明依赖与 extras、`uv.lock` 锁定版本、`tools/lazy_deps.py` 控制按需加载——环境是项目的一等公民。本文档存档本机复现环境全貌与维护方法。

## 一、环境在项目中的角色

| 定义源 | 作用 |
|---|---|
| `pyproject.toml` `[project].dependencies` | 核心依赖（每个会话必用），全部精确锁 `==X.Y.Z` |
| `pyproject.toml` `[project.optional-dependencies]` | 26+ 个 extras：provider 专属、平台专属、功能专属 |
| `pyproject.toml` `[tool.uv]` | uv 覆盖规则（如 pynacl/cryptography 版本覆盖） |
| `uv.lock` | 全量锁定解析（含传递依赖） |
| `tools/lazy_deps.py` | 惰性安装执行器（extras 首次使用才装） |
| `setup.py` | 兼容层（老式打包入口） |
| `scripts/run_tests.sh` | 测试环境约定 |

**设计哲学**（pyproject 注释原话）：核心依赖越小，下次供应链攻击的爆炸半径越小——这是 2026-05-12 Mini Shai-Hulud 蠕虫污染 PyPI mistralai 后收紧的策略。

## 二、环境组成档案

### 2.1 Python 版本约束

```toml
requires-python = ">=3.11,<3.14"
```

- **下限 3.11**：asyncio/type hints 语法基线
- **上限 <3.14（承重墙）**：Rust 传递依赖（pydantic-core 等）尚无 cp314 wheel，3.14 会触发 maturin 源码编译失败。uv 靠这个上限直接拒绝 3.14，而非尝试构建后失败。

### 2.2 核心依赖（[project].dependencies 精选）

| 包 | 版本 | 用途 |
|---|---|---|
| openai | ==2.24.0 | 主 LLM SDK（多数传输层走它） |
| pydantic | ==2.13.4 | 数据校验（含 pydantic-core 2.46.4 修复非主线程段错误） |
| httpx[socks] | ==0.28.1 | HTTP 客户端（代理支持） |
| rich / prompt_toolkit | ==14.3.3 / ==3.0.52 | CLI 渲染 / 交互输入 |
| fastapi + uvicorn | >=0.104,<1 | 仪表盘/WEB 后端 |
| croniter | ==6.0.0 | 定时任务调度表达式 |
| cryptography / PyJWT | ==50.0.0 / ==2.13.0 | 安全（JWT、加密、WeCom/Weixin 加解密） |
| Markdown | ==3.10.2 | 消息富文本渲染（Matrix/HTML 投递） |
| Pillow | ==12.3.0 | 图像超限自动压缩（防 Anthropic 400） |
| psutil | ==7.2.2 | 跨平台进程/PID 管理（Windows 兼容关键） |
| nemo-relay | >=0.7.1,<0.8 | 生命周期/共享指标原生运行时（限 wheel 平台） |
| tzdata / concurrent-log-handler / pywin32 | win32 marker | Windows 专属：时区数据 / 日志轮转锁 / Win32 API |

### 2.3 extras 体系（26+ 个，按需装）

| 类别 | extras | 说明 |
|---|---|---|
| Provider | anthropic / exa / firecrawl / parallel-web / fal / edge-tts / modal / daytona / vercel / hindsight | 各家 SDK，选了才装 |
| 平台 | messaging / slack / matrix / wecom / teams / homeassistant / sms | 消息网关平台 |
| 语音 | voice / wake / tts-premium | STT / 唤醒词 / 高级 TTS |
| 记忆 | honcho / supermemory / mem0 | 外部记忆服务 |
| 协议 | mcp / acp / computer-use | MCP 客户端 / ACP 服务 / 桌面控制 |
| 开发 | dev | debugpy + pytest + pytest-asyncio + ruff + ty |
| 全量 | all | 全打包（Termux 建议用 [termux] 避开不兼容的语音依赖） |

### 2.4 平台条件依赖（market 表达式）

- `sys_platform == 'win32'`：tzdata、concurrent-log-handler、pywin32、pywinpty
- `sys_platform != 'win32'`：ptyprocess
- nemo-relay：仅 wheel 平台（darwin-arm64 / linux-x86_64 / linux-aarch64 / win32-AMD64/ARM64，排除 Android）

## 三、本机复现环境实测档案（2026-08-20）

| 项 | 值 |
|---|---|
| venv 路径 | `H:\ai_project\hermes-repro-venv`（仓库外，README 官方建议） |
| Python | 3.11.5（基于 D:\develop\anaconda3\python.exe 创建，isolated） |
| 安装命令 | `pip install -e ".[dev]" -i https://mirrors.aliyun.com/pypi/simple/` |
| 包数量 | 60+（含 hermes-agent-0.20.4 本体） |
| 验证 | `hermes version` 正常 + `pytest tests/test_project_metadata.py` → 7 passed in 1.17s |
| 构建产物 | 仓库根 `hermes_agent.egg-info`（pip -e 必要元数据，勿删） |
| 隔离性 | 独立 venv + 显式解释器 + 全局配置零改动 + 已装 Hermes/anaconda 零污染 |

## 四、环境维护手册

### 4.1 更新环境

```powershell
# 更新已安装包（保留 -e 链接）
H:/ai_project/hermes-repro-venv/Scripts/python.exe -m pip install -e ".[dev]" -i https://mirrors.aliyun.com/pypi/simple/
```

> 上游改 pyproject 锁版本后，重跑同一条命令即可生效。

### 4.2 重建环境（救急）

```powershell
# 1. 删除旧 venv（注意：这是唯一允许删的环境，不在仓库内）
Remove-Item -Recurse -Force H:\ai_project\hermes-repro-venv
# 2. 按第五节的完整序列重建
```

### 4.3 完全隔离（不碰已有 Hermes 配置）

```powershell
$env:HERMES_HOME = "H:\ai_project\hermes-repro-home"   # 独立主目录
& "H:/ai_project/hermes-repro-venv/Scripts/hermes.exe"
```

## 五、踩坑速查（本机全部实测发生）

| # | 坑 | 一句话解法 |
|---|---|---|
| 1 | uv 不认 MSYS 路径 `/h/...`（生成 `H:\h\...` 双 h） | 用 `H:/...` 原生形式 |
| 2 | uv + 国内镜像必挂（镜像缺 upload date，exclude-newer 过滤锁定包） | 装依赖用 pip 不用 uv |
| 3 | `uv venv` 在已存在目录上跑 = 清空重建 | venv 只建一次 |
| 4 | uv venv 默认无 pip | `uv pip install pip --python <venv>` |
| 5 | git-bash 会话 PYTHONPATH 指向已装 Hermes | 验证前 `unset PYTHONPATH`，或用 `__file__` 确认来源 |
| 6 | 清华源对脚本 UA 返回 403 | 用阿里云镜像 |
| 7 | venv 建在仓库内可能被 agent 误删 | venv 放仓库外（README 官方建议） |

### 5.1 设计原因（环境为什么是这样）

1. **精确锁 `==X.Y.Z` + uv.lock**：让新版本只能经官方评审进入——2026-05-12 Mini Shai-Hulud 蠕虫污染 PyPI mistralai 的直接教训（pyproject 注释原文记载）。
2. **小核心 + 26 个 extras**：核心依赖只放每个会话必用的；provider/平台 SDK 全进 extras + lazy_deps 惰性装——安装体积与供应链攻击面双降。
3. **平台条件 marker**：tzdata 只在 win32、ptyprocess 只在非 win32、nemo-relay 排除 Android——不装平台用不上的包。
4. **requires-python 上限拦截**：让 uv 在解析期拒绝 3.14（Rust wheel 缺失），错误前置，避免安装期才炸。
5. **pip 而非 uv 装依赖（国内镜像场景）**：镜像缺 upload date 使 uv 的 exclude-newer 必杀锁定包——换 pip 是环境层面对国内网络现实的适配。

## 六、✨ 优点

### 1. 精确锁依赖，供应链风险小
- 所有核心依赖 `==X.Y.Z` 无范围，传递依赖全锁在 uv.lock——新版本只能经官方评审进入（Mini Shai-Hulud 蠕虫教训）。
- 核心包列表刻意最小化，provider SDK 全在 extras——爆炸半径小。

### 2. 惰性安装机制（lazy_deps.py）
- 用户选哪个 provider/功能才装对应 extras，首次使用 `tools/lazy_deps.py` 自动装——装包成本与初始体积分流。

### 3. 平台条件精确化
- Windows/macOS/Linux/Termux 的差异用 marker 表达（tzdata 只在 win32、nemo-relay 排除 Android），不装平台用不上的包。

### 4. 环境即代码、可复现
- 一条 `pip install -e ".[dev]"` 从零到可用（含依赖锁定语义），配合本档案可完整重建。

### 5. 版本上限防错（<3.14）
- 用 requires-python 让 uv 在解析期拒绝 3.14，而非安装期触发 Rust 源码编译失败——错误前置，信息清晰。

## 七、⚠️ 缺点

### 1. 精确锁维护成本高
- **具体**：升级一个包 = 改 pin + 重新解析 uv.lock + 全量回归；pyproject 注释里大量 CVE 说明（cryptography/starlette/urllib3…）就是维护日常。
- **影响**：依赖更新滞后于上游。
- **绕开**：安全公告驱动的定时升级流程。

### 2. 镜像兼容性差
- **具体**：国内镜像缺 upload date 字段直接废掉 uv 的 exclude-newer 机制，逼用户换 pip。
- **影响**：国内用户无法享受 uv 的解析/缓存优势。

### 3. extras 矩阵复杂
- **具体**：26+ extras 的交叉组合（如 messaging 与 matrix 都 pin aiohttp）靠注释逐条说明，新贡献者容易配错。
- **影响**：文档负担重。

### 4. 无自动环境健康检查
- **具体**：环境损坏（pip 误删、venv 被重建）只能靠 `hermes doctor` 事后发现。
- **影响**：故障暴露延迟。

### 5. nemo-relay 平台受限
- **具体**：仅 wheel 平台可用，Termux/源码安装场景静默降级为 no-op。

## 八、🛠️ 优化方向

### 短期（1-2 周）
- **国内镜像适配**：给 uv 配置加 `--exclude-newer-package` 白名单脚本，或文档明确「镜像场景用 pip」（已写入 02 指南）。
- **环境自检脚本**：`scripts/check_env.py` 检查 venv 完整性（关键包存在 + `__file__` 来源校验），替代手工 pytest 冒烟（对应缺点 4）。

### 中期（1-2 月）
- **extras 交叉注释自动化**：从 pyproject 生成 extras 依赖矩阵文档，消灭手写说明（对应缺点 3）。
- **升级流水线**：dependabot 风格 PR + 全量测试门禁，缩短精确锁的升级周期（对应缺点 1）。

### 长期（3+ 月）
- **多源解析支持**：给 uv 配置聚合镜像（官方 + 阿里双源），让 exclude-newer 与镜像共存（对应缺点 2）。

---

**关联**：搭建步骤与完整命令见 [02_复现指南_REPRODUCE.md](./02_复现指南_REPRODUCE.md)（第七节为实测结果）；全部踩坑过程见 [17_拆解过程记录_PROCESS_LOG.md](./17_拆解过程记录_PROCESS_LOG.md)。