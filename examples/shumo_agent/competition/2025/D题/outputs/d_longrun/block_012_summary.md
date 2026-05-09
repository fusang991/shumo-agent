# Block 12 Summary (Rounds 31-34) — Multi-Constraint Framework + Boundary Analysis

## 块概要

Block 12 是第 4 个建模块（10 轮分段中的前 4 轮），聚焦于解决两个已知瓶颈：
1. 次级灾害仅定性讨论 → 实现理论化多约束逃生框架
2. 安全边际未量化 → 临界流量扫描 + 脆弱性排序

## 完成轮次

| 全局轮次 | 类型 | 主题 | 关键产出 |
|:-------:|:----:|------|---------|
| 31 | modeling | 多约束逃生框架 | `multi_constraint_escape.py` + 门禁测试通过 |
| 32 | modeling | 边界条件映射 | `boundary_analysis.py` + 安全因子 14-33x |
| 33 | modeling | 论文证据编译 | PAPER_STORYLINE.md + MODEL_SELECTION.md 更新 + 验证 59/59 |
| 34 | modeling | 仲裁评审 + 块总结 | Adversarial judge + scoreboard + block summary |

**本块实际完成轮数**: 4/4 ✅

## 关键数值

| 指标 | 值 | 说明 |
|------|:--:|------|
| 门禁测试通过 | 6/6 精确匹配 | 多约束框架复现 frozen Q2/Q4 |
| M1 临界 Q | ~996 m³/min | 安全因子 **33x** |
| M2 临界 Q | ~425 m³/min | 安全因子 **14x** |
| 最脆弱工人 | M2 W3 | 安全边际 **11 min (2x)** |
| 理论气体约束影响 | 无 | 气体到达 >> 逃生完成 |
| 理论结构约束影响 | 无 | 坍塌到达 >> 逃生完成 |
| 水源接近度影响 | 无 | 即使原位也能逃（替代路径） |
| frozen 验证 | 59/59 | 全部通过 |

## 模型状态摘要

- **frozen**: Q1/Q3 (R1(M1)/R3(M2)), Q2/Q4 (Time-Dependent Dijkstra) — 不变
- **challenger**: R2, Manning — 不变
- **candidate 新增**: 多约束逃生框架 — 扩展性工具
- **rejected**: 无

## 已关闭风险

1. **次级灾害仅定性讨论** (Round 31): 实现理论化气体/结构约束并通过验证，逃生结论跨约束稳健
2. **安全边际未量化** (Round 32): 临界 Q 扫描提供精确安全因子 (14-33x) 和脆弱性排序

## 仍不确定的问题

1. **Manning 结构差异 19.4%**: 属于模型结构不确定性，非可消除误差
2. **附录编号规范**: cumcmthesis 模板兼容性需在论文块中确认

## 下一块建议

**Block 13 (Paper Optimization, Rounds 34-35 +)**:
- **P0**: 将"安全因子 14-33x"和"最脆弱工人 11 min 边际"写入 §6
- **P1**: 新增 §6.9 边界条件分析段（1-2 句 + 关键数值）
- **P2**: §7 局限更新——"次级灾害仅定性" → "理论约束框架确认逃生结论跨约束稳健"
- **P3**: 可在 §6.9 中引用多约束框架验证结果
- **P4**: 运行完整验证 + LaTeX 编译检查
- **可选**: 考虑增加 2 项验证检查（多约束门禁 1 项 + 临界 Q 合理性 1 项），使验证数从 59 增加到 61

## 接续参数

```
scoreboard.round = 33
scoreboard.round_type = modeling
scoreboard.block = 12
next_block = 13
next_round = 34
next_round_type = paper_optimization
```

## Block 12 文件清单

**新增代码**:
- `scripts/d_longrun/multi_constraint_escape.py` — 多约束逃生框架
- `scripts/d_longrun/boundary_analysis.py` — 边界条件分析

**新增数据**:
- `outputs/d_longrun/multi_constraint_results_round31.json`
- `outputs/d_longrun/boundary_analysis_round32.json`
- `outputs/d_longrun/verification_round_033.json` (59/59)
- `outputs/d_longrun/score_round_033.json`

**新增报告**:
- `outputs/d_longrun/round_031_summary.md` 至 `round_034_summary.md`
- `outputs/d_longrun/judge_round_033.md`

**更新文档**:
- `PAPER_STORYLINE.md` — 新增 Block 12 章节
- `MODEL_SELECTION.md` — 新增 Block 12 章节
- `outputs/d_longrun/scoreboard.json` — 更新至 Round 33
