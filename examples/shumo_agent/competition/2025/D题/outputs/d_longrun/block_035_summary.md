# Block 35 总结 (Rounds 89-92) — 深度验证与文档建模块

## 基本信息

| 项目 | 值 |
|------|----|
| 全局轮次 | 89-92 |
| Block | 35 |
| 类型 | Modeling — 深度验证与文档 |
| 前一块 | Block 34 (Paper Optimization, Round 88) |
| 下一块 | Block 36 (Paper Optimization, Round 93 起) |

## Block 概览

| 轮次 | 主题 | 核心产出 |
|:----:|------|---------|
| 89 | 方向性分流约束验证 | 级联注水模型实现并对比 +225-469% |
| 90 | 正式模型假设审计 | 22 项假设记录，0 weak evidence |
| 91 | 叙事就绪 rationale | 每问 5 点叙事文档 |
| 92 | 块总结 + 裁判 + scoreboard | 5 轮检查点 CONTINUE |

## 核心发现

### 1. 方向性分流约束 (Round 89)

题面规定："水流向水平巷道和下行巷道平均分流"。当前 R3 仅减缓上行速度（最大 3x 减速）未阻断。

**定量结果 (M2)**:
| 指标 | R3 (champion) | 级联注水 | 差异 |
|------|:------------:|:--------:|:----:|
| 可达节点 | 663/663 | 663/663 | 0% (36 轮级联) |
| 最大到达 (min) | 4048.50 | 13159.66 | +225% |
| 模板均值 (min) | 1355.14 | 7716.69 | +469% |
| 逃生结论 | 全部安全 | 全部安全 | **一致** |

**决策**: R3 保留 champion（安全侧估计）。级联模型为 challenger。

### 2. 模型假设审计 (Round 90)

| 状态 | 数量 |
|------|:----:|
| closed (已关闭) | 11 |
| accepted_approximation (合理近似) | 4 |
| accepted_with_validation (有验证) | 2 |
| acknowledged_limitation (局限) | 4 |
| accepted (接受) | 1 |

**无 weak evidence 未处理假设。**

### 3. 叙事就绪 (Round 91)

每问文档化 5 个叙事要点：核心困难、关键洞察、模型自然性、验证链、评委辩护。

## 模型状态

全部 4 问保持 frozen。无 champion 变更。

## 验证指标

| 指标 | 值 |
|:----|:---:|
| 验证通过 | 78/78 (未新增) |
| 新增挑战模型 | 1 (级联注水模型) |
| 模型变更 | 0 (全部 frozen) |
| 新文档 | 3 (假设审计 JSON + 叙事文档 + 方向性检查 JSON) |
| 阻塞问题 | 0 |

## 本块交付物清单

| 文件 | 路径 |
|------|------|
| 方向性检查结果 | `outputs/d_longrun/directionality_check_round89.json` |
| 级联模型对比 | `outputs/d_longrun/cascade_flood_comparison_round89.json` |
| 假设审计 | `outputs/d_longrun/assumption_audit_round90.json` |
| 叙事文档 | `outputs/d_longrun/narrative_rationale_round91.md` |
| 评分 | `outputs/d_longrun/score_round_090.json` |
| 裁判 | `outputs/d_longrun/judge_round_090.md` |
| 分轮总结 | `outputs/d_longrun/round_089~092_summary.md` |
| 块总结 | `outputs/d_longrun/block_035_summary.md` |
| MODEL_SELECTION.md 更新 | 新增方向性约束风险 #6 + 假设审计表 |
| PAPER_STORYLINE.md 更新 | 新增 Block 35 记录 + 核心困难/洞察强化 |
| scoreboard.json 更新 | round=92, block=35 complete |

## 下一块交接指令

**Block 36: 论文优化 (Paper Optimization)，从 Round 93 开始。**

### 优先事项

1. **§7 局限更新**: 集成方向性约束验证结果。约 1-2 句：
   "水流传播模型采用稳态 Q/A 流速向所有方向传播的重力修正近似。级联注水模型（考虑分流方向约束和逐级向上充填）对比表明该近似使上行节点到达时间被低估 225-469%，但逃生结论不依赖水流时间绝对精度（逃生窗口 18 min << 水流到达时间 160+ min）。"

2. **叙事更新**: `narrative_rationale_round91.md` 中的叙事可直接用于 §3-§5 的"模型建立"段落。

3. **验证计数**: 78/78 不变。无需更新。

4. **假设审计**: 不需要进入论文正文。可作为回应评委质疑的后备材料。

### 文件引用

- 方向性约束验证数据: `outputs/d_longrun/cascade_flood_comparison_round89.json`
- 叙事文档: `outputs/d_longrun/narrative_rationale_round91.md`
