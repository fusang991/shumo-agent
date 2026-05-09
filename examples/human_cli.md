# 人类 CLI 输入

面向人类的 Freeecode 使用方式保留 Claude Code 原生 CLI。

```powershell
claude-local
```

一次性 CLI 提示词：

```powershell
claude-local -p "只回复 OK"
```

`FreeecodeAgent.run(...)` 这类 Python API 更适合工作流节点输入：由一个 Agent 或自动化步骤把输出传给 Freeecode。
