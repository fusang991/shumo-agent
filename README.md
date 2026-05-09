# Shumo Agent

## TL;DR

这是一个基于 Claude Code 的数模 Agent：把赛题输入放进 `competition/current/`，配置好模型接口、提示词和批处理参数后，它可以围绕一道数学建模题完成“读题 -> 计划 -> 建模 -> 验证反馈 -> 论文产出”的完整工作流。

底层仍然使用 Claude Code 引擎；本项目主要做数模工作流封装、模型接口接入、技能配置、批处理调度、模型验证和论文产物管理。

## 环境要求

推荐环境：

- Windows 10/11 + PowerShell
- Git
- Python 3.11+
- `uv`，用于管理 Python 环境和运行命令
- Node.js 20+，用于运行内嵌的 Claude Code 引擎
- LaTeX 发行版，例如 TeX Live 或 MiKTeX；建议命令行可直接调用 `xelatex` 或 `latexmk`
- 一个兼容 Anthropic API 形态的模型服务，例如 DeepSeek、DashScope 或你自己的代理服务

可选环境：

- Microsoft MarkItDown 相关依赖，用于把 PDF、Word、Excel、PPT 转成可审计的 Markdown 或中间数据
- Excel/Office 或 LibreOffice，用于人工检查附件和结果表

安装依赖：

```powershell
uv sync
```

如果需要文档转换能力：

```powershell
uv sync --extra convert
```

## 亮点

- 从题目到论文的全栈数模 Agent：题面转换、数据读取、模型设计、求解脚本、验证器、图表、LaTeX 论文和提交材料都放在同一套工作流中。
- 模型接口可自由接入：接口密钥环境变量、基础地址、模型名、小模型名统一放在根目录 `model.yaml`，不需要改源码。
- 完整闭环：每段内部跑 10 个会话；默认批处理为 10 段，共 100 个会话。每段都能继续读取历史产物，避免从头重复。
- 强验证机制：通过 `MODEL_SELECTION.md`、`PAPER_STORYLINE.md`、`scoreboard.json`、阶段裁判报告和独立验证脚本，把“做了什么”和“为什么可信”留下证据。
- 图表友好：数模论文默认鼓励使用信息密度高、可复现、彩色但克制的图表，让关键模型结论能被评委快速读出来。
- 引擎边界清晰：`src/engine/` 尽量保持 Claude Code 原样，数模逻辑、提示词、技能和批处理都在外层组织。

## 快速开始与配置

### 1. 配置模型接口

默认运行配置使用 DeepSeek。先在当前 PowerShell 中设置接口密钥：

```powershell
$env:deepseek_api="你的 key"
```

如果换成其他服务，只需要改根目录 `model.yaml`：

```yaml
provider: deepseek

# 二选一：
# 推荐：真实 key 放环境变量，这里只写环境变量名。
api_key_env: deepseek_api
# 或者临时明文写入，但不要提交真实 key。
# api_key: "sk-..."

base_url: https://api.deepseek.com/anthropic
model: deepseek-v4-flash
small_fast_model: deepseek-v4-flash
```

真实 key 推荐放到环境变量里，不建议写进仓库。

### 2. 放入赛题材料

当前赛题工作区是：

```text
competition/current/
```

建议放入：

- 题面 PDF
- 附件 Excel、CSV、图片或其他数据
- 转换后的 `problem.md`
- 运行过程中生成的 `scripts/`、`outputs/`、`paper/`
- 最终提交材料

PDF 转 Markdown 示例：

```powershell
uv run freeecode-markitdown .\competition\current\2026_MCM_Problem_B.pdf --output .\competition\current\problem.md --overwrite
```

### 3. 配置一道新题

通常只需要改这几类文件：

- `competition/current/`：放入新题题面、附件和当前产物。
- `model.yaml`：配置模型接口、模型名和接口密钥环境变量。
- `config/runtime/*.yaml`：配置工作目录、技能目录、每个会话的轮数、初始提示词。
- `config/prompts/shumo/phase2/*.txt`：写本题的长周期提示词，规定读题、建模、验证、论文和输出目录。
- `config/batch/*.json`：配置批处理文件名、日志目录、总段数、每段会话数，以及每段调用哪些运行配置。
- `config/skills/shumo/`：放数模专用技能，例如问题框定、目标函数、裁判审稿、论文润色。
- `config/templates/shumo/`：放论文模板、格式规范和提交模板。

图表风格这类“比赛表达偏好”建议放在 `config/skills/shumo/`，尤其是 `shumo` 和 `paper-polish` 两个 skill 中。系统提示词只保留全局边界和长期稳定规则；彩色图、caption 写法、图表审稿标准更适合由 skill 控制，后续也方便按不同比赛或题型调整。

默认当前题的配置是：

```text
config/runtime/mcm2026b.longrun.yaml
config/prompts/shumo/phase2/mcm2026b_longrun.txt
config/batch/mcm2026b.longrun.json
```

### 4. 先试运行

试运行只打印将要启动的 Claude Code 命令，不调用模型：

```powershell
uv run freeecode --config .\config\runtime\mcm2026b.longrun.yaml --dry-run
```

批处理试运行：

```powershell
powershell -ExecutionPolicy Bypass -File .\config\batch\run-freeecode-batch.ps1 -Segments 1 -DryRun
```

### 5. 跑一个 10 会话分段

```powershell
uv run freeecode --config .\config\runtime\mcm2026b.longrun.yaml
```

### 6. 跑完整 10 段

默认一键命令：

```powershell
powershell -ExecutionPolicy Bypass -File .\config\batch\run-freeecode-batch.ps1
```

换题时只换批处理配置文件：

```powershell
powershell -ExecutionPolicy Bypass -File .\config\batch\run-freeecode-batch.ps1 -ConfigFile .\config\batch\c100.longrun.json
powershell -ExecutionPolicy Bypass -File .\config\batch\run-freeecode-batch.ps1 -ConfigFile .\config\batch\d.longrun.json
```

## 目录说明

```text
src/
  engine/          Claude Code 引擎层，尽量不改内部源码
  freeecode/       Python 启动器、模型接口配置、技能同步、命令行桥接
  shumo_agent/     数模 Agent 后端、求解器、验证器、论文工具

config/
  batch/           统一批处理脚本和不同赛题的批处理配置
  prompts/         长周期提示词、论文优化提示词
  runtime/         可直接运行的 Freeecode YAML 配置
  skills/          同步给 Claude Code 使用的技能集
  system/          系统提示词和 CLAUDE.md 模板
  templates/       论文模板、格式规范和提交模板

competition/
  current/         当前赛题工作区和最终产出目录
  rules-*.pdf      比赛规则、论文格式等参考文件

examples/
  shumo_agent/     历史数模案例、旧赛题产物和回归测试材料

model.yaml          全局模型接口配置
```

## Python 接口

也可以在 Python 中直接调用 Freeecode：

```python
from freeecode import AgentContext, FreeecodeAgent

agent = FreeecodeAgent(
    name="shumo-planner",
    system_prompt="你是一个数学建模 agent，请返回简洁可执行的计划。",
)

result = agent.run(
    "读取当前赛题工作区，并给出下一步建模建议。",
    context=AgentContext(cwd="."),
)
print(result.output)
```

## 引擎边界

`src/engine/` 是内嵌的 Claude Code 运行时。优先通过 `config/`、提示词、技能、工作目录、模型接口配置和外层 Python 胶水层影响行为；除非启动被阻塞且没有外部绕法，否则不要修改 `src/engine/src/`。
