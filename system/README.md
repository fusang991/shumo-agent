# 系统目录

`system/` 放 Shumo Agent 的内置能力，普通用户优先不要改这里。

- `batch/`：统一 PowerShell 批处理脚本，以及历史赛题批处理配置。
- `runtime/`：历史赛题和开发用 Freeecode YAML 配置。
- `prompts/`：历史长周期提示词、论文优化提示词和阶段提示词。
- `skills/`：同步给 Claude Code 使用的技能集；默认用户 runtime 使用 `system/skills/shumo`。
- `instructions/`：系统提示词和 `CLAUDE.md` 模板。
- `templates/`：论文和提交材料模板。

用户入口在 `config/user/`。模型接口配置放在 `config/user/model.yaml`，示例在 `config/example/model.yaml`。
