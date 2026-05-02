# Round 28 Summary (全局第28轮 — Block 10 Modeling Round 3/4)

## 本轮方案

**方案 A**: 更新 PAPER_STORYLINE.md + 运行完整 pipeline 确认 xlsx 一致性 + 完整验证套件。

## 完成内容

### 1. PAPER_STORYLINE.md 更新

- **新增 Block 10 建模章节**：Manning 模型结构校准的动机、关键发现、论文使用建议
- **每问关键验证证据更新**：Q1-Q4 新增 Manning 交叉验证引用
- **摘要/结论数字更新**：59/59 验证、Manning 结构差异 <14%、重力效应 [6.6%, 38.4%]
- 论文使用建议明确指出：R3 为安全侧保守估计，Manning 确认逃生结论不依赖模型结构

### 2. Pipeline 确认

完整 pipeline 运行结果（与 Round 25 完全一致）：
- M1 Q1 max: 3117.51 min ✅
- M2 Q1 max: 4048.50 min ✅ 
- M1 escape: 11.23-16.94 min ✅
- M2 escape: 11.26-16.97 min ✅
- 所有 xlsx 输出正常

### 3. 验证结果

**59/59 通过**，含新增 10 项 Manning 交叉验证。

| 轮次 | 验证项数 | 通过 |
|:----:|:-------:|:---:|
| Round 24 | 49 | 49 |
| Round 27 | 59 | 59 |
| Round 28 | 59 | 59 |

## 模型状态汇总

| 问题 | Champion | Challenger | 状态 |
|:----:|:-------:|:----------:|:----:|
| Q1 | R1(M1)/R3(M2) | Manning(量化结构差异) | frozen |
| Q2 | Time-Dep Dijkstra | — | frozen |
| Q3 | R1(M1)/R3(M2) | Manning(量化结构差异) | frozen |
| Q4 | Time-Dep Dijkstra | — | frozen |

## 下一轮计划

Round 29: 更新 scoreboard.json，生成阶段裁判报告 (Judge Round 30)，Block 10 完整总结。
