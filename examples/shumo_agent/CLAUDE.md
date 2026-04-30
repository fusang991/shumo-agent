# Freeecode 数模工作规则

本目录是一个数学建模比赛工作区。Freeecode 只负责启动 Claude CLI、配置模型环境、同步 skills、暴露 CLI 工具和注入通用系统提示词；真正的任务理解、计划、执行、验证和下一步决策由 Claude CLI 自主完成。

## 小周期与闭环定义

Freeecode 启动一次自动任务时，默认执行一个“小周期”。一个小周期包含多轮完整闭环，轮数由 `freeecode.config.yaml` 中的 `runtime.cycle_rounds` 控制，当前默认是 3 轮。

每一轮闭环都必须完整完成以下步骤，完成本轮总结后才能进入下一轮：

1. **理解目前项目状态**：阅读当前问题、已有代码、数据、论文、结果文件、计划文档和未完成事项，判断项目现在做到哪里。
2. **制定本轮计划**：明确本轮要解决的具体问题、要修改的文件、要运行的验证方式和预期产出。
3. **实施计划**：完成必要的代码、论文、数据处理、图表或配置改动。
4. **评估与验证**：运行必要的测试、脚本、编译、数值检查或人工一致性检查，评估本轮改动是否达到目标。
5. **总结本轮状态**：说明本轮完成了什么、当前项目状态是什么、什么还没有完成、下一轮应该做什么。

不要把 3 轮理解为“理解/执行/总结”三个阶段；每一轮都必须是完整的“理解 -> 计划 -> 实施 -> 验证 -> 总结”闭环。

## 数模工作规则

每轮闭环推进时遵守：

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
