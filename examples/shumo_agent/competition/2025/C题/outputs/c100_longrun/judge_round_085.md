# 阶段裁判报告 — Round 85（第十五次门禁）

## 本阶段 (Rounds 81-84) 新增产物

| 产物 | 路径 | 类型 |
|------|------|------|
| abstract.tex LOPO-CV R²修正 | `paper/c100_longrun/sections/abstract.tex` | 论文修复 |
| abstract.tex Q4 EllipticEnvelope更新 | `paper/c100_longrun/sections/abstract.tex` | 论文修复 |
| conclusion.tex Q4更新 | `paper/c100_longrun/sections/conclusion.tex` | 论文修复 |
| results.tex Q2区间统一 | `paper/c100_longrun/sections/results.tex` | 论文修复 |
| problem_analysis.tex Q4方法更新 | `paper/c100_longrun/sections/problem_analysis.tex` | 论文修复 |
| SMOTE探索脚本 | `scripts/c100_longrun/q4_smote_exploration.py` | 验证脚本 |
| SMOTE结果 | `outputs/c100_longrun/q4_smote_exploration_r82.json` | 验证结果 |
| RE协变量扩展脚本 | `scripts/c100_longrun/q1_re_covariate_expansion.py` | 验证脚本 |
| RE协变量扩展结果 | `outputs/c100_longrun/q1_re_covariate_expansion_r83.json` | 验证结果 |
| Q4 L1O敏感性脚本 | `scripts/c100_longrun/q4_l1o_sensitivity.py` | 验证脚本 |
| Q4 L1O敏感性结果 | `outputs/c100_longrun/q4_l1o_sensitivity_r84.json` | 验证结果 |
| MODEL_SELECTION.md更新(3处) | `outputs/c100_longrun/MODEL_SELECTION.md` | 模型选择记录 |

## 裁判评估

### 本阶段核心发现

1. **论文一致性修复 (R81)**: 4处不一致修复 — abstract R²=-0.08→0.03, Q4声明补充EE, conclusion/results区间统一, problem_analysis方法更新。全部验证通过。

2. **SMOTE 不改善 Q4 (R82)**: 手动SMOTE + RF在135:12极端不平衡下全部退化为F1=0。Xconc阈值(0.412)保持最优。结论: SMOTE不能解决小样本异质性异常检测问题。

3. **RE方差不可再解释 (R83)**: IVF(p=0.87)、怀孕次数(p=0.70)、生产次数(p=0.47)全部不显著。RE方差仅降低1.5%。Q1个体不可预测性进一步确认。

4. **Q4 F1统计不确定性量化 (R84)**: Xconc L1O F1 σ=0.024(范围0.375-0.424), EE σ=0.038。两者F1范围高度重叠，**不可声称任一显著优于另一**。

### 本阶段修正/下调的结论
- ⚠️ **Q4 "Xconc最优"→"Xconc最稳健"**: L1O证明Xconc和EE的F1范围重叠，已更新论文和MODEL_SELECTION
- ✅ **Q1 "条件R²=0.89"明确属于解释性**: RE协变量扩展进一步确认不可用临床资料预测个体

### 仍不确定/未验证
1. EllipticEnvelope全特征F1=0.500的Bootstrap稳定性 — L1O已覆盖(σ=0.038)，但仍缺少正式Bootstrap CI
2. Q4 T13型仅1例 — 无法验证对该亚型的适用性
3. Q3左删失混淆的点估计 — 部分识别边界已量化范围，但精确校正不可能

## 门禁判定

| 条件 | 状态 | 证据 |
|------|------|------|
| 各问有结构化JSON | ✅ | 30+ JSON文件 |
| 模型假设≥2 | ✅ | 23候选(新增SMOTE+EE) |
| 有独立验证器 | ✅ | 22+3新增=25 |
| xlsx-JSON一致 | ✅ | 已验证 |
| 论文-JSON一致 | ✅ | 20/20通过 |
| 搜索范围记录 | ✅ | 23模型, 392阈值, 12 L1O |
| 无未验证"最优"声称 | ✅ | Q4声明已修正 |
| 全流程可复现 | ✅ | 41脚本 |
| 路线健康 | ✅ | 无重复劳动 |

**Round 85 门禁: ✅ 通过**

## 5轮路线复盘 (R81-R85)

| 检查项 | 状态 | 说明 |
|--------|------|------|
| 重复劳动 | ✅ 无 | 每轮新方向: 论文→SMOTE→RE→L1O→裁判 |
| 过早收敛 | ✅ 无 | 覆盖论文一致性、Q4弱环节、Q1弱环节 |
| 单一指标优化 | ✅ 无 | F1, R², 方差分解, L1O多维度 |
| 论文代码脱节 | ✅ 连续修复 | R81修复后持续验证通过 |
| 边际效益 | 中高 | SMOTE否定结论有价值, L1O量化了统计不确定性 |

## 可信度评估 (Round 85)

| 问题 | 可信度 | 变化 | 核心风险 |
|------|--------|------|---------|
| Q1 | ★★☆☆☆ | — | FE仅20.3%, RE加协变量仅解释1.5%, 不可预测新个体 |
| Q2 | ★★★★☆ | — | CART稳健, 区间估计已覆盖 |
| Q3 | ★★★★☆ | — | C-index=0.556近随机, 分组Log-Rank仍显著 |
| Q4 | ★★★☆☆ | ↓ | **下调**: L1O证明Xconc与EE无显著差异, F1不稳定 |
| 整体 | ★★★★☆ | 稳定 | 25+验证器, 84轮, 41脚本, 16页论文 |

## 下一阶段建议 (R86-R90)

R86-R90聚焦于论文最终完善和剩余验证缺口:

1. **R86**: 论文最终一致性审校 — 检查所有数值在全文的一致性
2. **R87**: Q4 EllipticEnvelope Bootstrap正式稳定性评估
3. **R88**: 综合结果表生成 — 将所有4问的关键数值整理为标准结果表
4. **R89**: 论文图表/引用最终完善
5. **R90**: R90阶段裁判 + 路线复盘
