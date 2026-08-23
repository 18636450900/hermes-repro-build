# 09 技能系统_SKILLS

> Hermes 的「程序性记忆」：`skills/`（485 文件）+ `optional-skills/`（555 文件）存放可复用的操作知识，agent 复杂任务后自动创建技能、使用中自动改进技能——这是「自我改进型 agent」的核心卖点。

## 一、模块作用

- **负责**：技能的定义格式（SKILL.md + frontmatter）、技能发现与加载、技能调用（`/<skill-name>` 或自动触发）、技能创建/改进的生命周期管理（curator）。
- **边界**：不负责技能内容本身（那是各技能作者/agent 的事）；不负责技能市场（Skills Hub 对接 agentskills.io）。
- **依赖**：`hermes_cli/curator.py`（技能改进）、`hermes_cli/skills_hub.py`（技能中心）、`plugins/memory`（记忆侧协同）。

## 二、关键文件

| 文件路径 | 职责 |
|---|---|
| `skills/` | 485 个内建技能，按分类目录组织（apple/creative/github/media/mlops/research/software-development…） |
| `optional-skills/` | 555 个可选技能（按需启用，不进默认加载） |
| `hermes_cli/curator.py` | 技能策展：使用后评估、改进建议、合并/删除 |
| `hermes_cli/skills_hub.py` | Skills Hub 对接（GitHub App JWT 认证，拉取/发布技能） |
| `hermes_cli/bundles.py` | 技能包（bundle）管理 |
| `hermes_cli/cli_commands_mixin.py` | 对话内 `/skills`、`/<skill-name>` 命令处理 |
| `agent/skill_commands.py` | ⭐ 技能斜杠命令注册（/skill 列表、调用） |
| `agent/skill_utils.py` | ⭐ 技能加载/验证/执行核心逻辑 |
| `agent/skill_bundles.py` | ⭐ 多技能打包为可分发单元 |
| `agent/skill_preprocessing.py` | ⭐ SKILL.md 解析入口 |
| `tools/skill_ledger.py` | ⭐ 技能使用统计追踪 |
| `tools/skill_linter.py` | ⭐ SKILL.md 格式与语法检查 |

## 三、架构与代码详解

### 3.1 技能格式（SKILL.md）

每个技能一个目录，核心是 `SKILL.md`，frontmatter 定义元数据：

```yaml
---
name: zw_system-decomposition-with-docs   # 技能名（调用标识）
description: Decompose systems into independent modules...  # 触发判断依据
trigger: User asks to break down / decompose...              # 触发条件
---
# 正文：步骤、命令、陷阱、验证
```

`description` + `trigger` 是 agent 判断「何时加载该技能」的依据——技能匹配发生在每次对话开始（本会话系统提示里的 available_skills 列表即来自这里）。

### 3.2 学习闭环（创建 → 使用 → 改进）

```
复杂任务完成（5+ 工具调用）
  → agent 主动 skill_manage(create) 沉淀技能（写在 agent 的 prompt 指令里）
  → 后续任务命中 description/trigger → 自动加载技能
  → 使用中发现问题 → curator.py 评估 → skill_manage(patch/edit) 改进
```

`curator.py` 是改进环节的引擎：分析技能使用记录，产出改进建议（补步骤/修命令/加陷阱），确认后写回 SKILL.md。这就是 README 说的「self-improving skills」。

### 3.3 技能目录组织（实测）

```
skills/
├── apple/  autonomous-ai-agents/  creative/  devops/  email/
├── github/  media/  mlops/  note-taking/  productivity/
├── research/  smart-home/  social-media/  software-development/  ...
```

分类目录 + `index-cache/`（技能索引缓存，加速加载）。

### 3.4 与 agentskills.io 兼容

`skills_hub.py` 用 GitHub App JWT（PyJWT，pyproject 有注明）对接 agentskills.io 开放标准——内建技能与社区技能同格式，可互导。

### 3.4 设计原因（为什么这么实现）

1. **SKILL.md 纯 Markdown + frontmatter**：技能=文档即代码——零编译、可 diff、可被 LLM 直接读写。选这个格式是为了让「agent 自己创建/修改技能」成为可能（agent 最擅长的就是读写文本）。
2. **description/trigger 触发式加载**：不命中不注入——技能全文只在需要时进入上下文，这是 1000+ 技能文件能共存而不撑爆上下文的唯一办法。
3. **curator 是学习闭环的地基**：创建（skill_manage）→ 使用 → 评估（curator）→ 改进（patch/edit），环上每个环节都有代码支撑，这才是「self-improving」不是口号。
4. **兼容 agentskills.io 开放标准**：格式与社区互通，技能可跨 agent 移植——避免第二次「格式锁定」生态病。
5. **optional-skills 分层**：内建集保持小而精，长尾能力进可选区按需启用——技能库膨胀可控。

## 四、✨ 优点

### 1. 学习闭环是产品级差异化
- 技能不是静态文档：创建/使用/改进三环节都有代码支撑（skill_manage 工具 + curator），「越用越强」可落地。

### 2. 触发式加载省上下文
- 只在 description/trigger 命中时注入技能全文，不命中零开销——上下文成本可控。

### 3. 标准开放格式
- SKILL.md 即 Markdown，agentskills.io 兼容，社区技能可复用，无私有格式锁定。

### 4. 分类 + 索引缓存
- 485 个技能按域分类，`index-cache/` 缓存索引，加载不随技能数线性变慢。

### 5. 可选技能分层
- `optional-skills/` 默认不加载，需要时启用——内建集保持小而精。

## 五、⚠️ 缺点

### 1. 技能质量依赖 agent 自觉
- **具体**：技能创建由 agent 自主触发（prompt 指令驱动），低价值任务也可能沉淀低质量技能。
- **影响**：技能库随时间膨胀，检索噪音增加。
- **绕开**：curator 定期清理 + 用户 review。

### 2. 触发匹配是纯文本启发式
- **具体**：description/trigger 匹配无 embedding 语义检索。
- **影响**：措辞不同的同类任务可能漏触发。

### 3. 技能版本无冲突管理
- **具体**：patch/edit 直接覆盖，无 diff/回滚/冲突提示。
- **影响**：多来源技能同名覆盖时静默丢失。

### 4. 大型技能加载开销
- **具体**：含大量 references/scripts 的技能整包注入，token 占用大。

## 六、🛠️ 优化方向

### 短期（1-2 周）
- **技能质量门槛**：创建时校验「必须有验证步骤/具体命令」，低信息技能拒绝沉淀（对应缺点 1）。
- **改动备份**：patch/edit 前自动存 `.bak`（对应缺点 3）。

### 中期（1-2 月）
- **语义触发**：description 向量化，混合检索（FTS5 + embedding）提升召回（对应缺点 2）。

### 长期（3+ 月）
- **技能运行时按需分页注入**：只注入 frontmatter + 命中章节，references/scripts 按需读取（对应缺点 4）。

## 七、运行/使用示例

```bash
# 浏览已装技能
"H:/ai_project/hermes-repro-venv/Scripts/hermes.exe" skills

# 对话内：列出技能（/skills）、直接调用（/<技能名>）
# 代码层面创建技能（agent 视角）
skill_manage(action='create', name='my-skill', content='# 正文...')
```