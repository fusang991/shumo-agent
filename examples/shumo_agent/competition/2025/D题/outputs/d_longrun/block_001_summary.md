# Block 1 Summary (建模块，全局 Round 1-4)

## 本块完成情况

| 全局轮次 | 类型 | 完成内容 | 状态 |
|---------|------|---------|------|
| Round 1 | 建模 | 题面理解、数据加载、Q1 水流模型 (R1/R2/R3 比较)、MODEL_SELECTION.md | ✓ |
| Round 2 | 建模 | Q2 逃生路径（R1 time-dependent Dijkstra） | ✓ |
| Round 3 | 建模 | Q3 水流（B1/B2 水源）、Q4 逃生路径 | ✓ |
| Round 4 | 建模 | 集成验证 (34/34)、阶段裁判、论文主线 | ✓ |

## 产出文件清单

### 核心文档
- `MODEL_SELECTION.md` — 模型选择记录（3 条主路线、5 个模型假设）
- `PAPER_STORYLINE.md` — 论文主线草稿
- `scoreboard.json` — 评分板 (round=4)

### 建模脚本
- `scripts/d_longrun/data_reader.py` — 数据加载
- `scripts/d_longrun/q1_water_flow.py` — Q1 水流模型（3 种路线）
- `scripts/d_longrun/q2_escape.py` — Q2 逃生路径
- `scripts/d_longrun/q3_q4_model.py` — Q3/Q4 模型
- `scripts/d_longrun/verification.py` — 验证脚本

### 结果文件
- `outputs/d_longrun/q1_result1-1_output.xlsx`, `q1_result1-2_output.xlsx`
- `outputs/d_longrun/q2_result2-*_worker*.xlsx` (6 个文件)
- `outputs/d_longrun/q3_result3-1_output.xlsx`, `q3_result3-2_output.xlsx`
- `outputs/d_longrun/q4_result4-*_worker*.xlsx` (6 个文件)

### 分轮记录
- `round_001_summary.md`, `round_004_summary.md`
- `judge_round_004.md`
- `verification_round_004.json`

## 模型状态

| 问题 | Champion | 是否 Frozen | 门禁通过 |
|------|----------|-------------|---------|
| Q1 | R1 (Dijkstra) | 否 | 是 (验证 34/34) |
| Q2 | Time-Dependent Dijkstra | 否 | 是 |
| Q3 | R1 (Dijkstra) | 否 | 是 |
| Q4 | Time-Dependent Dijkstra | 否 | 是 |

## 关键风险

1. **重力效应缺失** — 附件2 输出未使用 R3 重力修正
2. **逃生模型过于乐观** — 所有结果均显示逃生轻易成功
3. **参数未校准** — 截面积 12m²、步行速度 1.5m/s 均为估计值
4. **题面理解不完整** — PDF 仅部分解码

## 下一块应继续的轮次

**最新 scoreboard.round = 4，下一块应从 Round 5 继续。**

推荐优先事项：
1. 对截面积 A = 4, 8, 12, 16 m² 做敏感性分析
2. 在附件2 上实施 R3 重力修正模型并更新 Q1/Q3 结果
3. 用"水深 > 0.3m"替代"完全充满"作为通行判据
4. 整合所有结果为论文初稿
