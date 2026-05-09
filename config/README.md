# 配置目录

- `batch/`：统一 PowerShell 批处理脚本，以及每道题的批处理配置文件。
- `runtime/`：可直接运行的 Freeecode YAML 配置。
- `prompts/`：初始提示词、长周期提示词和论文优化提示词。
- `skills/`：同步给 Claude Code 使用的技能集；默认 runtime 使用 `skills/shumo`。
- `system/`：系统提示词和 `CLAUDE.md` 模板。
- `templates/`：论文和提交材料模板。

模型接口统一放在仓库根目录 `model.yaml`，不要在 runtime 配置里重复写。
