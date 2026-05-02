# Round 77 总结 — Q1-Q4 统一交叉验证框架

## 本轮计划
构建统一 CV 框架，对 Q1-Q4 所有数值结果生成标准化的可复现验证报告，使各问可信度评级有统一的数值验证支撑。

## 方案设计

| 方案 | 描述 | 结论 |
|------|------|------|
| A) K-fold 统一 k=5 | 所有问题固定 k=5 | 拒绝：Q1 LOPO-CV 已更优，Q2 Bootstrap 更适合树模型 |
| B) 留一法+Bootstrap 双层 | LOO + Bootstrap 全覆盖 | 拒绝：计算开销大，对混合效应模型 Bootstrap 收敛困难 |
| **C) 问题特定 CV + 汇总** | **各问用合适方法，标准化输出** | **采纳：Q1 K-fold + FE Bootstrap, Q2 K-fold + Bootstrap, Q3 K-fold C-index, Q4 Bootstrap + K-fold** |

## 产出

`scripts/c100_longrun/q1_q4_unified_cv.py` — 统一 CV 框架脚本

`outputs/c100_longrun/unified_cv_r77.json` — 标准化 CV 报告

## 核心发现

| 问题 | 方法 | 指标 | 数值 | 解读 |
|------|------|------|------|------|
| Q1 | K-fold (k=5) | 条件 R² | **-0.089 ± 0.155** | FE 在新分组上完全不可泛化 |
| Q1 | FE Bootstrap | 系数 CI | **全部不收敛** | 小样本下随机效应模型 Bootstrap 不稳定 |
| Q2 | K-fold (k=5) | 分割点稳定性 | **29 和 37 边界在 4/5 折出现** | CART 分割中等稳定 |
| Q2 | Bootstrap (200x) | R² | **0.127 [0.038, 0.195]** | 有限但真实的预测力 |
| Q3 | K-fold (k=5) | C-index | **0.556 ± 0.027** | **接近随机 (0.5), 个体预测力极弱** |
| Q3 | Bootstrap (200x) | C-index | **0.555 [0.516, 0.571]** | 确认 Cox PH 统计显著但无个体区分力 |
| Q4 | Bootstrap (200x) | Xconc F1 | **0.365 [0.154, 0.412]** | 极宽 CI, 受限于 12 异常样本 |
| Q4 | Bootstrap (200x) | Sens | **0.540 [0.083, 0.917]** | 敏感度极其不稳定 |

**关键元发现**: Q3 Cox PH 的 C-index=0.556（仅比随机好 5%），这是一个重要但此前未量化的限制：统计显著性（LR p=0.00015）不等于个体预测能力。这与 Q1 的"条件 R²=0.89 但不预测新个体"形成了对称的警示。

## 验证
- 脚本运行全部 4 问完成
- 数值一致性检查通过

## 产出
| 文件 | 变更 |
|------|------|
| `scripts/c100_longrun/q1_q4_unified_cv.py` | 新建 — 统一 CV 框架 |
| `outputs/c100_longrun/unified_cv_r77.json` | 新建 — CV 报告 |
| `outputs/c100_longrun/scoreboard.json` | 更新至 R77 |

## 下一轮 (R78)
图表增强：Q1 方差分解圆图、Q3 LC 边界图（Manski bounds 可视化）、Q4 方法比较热力图。同步推进 R79 论文编译和 R80 阶段裁判。
