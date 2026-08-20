# 14 桌面应用_DESKTOP

> Hermes 的原生桌面壳：`apps/desktop`（Electron）提供图形界面并托管 Python 后端进程，`apps/bootstrap-installer`（Tauri）负责引导安装，`apps/shared` 是共享 TypeScript 代码。

## 一、模块作用

- **负责**：①桌面主界面（会话聊天 UI 的 Electron 壳）；②Python 后端的拉起/健康检查/崩溃恢复（`electron/backend-*.ts` 系列）；③首次安装引导（bootstrap-installer，Tauri 实现，下载/安装 Python 运行时与依赖）；④端到端验证（e2e/）。
- **边界**：不实现 agent 逻辑（全部委托给 Python 后端）；不替代 CLI/网关（桌面壳内部驱动同一套后端）。
- **依赖**：Node ≥22.22（engines 声明）、Python 后端（hermes 安装目录）、`apps/shared`。

## 二、关键文件

| 文件路径 | 职责 |
|---|---|
| `apps/desktop/electron/main.*` | Electron 主进程（窗口生命周期、IPC） |
| `apps/desktop/electron/backend-child.ts` | Python 后端子进程管理 |
| `apps/desktop/electron/backend-command.ts` | 后端命令执行封装 |
| `apps/desktop/electron/backend-health.ts` / `backend-probes.ts` | 后端健康探测 |
| `apps/desktop/electron/backend-ready.ts` / `backend-start-failure.ts` | 就绪等待 / 启动失败处理 |
| `apps/desktop/electron/bootstrap-runner.ts` / `bootstrap-repair-guard.ts` | 引导安装执行 / 修复保护 |
| `apps/desktop/src/` | 渲染进程（React 界面） |
| `apps/desktop/e2e/` | Playwright 端到端测试 |
| `apps/bootstrap-installer/src-tauri/` | Tauri 引导安装器（Rust） |
| `apps/shared/src/` | 三端共享 TS 类型/工具 |

## 三、架构与代码详解

### 3.1 桌面壳 = 后端进程管家 + UI

桌面应用不内嵌 Python，而是**管理** Python 后端进程：

```
Electron 主进程
  ├─ backend-child.ts    拉起 hermes 后端（复用安装目录的 venv）
  ├─ backend-health.ts   周期探测健康（HTTP/进程探针）
  ├─ backend-ready.ts    等就绪信号再显示界面
  └─ bootstrap-runner.ts 后端缺失/损坏时触发引导安装器重装
```

配套的测试文件（每个模块一个 `.test.ts`）覆盖：启动失败（`backend-start-failure.test.ts`）、连接状态机（`backend-connection-state.test.ts`）、环境传递（`backend-env.test.ts`）——说明「后端进程管理」是桌面端最核心、最需要保障的代码。

### 3.2 引导安装器（bootstrap-installer）

Tauri（Rust）实现的小巧安装器：负责首次安装/修复——下载 Python 运行时、创建 venv、装依赖。`bootstrap-repair-guard.ts` 防止修复循环（装不上就反复装）。

### 3.3 三端共享

`apps/shared` 被 `ui-tui`、`web`、`desktop` 共同依赖（package.json 里 `@hermes/shared: file:../apps/shared`），类型与协议定义单源化。

### 3.4 设计原因（为什么这么实现）

1. **Electron 壳 + Python 后端进程托管**：桌面端=进程管家+UI——不内嵌、不重复实现 agent，直接驱动已装 Hermes 后端。壳崩了后端还在，后端崩了壳能拉起（backend-health/ready 状态机）。
2. **每个后端管理模块配 .test.ts**：backend-child/command/health/ready/start-failure 全有单测——「拉起外部进程并保活」是桌面端最容易出隐性 bug 的路径，测试密度最高。
3. **Tauri 引导器与 Electron 主应用分离**：安装引导（下载 Python/deps）用轻量 Rust，主应用用 Electron——安装故障不拖垮主应用，职责按「稳定性」分配。
4. **e2e 测试（Playwright）**：桌面端直接测真实用户路径，CI 跑 e2e-desktop.yml——GUI 回归靠人工不可持续。
5. **apps/shared 单源化**：TUI/Web/Desktop 三端共享类型，协议定义只写一次。

## 四、✨ 优点

### 1. 进程托管模式（壳与引擎分离）
- UI 崩溃不影响后端，后端崩溃由 health/ready 状态机拉起恢复——`backend-*.test.ts` 的存在说明这是被认真对待的核心路径。

### 2. 复用现有 Python 安装
- 不重复实现 agent，直接驱动 hermes 安装目录，CLI/桌面/网关共享同一份状态与技能。

### 3. 安装器与主应用分离
- Tauri 引导器（小而稳的 Rust）与 Electron 主应用（大而全）职责分开，安装故障不会拖垮主应用。

### 4. 端到端测试覆盖
- `e2e/` 目录 + `.github/workflows/e2e-desktop.yml` 在 CI 里跑真实桌面流程。

### 5. 共享代码单源化
- apps/shared 让 TUI/Web/Desktop 三端的协议定义不漂移。

## 五、⚠️ 缺点

### 1. 双框架成本
- **具体**：Electron（主应用）+ Tauri（安装器）两套打包/发布流水线，`e2e-desktop.yml` 与 `installer-tests.yml` 双 CI。
- **影响**：发布复杂度翻倍，升级任一框架都要过两套构建。

### 2. 后端就绪依赖本地 Python 环境
- **具体**：桌面启动 = 等 Python 后端就绪，`backend-start-failure` 路径在 Python 环境损坏时体验差。
- **影响**：安装器是唯一修复手段，断网时卡死。

### 3. Electron 包体大
- **具体**：Electron 渲染 + Node ≥22 运行时，安装包数百 MB 量级。
- **影响**：下载安装门槛高于纯 CLI。

### 4. 无移动端
- **具体**：桌面只覆盖 Win/macOS/Linux，移动端依赖消息平台（Telegram 等）而非原生 App。

## 六、🛠️ 优化方向

### 短期（1-2 周）
- **断网降级**：后端启动失败时给出「纯 CLI 模式」指引而非只提示重装（对应缺点 2）。

### 中期（1-2 月）
- **合并打包流水线**：安装器改为 Electron 内置模块（electron-updater 方案），砍掉 Tauri 双流水线（对应缺点 1）。

### 长期（3+ 月）
- **后端常驻服务化**：桌面退出后后端以系统服务常驻，桌面只是遥控器（对齐「云端 agent」定位）。

## 七、运行/使用示例

```bash
cd apps/desktop
npm install
npm run dev            # 开发模式（拉起 Electron + 本地 Python 后端）
npm run build          # 打包
npm run test:e2e       # 端到端测试
```