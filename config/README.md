# 配置目录

- `api/`：API 服务模板，包括环境变量名、Base URL 和模型名。
- `batch/`：统一 PowerShell 批处理脚本，以及每道题的批处理配置文件。
- `runtime/`：可直接运行的 Freeecode YAML 配置。
- `prompts/`：初始提示词、长周期提示词和论文优化提示词。
- `skills/`：同步给 Claude Code 使用的技能集；默认 runtime 使用 `skills/shumo`。
- `system/`：系统提示词和 `CLAUDE.md` 模板。
- `templates/`：论文和提交材料模板。
