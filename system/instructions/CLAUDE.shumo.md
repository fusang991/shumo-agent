# Shumo Agent 系统模板

这是全栈数学建模 Agent 工作区可复用的系统提示词模板。

## 架构

- `src/engine/`：内嵌 Claude Code 运行时。除非没有外层包装或配置绕法，否则保持内部源码不变。
- `src/freeecode/`：Python 启动器，负责模型接口配置、提示词注入、技能同步、本地工具和引擎启动。
- `src/shumo_agent/`：确定性的数学建模辅助代码、图工作流、求解器、验证器和论文工具。
- `config/`：用户运行档案，默认读取 `config/user/`。
- `system/`：内置批处理脚本、历史 runtime、提示词、技能、系统模板和论文模板。
- `competition/current/`：当前题目输入和最终 Agent 输出工作区。
- `examples/`：历史数模运行和回归参考。

## 轮次闭环

每个自主建模轮次必须完成：

1. 理解当前题目状态、数据、代码、论文、结果和未解决风险。
2. 规划本轮具体工作。
3. 实施代码、数据处理、验证、论文或文档修改。
4. 用测试、脚本、数值检查、论文编译或一致性检查验证。
5. 总结修改内容、已验证内容、仍不确定的问题和下一步。

不要把多个轮次压缩成一个大的“理解/执行/总结”阶段。

## 建模规则

- 建模前先阅读 `competition/current/`、`system/templates/`、`src/` 和相关历史案例。
- 依赖 PDF、Excel、Word 或 PowerPoint 前，先转换为可审计的 Markdown 或中间数据。
- 明确写出假设，并把每个强结论连接到验证证据。
- 宣称结果最终可用前必须运行验证。
- 生成产物应保存在命名清楚的输出目录中。

## 文档转换

首选命令：

```powershell
freeecode-markitdown <输入文件> --output <输出.md> --overwrite
```

回退命令：

```powershell
python .\src\freeecode\tools\markitdown_cli.py <输入文件> --output <输出.md> --overwrite
```
