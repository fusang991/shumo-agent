# Block 10 Summary (Rounds 26-29) — Manning α 物理校准 + 模型结构不确定性量化

## 概述

本块是长周期实验中的第 10 段，固定为 4 轮建模块。Block 9（Round 25）完成论文优化后，Block 10 聚焦于 R3 重力模型的 α 参数物理校准和模型结构不确定性量化。

## 各轮完成工作

| 全局轮次 | 类型 | 完成内容 |
|:-------:|:----:|---------|
| Round 26 | 建模 | Manning 物理水流模型实现 + 初始对比（R3 vs Manning 结构差异发现） |
| Round 27 | 建模 | MODEL_SELECTION.md 更新 + verification.py 扩展（49→59 项） |
| Round 28 | 建模 | PAPER_STORYLINE.md 更新 + Pipeline 确认 + 完整验证 |
| Round 29 | 建模 | Scoreboard 更新 + 阶段裁判报告 + Block 总结 |

## 核心成果

### 1. Manning 物理水流模型

基于 Manning 明渠均匀流公式搭建 challenger 模型：
- **v = (1/n) · R^(2/3) · S^(1/2)**
- n=0.040（岩石巷道典型糙率），R=0.857m（4m×3m 水力半径）
- 下坡：Manning 流速（0.1% 坡度即 42.7 m/min，远快于基础 2.5 m/min）
- 上坡：受阻流速（最大 6.7x 减速）

### 2. R3 vs Manning 结构差异

| 方面 | R3 | Manning |
|------|:--:|:-------:|
| 下坡 | L_eff = L / √(S/S_ref) | v = (1/n)·R^(2/3)·S^(1/2) |
| 上坡 | L_eff × min(3, 1+S/S_ref) | v_base × max(0.15, 1-S/0.03) |
| 对称性 | 基本对称 | 高度不对称 |
| M2 最大时间 | 4048 min | 3264 min |
| 重力效应 | +29.9% | +6.6% |
| 与 R3 差异 | 基准 | -19.4% |

**关键结论**: R3 α=1.0 是对逃生时间最保守（安全侧）的模型。不存在单一 α 能使 R3 精确匹配 Manning（结构差异不可参数化）。

### 3. 风险关闭

- **α 参数物理校准**: Round 26 关闭。Manning 对比表明重力效应实际在 [6.6%, 38.4%] 之间，R3 的 +29.9% 是安全侧保守估计。
- **模型结构不确定性**: 新增量化。R3 vs Manning max 差异 ~14%，分流差异 <2.5%，整体模型结构不确定性有界。

### 4. 验证扩展

| 指标 | Block 9 (Round 25) | Block 10 (Round 29) | 变化 |
|------|:------------------:|:-------------------:|:----:|
| 验证项数 | 51 | 59 | +8 |
| 验证类型 | 12 | 13 | +Manning |
| 模型假设计数 | 6 | 7 | +Manning |

## 当前模型状态

| 问题 | Champion | Challenger | 状态 |
|:----:|:--------:|:----------:|:----:|
| Q1 | R1(M1)/R3(M2) | R2(volume BFS), Manning(物理) | frozen |
| Q2 | Time-Dep Dijkstra | — | frozen |
| Q3 | R1(M1)/R3(M2) | R2(volume BFS), Manning(物理) | frozen |
| Q4 | Time-Dep Dijkstra | — | frozen |

## 仍存在的问题（不影响最终结果）

1. §6.2/§6.3 表格未移至附录（论文改动属于下一论文块）
2. §8 结论仍为清单式（论文改动）
3. §7 次级灾害讨论仍为定性（无额外数据）
4. Manning 校准未改变任何数值结果或逃生结论（这是稳健性验证，不是模型改进）

## 本块输出文件清单

**新增脚本：**
- `scripts/d_longrun/manning_calibration.py` — Manning 物理模型 + R3 校准

**新增/更新文档：**
- `MODEL_SELECTION.md` — 新增 Manning 校准章节
- `PAPER_STORYLINE.md` — 新增 Block 10 叙事章节

**新增分轮记录：**
- `outputs/d_longrun/round_026_summary.md` — Round 26 总结
- `outputs/d_longrun/round_027_summary.md` — Round 27 总结
- `outputs/d_longrun/round_028_summary.md` — Round 28 总结
- `outputs/d_longrun/round_029_summary.md` — Round 29 总结（本文件）
- `outputs/d_longrun/block_010_summary.md` — Block 10 总体总结（本文件）

**评分和裁判：**
- `outputs/d_longrun/verification_round_027.json` — 59/59
- `outputs/d_longrun/verification_round_028.json` — 59/59
- `outputs/d_longrun/verification_round_029.json` — 59/59
- `outputs/d_longrun/score_round_029.json` — Block 10 评分
- `outputs/d_longrun/judge_round_029.md` — 阶段裁判报告
- `outputs/d_longrun/scoreboard.json` — 更新至 Round 29

**结果数据：**
- `outputs/d_longrun/manning_calibration_results.json` — Manning 对比详细结果
- `outputs/d_longrun/pipeline_results_alpha1.00.json` — 标准管线结果

## 下一块建议

**Block 11（论文优化块，Round 30）** — 根据裁判报告：
1. **P0**: 将 §6.2/§6.3 表格移至附录
2. **P1**: 将 Manning 结构不确定性集成到 §6（1-2 句）
3. **P2**: 更新摘要重力效应为 [6.6%, 38.4%]
4. **P3**: 结论从清单式改为叙事式
5. **P4**: 运行最终完整验证套件 + LaTeX 编译

**连续参数**: `scoreboard.round = 29`, `scoreboard.round_type = modeling`。下一块（Block 11）应从 Round 30 继续。
