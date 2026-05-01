# 第一阶段计划

## 摘要

第一阶段目标是做出一个面向 `2025 B题` 的单题 LangGraph 闭环系统。系统输入不是 PDF，而是人工通过 MinerU 等方式预处理后的 `markdown` 题面和附件数据；系统输出是基于固定 LaTeX 模板生成的、可编译的论文草稿。第一阶段只覆盖 `B题` 的前两问，不做 PDF 直读、多题泛化、多模态输入或开放式 ReAct。

## 实现方案

### 输入与输出约定

- 输入采用单题工作目录，至少包含：
  - `problem.md`
  - `attachments/`，存放 `xlsx` 等附件
- 输出采用单题产物目录，至少包含：
  - `results.json`，作为论文中数值、图表、表格引用的唯一结果源
  - 图表和日志产物目录
  - `paper.tex` 和编译后的 PDF
- 第一阶段不接入 MinerU；系统默认上游已经把 PDF 转成结构较稳定的 markdown。

### 论文产出策略

- 使用固定主模板 `paper.tex`，主模板负责导言区、宏包、统一格式和章节装配。
- 大模型不得修改主模板、导言区或宏包配置。
- 大模型只生成章节内容，章节按独立文件组织，至少包括：
  - 摘要
  - 问题重述
  - 问题分析
  - 模型假设
  - 符号说明
  - 模型建立
  - 结果分析
  - 结论
- 图、表、关键数值和路径由程序根据 `results.json` 回填；大模型只负责解释性文本，不直接负责复杂表格、浮动体和最终数值填写。

### LangGraph 第一版工作流

- `problem_parser`
  - 读取 `problem.md`
  - 提取题目背景、子问题、附件说明、输出要求
- `task_planner`
  - 仅针对 `B题` 前两问生成求解计划
  - 明确哪些步骤需要 Python 计算
- `python_solver`
  - 在已安装当前项目的 `uv run python` 环境下运行 Python
  - 读取附件 `xlsx`
  - 产出计算结果、图表和日志
- `result_formatter`
  - 将求解结果整理成统一的 `results.json`
- `section_writer`
  - 读取题目信息和 `results.json`
  - 生成各章节内容文件
- `paper_builder`
  - 组装主模板与章节内容，生成 `paper.tex`
- `latex_compiler`
  - 调用 LaTeX 编译论文，输出 PDF 和编译日志

### 迭代与收敛策略

- 第一阶段采用有限迭代，不做开放式 ReAct。
- 仅允许两类自动回退：
  - `python_solver -> result_formatter/checker -> python_solver`
  - `latex_compiler -> compile_checker -> section_writer`
- 每条回边最多重试 2 次。
- 第一阶段禁止根据运行结果自动切换整套建模路线，禁止无限制自我反思和整篇论文重写。

## 重要接口与结构

- 单题输入目录约定：
  - `competition/2025/B题/problem.md`
  - `competition/2025/B题/附件/`
- 单题输出目录约定：
  - `competition/2025/B题/outputs/`
- `results.json` 至少包含：
  - 题目编号
  - 子问题编号
  - 关键参数
  - 计算结果
  - 图表路径
  - 表格路径
  - 误差/可靠性分析摘要
  - 运行日志摘要
- 官方安装命令：
  - `uv sync --dev`
- 官方测试命令：
  - `uv run pytest -q`
- 官方运行命令：
  - `uv run python -m shumo_agent.runner --year 2025 --problem B题`
- 代码执行统一使用 `uv run ...`，不依赖手动激活环境，也不将 `PYTHONPATH=src` 作为日常标准用法。
- LaTeX 编译统一使用本机 `xelatex`。

## 测试与验收

- 能正确读取 `problem.md` 并提取 `B题` 的全部子问题和附件说明。
- 能针对前两问生成明确的求解计划。
- 能读取 `xlsx` 附件并完成真实计算。
- 能产出 `results.json`，且字段完整、可被论文节点消费。
- 能生成章节内容文件和 `paper.tex`。
- `paper.tex` 能成功编译为 PDF。
- 论文中的关键数字、图表引用和结论必须来自真实计算结果，不允许空写或与结果不一致。

## 已完成的 baseline 收口项

以下原计划中的缺口已在当前 solver 实现中完成收口：

- **方法裁决逻辑**：已实现多指标裁决（周期残差、全谱残差、跨角度一致性、prior 敏感性），通过 gate_flags 机制自动检测并回退。
- **全谱级残差**：已实现基于线性代理模型的全谱拟合误差评价，纳入 method_comparison 和 failure_criteria。
- **异常区间识别**：已实现基于稳健残差的异常波段检测与剔除机制，excluded_fraction 阈值控制稳定。
- **方法角色定义**：已在代码中固化 official_method / fallback_method / supporting_comparator 三种角色。

## 当前 baseline 完成状态

以下原计划中的未完成项已在后续迭代中完成收口：

### ✅ 论文论证质量改进（已完成）

- `LocalLLMService.build_sections()` 的模板已重写，消除 abstract、results、conclusion 间的机械重复：
  - **abstract**: 精简为执行摘要，聚焦核心数值与方法概述。
  - **results**: 重构叙事结构，新增"数据处理与周期估计"整合解读、"方法对比与选择论证"（含方法回退的明确物理原因）、"可靠性评估"独立段落。
  - **conclusion**: 改为评价式总结，新增"工作评价与改进方向"元评估段落，局限性更具针对性和可操作性。

### ✅ 方法角色表述澄清（已完成）

- 论文章节中已增加明确的方法选择论证段落，说明 joint_hybrid_period 因 prior 敏感性未通过门禁而回退到 fft_period_only，并阐述了这一决策对结果解释的影响——厚度估计可信（跨角度一致性验证了物理自洽性）、折射率受先验牵引需注意不确定性边界。

### ✅ 问题 3 求解（已完成）

- Q3 多光束干涉分析已完整实现：
  - 基于 Airy 公式建立 Fabry-Perot 多光束干涉模型
  - 设计四指标综合检测判据（谐波含量、频谱复杂度、周期一致性、条纹轮廓峰度）
  - 硅晶圆片（附件 3、4）检测到多光束干涉，Airy 函数拟合收敛
  - SiC 晶圆片（附件 1、2）中多光束干涉效应评估为可忽略
  - Q3 结果已集成到论文各章节

### ⚠️ 当前剩余问题

- `LocalLLMService.build_sections()` 仍使用硬编码模板（而非 LLM 生成），这是第一阶段的架构决策，非缺陷。若后续需要更强的内容灵活性，可启用 `SHUMO_ENABLE_QWEN_SECTION_WRITER` 切换到 QwenLLMService。

## 关键假设

- 上游人工负责 PDF 到 markdown 的转换，markdown 质量足以支持稳定解析。
- 第一阶段只做 `2025 B题`，且只覆盖前两问。
- 论文模板由人工维护，系统只做内容填充，不负责模板设计。
- `competition/` 按题目实例组织，论文与结果产物均绑定到具体题目目录下。
