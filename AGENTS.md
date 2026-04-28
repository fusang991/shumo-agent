# AGENTS.md

## 项目目的

这个项目现在是 Freeecode：一个以 Claude Code 源码作为 `engine/` 嵌入层的本地 code agent 项目。当前工作的核心目标是：尽可能不要修改 `engine/` 内部代码，尽量保持 Claude Code 引擎原模原样，只通过安装依赖、配置环境、生成临时构建产物和外层 Python 胶水层等方式把项目跑起来。

除非确实遇到无法绕过的启动阻塞，否则不要直接修改 `engine/src/` 等内部源码目录。若必须修改，应先说明原因、影响范围和替代方案。

## 项目结果

最终期望结果是：

- 可以在配置文件中自由设置 LLM API 相关参数，例如 API Key、Base URL、模型名等。
- 配置完成后，可以用一句命令行启动项目。
- 可以通过 `freeecode.py` 在 Python 项目中快速配置并调用本地 code agent。
- 启动命令应尽量简单、稳定、可重复，例如通过 `npm start` 或项目约定的单条命令运行。

## 工作原则

- 默认假设 Claude Code engine 已经足够强，Freeecode 只做外层包装和编排，不重写 agent loop、上下文机制、工具机制或 skill 机制。
- 优先通过 prompt、cwd、settings、agents、plugins、skills、CLAUDE.md 等 Claude Code 原生入口影响行为，而不是修改 `engine/src/`。
- 优先阅读并使用项目已有文档、脚本和配置。
- 优先生成临时目录或构建产物，例如 `engine/build-src/`、`engine/dist/`，避免污染原始源码。
- 不要为了快速跑通而随意改业务逻辑、核心源码或隐藏问题。
- 如果需要新增配置文件或启动脚本，应保持改动最小，并清楚说明用途。



每次回答完问题都要 git add和commit
