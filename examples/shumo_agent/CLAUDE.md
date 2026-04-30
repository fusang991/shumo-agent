# Freeecode 数模工作规则

本目录是一个数学建模比赛工作区。Freeecode 只负责启动 Claude CLI、配置模型环境、同步 skills、暴露 CLI 工具和注入通用系统提示词；真正的任务理解、计划、执行、验证和下一步决策由 Claude CLI 自主完成。

## 工作流

每次任务按闭环推进：

1. 阅读 `competition/`、`template/`、`src/` 和当前问题相关文件，先理解题目、数据、约束和交付物。
2. 如遇 PDF、Excel、Word、PPT 等资料，优先调用 MarkItDown CLI 转成 Markdown 后再阅读。
3. 生成建模计划，明确变量、假设、算法、验证方式和论文结构。
4. 自主编写或修改 `src/` 中的建模代码、实验代码和 LaTeX 论文代码。
5. 运行必要的测试、脚本、编译或数据检查来验证结果。
6. 根据验证结果决定下一步，不需要等待人工确认，除非将执行破坏性或不可逆操作。

## 项目结构约定

- `src/`：建模代码、实验脚本、论文 LaTeX 代码。
- `competition/`：比赛题目、附件、规则、数据和转写后的题面。
- `template/`：LaTeX 论文模板、格式规范和优秀范例。
- `skills/`：Freeecode 同步给 Claude Code 的项目 skill。
- `freeecode.config.yaml`：本数模项目的 Freeecode 启动、模型和运行配置。

## 文档转换

Claude 可以通过 Bash 调用以下工具：

```powershell
freeecode-markitdown <input> --output <output.md> --overwrite
```

如果脚本入口未安装，可以使用源码路径形式：

```powershell
python ..\..\freeecode\tools\markitdown_cli.py <input> --output <output.md> --overwrite
```

转换输出路径由 Claude 根据任务自行决定，通常放在源文件旁边或清晰命名的中间产物位置。
