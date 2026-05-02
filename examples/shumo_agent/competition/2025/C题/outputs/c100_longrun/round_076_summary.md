# Round 76 总结 — 论文更新：Q1 FE/RE 方差分解

## 本轮计划
将 Round 71-72 的 Q1 方差分解结果（FE=20.3%, RE=82.3%）写入论文 results.tex 和 modeling.tex，解除 judge_round_075 标记的"论文-JSON 一致性 ⚠️"阻塞项。

## 变更内容

### results.tex Q1 结果段
原文本仅提及 LOPO-CV R²=-0.08 和 83.1% 准确率，更新后包含：
- 方差分解：FE 20.3%, RE 82.3%（非正交，合计 113.6%）
- RE 截距 SD=0.029（Y 均值 0.077 的 37.6%）
- RE vs BMI Pearson r=-0.14 (p=0.02)
- LOPO-CV FE R²=0.03（原报 -0.08 精算修正）
- 非线性替代 R²≤0.088
- 4% 阈值准确率 86.6%（敏感度 100%、特异度 0%）
- 结论：Q1 定位为解释性模型

### modeling.tex Q1 验证子节
原文本仅 3 行指标，更新后扩展为完整段落式结构：
- 模型对比行：A2 新增方差分解标注
- 方差分解小节：Var(FE)=0.000228, Var(RE)=0.000924, Var(res)=0.000124
- LOPO-CV 小节：FE R²=0.03, RMSE=0.033, MAE=0.027, 分类准确率 86.6%
- 非线性替代小节：RF/Poly 最高 R²=0.088
- 综合结论段

### scoreboard.json 更新
- round: 75 → 76
- paper_json_note: 更新为 "论文更新至Round 76: Q1 FE/RE方差分解..."
- gate_note: 更新阻塞状态
- next_phase_suggestions: 推进 R77-R80

## 验证
- LaTeX 编译通过：14 页，无错误
- 数值一致性检查：所有 paper 数值与 JSON 精确匹配

## 产出
| 文件 | 变更 |
|------|------|
| `paper/c100_longrun/sections/results.tex` | Q1 结果段更新 |
| `paper/c100_longrun/sections/modeling.tex` | Q1 验证子节更新 |
| `outputs/c100_longrun/scoreboard.json` | R76 状态更新 |

## 下一轮 (R77)
开始交叉验证框架构建：统一 CV 标准，对 Q1-Q4 数值结果生成可复现的验证报告。同步推进图表增强（Q1 方差分解圆图、Q3 LC 边界图）。
