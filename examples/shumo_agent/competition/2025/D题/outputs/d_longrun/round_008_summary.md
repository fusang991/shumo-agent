# Round 8 Summary (全局第8轮，建模块 Block 2 Round 3/4)

## 本轮完成内容

### 1. PAPER_STORYLINE.md 更新
- 整合 Rounds 6-7 的建模结果
- 更新 Q1-Q4 所有关键数值
  - Q1: 附件1 最大 3117 min / 附件2 最大 4049 min (+32% 重力效应)
  - Q2: 逃生时间 11-17 min (题面速度规则 + 动态水位)
  - Q3: 双源合并，水流时间与 Q1 一致
  - Q4: 逃生与 Q2 一致
- 更新摘要重点数字建议
- 增加"待完善"清单供论文优化块使用

### 2. 旧脚本清理
- `q2_escape.py`: 添加弃用说明，指向 run_pipeline.py
- `q3_q4_model.py`: 添加弃用说明，指向 run_pipeline.py
- 权威管道: 仅有 `run_pipeline.py` 为当前标准入口

### 3. MODEL_SELECTION.md 更新
- R3 状态从 candidate → champion (M2)
- 步行速度规则修正为 4/1/2 m/s
- 已关闭风险标记（重力效应、步行速度、截面积、动态水位）
- 仍开放风险更新（分流系数、逃生窗口过大、R3 参数敏感性）

## 模型状态

| 问题 | Champion | Frozen? | 稳定性评估 |
|------|----------|---------|-----------|
| Q1 | R1(M1)/R3(M2) | 否 (建议 Round 10 后冻结) | 经过 3 轮验证 (Round 4, 6, 7) |
| Q2 | Time-Dependent Dijkstra + 动态水位 | 否 | 经过 2 轮迭代 (Round 6→7) |
| Q3 | R1(M1)/R3(M2) | 否 | 与 Q1 同模型，稳定 |
| Q4 | Time-Dependent Dijkstra + 动态水位 | 否 | 与 Q2 同模型 |

## 文档状态

| 文档 | 状态 | 说明 |
|------|------|------|
| MODEL_SELECTION.md | ✅ 最新 | Round 7 数据 |
| PAPER_STORYLINE.md | ✅ 最新 | Round 7 数据 |
| scoreboard.json | ✅ 最新 | Round 7 |
| 论文 main.tex | ❌ 需更新 | 旧数值 (2-11 min 等) |
| 论文 section/*.tex | ❌ 需更新 | 全篇需整合 R3 + 动态水位 |

## 下轮 (Round 9) 任务

1. 集成验证 + 准备 Round 10 阶段裁判
2. 整理关键结果表 (JSON/xlsx 摘要)
3. 明确下一块（论文优化块）应继续的轮次和任务
