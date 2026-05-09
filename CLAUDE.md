# Shumo Agent 工作区规则

本仓库是一个基于 Claude Code 的全栈数学建模 Agent 工作区。

## 架构

- `src/engine/`：内嵌 Claude Code 运行时。除非启动被阻塞且没有外层配置或包装绕法，否则不要修改引擎内部源码。
- `src/freeecode/`：Python 启动器和胶水层，负责模型接口配置、提示词注入、技能同步、本地工具和引擎启动。
- `src/shumo_agent/`：数学建模 Agent 代码，包括确定性辅助逻辑、求解器、验证器、图工作流和论文工具。
- `config/`：用户运行档案，默认读取 `config/user/` 四件套。
- `system/`：内置批处理脚本、历史配置、提示词、技能、系统提示词和论文模板。
- `competition/current/`：当前赛题工作区，也是 Agent 最终产出的位置。
- `examples/`：历史数模项目、旧赛题产物和回归测试材料。

## 工作规则

数模工作优先使用 `competition/current/`。在建立模型前，应先把 PDF、表格和附件转换为可审计的 Markdown 或中间数据。每个自主轮次应完成：

1. 检查当前题面、代码、结果、论文和未解决问题。
2. 制定本轮具体计划。
3. 修改代码、数据处理、验证、论文或文档。
4. 用脚本、测试、数值检查、编译或一致性检查验证结果。
5. 总结完成内容、剩余风险和下一轮任务。

配置为非交互长周期运行时，不要等待用户确认；只有下一步具有破坏性、不可逆或会删除旧成果时才停止。

## 文档转换

首选命令：

```powershell
freeecode-markitdown <输入文件> --output <输出.md> --overwrite
```

源码回退命令：

```powershell
python .\src\freeecode\tools\markitdown_cli.py <输入文件> --output <输出.md> --overwrite
```
