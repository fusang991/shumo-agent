# Shumo Agent 历史示例

这个目录来自早期独立的 `shumo` 项目，保留为 Freeecode 的大型数模集成示例。它比 `examples/` 下的小示例更复杂，因为这里包含真实赛题数据、求解脚本、论文生成、测试和 CLI 工具。

当前根目录已经升级为正式的全栈 Shumo Agent 工作区；新赛题优先使用根目录的 `competition/current/`。本目录主要用于参考历史工程模式和回归测试。

## 内容

- `competition/`：2025 年数模题目材料和本地生成产物。
- `tests/`：求解器、工作流、LLM fallback 和 CLI 包装的回归测试。
- `docs/plan/phase1.md`：早期 baseline 计划和已知缺口。
- `phase2/freeecode.py`：兼容旧目录结构的 Freeecode 启动入口。

当前职责划分：

```text
Freeecode = 长上下文代码 Agent 和决策层
shumo_agent = 确定性的数模后端和命令行工具面
```

## 安装

从仓库根目录安装：

```powershell
uv sync
```

可选文档转换工具使用 Microsoft MarkItDown：

```powershell
uv sync --extra convert
```

如果 PyPI 或代理不可用，主项目仍可在不安装转换扩展的情况下运行测试；只有实际文件转换会报出明确的缺失依赖信息。

## 运行历史示例

```powershell
uv run python -m shumo_agent.runner --year 2025 --problem B题
```

成功时会返回类似摘要：

```json
{
  "run_status": "compiled",
  "errors": []
}
```

## 测试

```powershell
uv run pytest -q examples\shumo_agent\tests
```

## 给 Freeecode 使用的命令行工具

示例项目暴露了内部工具：

```powershell
uv run shumo-file-to-markdown --help
```

示例转换：

```powershell
uv run shumo-file-to-markdown .\examples\shumo_agent\competition\2025\B题\B题.pdf --output .\examples\shumo_agent\competition\2025\B题\problem.md --overwrite
```

Python 中构建工具配置：

```python
from shumo_agent.freeecode_tools import build_freeecode_tools

tools = build_freeecode_tools()
```

## 旧 Phase 2 启动器

旧的自主 Claude Code 工作流入口仍保留在：

```powershell
uv run python .\examples\shumo_agent\phase2\freeecode.py
```

不过正式长周期运行已经迁移到根目录配置：

```powershell
powershell -ExecutionPolicy Bypass -File .\config\batch\run-freeecode-batch.ps1
```

历史配置、提示词和技能已经迁移到 `config/`，新实验不要再在本目录下新增正式配置。

## 说明

- 本目录保留历史生成产物，方便调试和回归。
- 正式新题的输入、结果、论文和提交材料应放在根目录 `competition/current/`。
