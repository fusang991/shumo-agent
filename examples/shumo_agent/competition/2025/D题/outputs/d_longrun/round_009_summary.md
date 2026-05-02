# Round 9 Summary (全局第9轮，建模块 Block 2 Round 4/4)

## 本轮完成内容

### 1. 集成验证
- **最终验证**: 45/45 全部通过
- **检查覆盖**: 单调性、源节点、重力效应、逃生安全、出口可达、文件完整性
- **结果保存**: `verification_round_009.json`

### 2. 关键结果编译
- **JSON 摘要**: `block_002_final_results.json`
- 包含 Q1-Q4 所有关键数值
- 含逃生时间、路径长度、安全状态

### 3. Escape xlsx 格式修复
- 出口行 (Row 9, Col 5) 现在记录了总逃生时间
- 之前该列为空，导致 xlsx 中丢失关键信息
- Example: M1 W1 escape=14.85 min 现在正确写入

### 4. 文档全面更新
| 文档 | 状态 |
|------|------|
| MODEL_SELECTION.md | ✅ Round 7 最新 |
| PAPER_STORYLINE.md | ✅ Round 8 最新 |
| scoreboard.json | ✅ Round 9 |
| old scripts | ✅ 弃用标注 |
| key results JSON | ✅ block_002_final_results.json |

---

## Block 2 (建模块) 完成总结

### 本块完成: 全局 Round 6-9 (4 轮建模)

| 轮次 | 重点 | 关键产出 |
|------|------|---------|
| Round 6 | R3 重力修正模型 | Manning 公式改良，Mine 2 最大时间 +32% |
| Round 7 | 逃生模型增强 | 题面速度规则 (4/1/2 m/s) + 动态水位 |
| Round 8 | 文档更新 + 清理 | PAPER_STORYLINE.md, 旧脚本弃用 |
| Round 9 | 集成验证 + 交接 | 45/45 通过, 关键结果 JSON |

### 相比 Round 5 (本块开始前) 的改进

| 指标 | Round 5 状态 | Round 9 状态 | 改进 |
|------|-------------|-------------|------|
| 重力效应 | 缺失 (论文 §7 列为局限) | ✅ 实现, M2 比 M1 +32% | 核心物理机制 |
| 步行速度 | 固定 1.5 m/s | ✅ 题面规则 (4/1/2 m/s) | 严格遵循题面 |
| 水位判据 | 二值安全/不安全 | ✅ 动态 0.3m 渐进淹没 | 更精确 |
| 出口选择 | degree-1 节点 | ✅ 题面给定坐标 | 正确匹配问题 |
| 验证 | 34/34 | ✅ 45/45 | 更多检查项 |
| 模型选择 | R1 全题 | ✅ R1(M1)/R3(M2) | 按矿井差异化 |

### 最终模型冠军

| 问题 | Champion | 核心思想 |
|------|----------|---------|
| Q1 | R1(M1) / R3(M2) | M1: Dijkstra; M2: Manning 重力修正 |
| Q2 | Time-Dependent Dijkstra + 动态水位 | 题面速度 + 渐进淹没 |
| Q3 | 同 Q1 (双源合并) | 取较早到达时间 |
| Q4 | 同 Q2 (Q3 水流数据) | 同逃生模型 |

### 最终关键数值

| 指标 | Mine 1 (平面) | Mine 2 (三维) |
|------|--------------|--------------|
| Q1 最大到达时间 | 3117.51 min | 4048.50 min (+32%) |
| Q1 平均到达时间 | 1184.86 min | 1354.29 min |
| Q2 逃生时间 | 11.23-16.94 min | 11.26-16.97 min |
| Q3 最大到达时间 | 3046.97 min | 4048.50 min |
| Q4 逃生时间 | 11.23-16.94 min | 11.26-16.97 min |

### 验证摘要
- 验证通过率: **45/45** (100%)
- 所有工人安全逃生
- 所有出口可达
- 重力效应量化: M2/M1 最大时间比率 = 1.324

---

## 下一步：论文优化块 (Block 3, Round 10-13)

### 最新 scoreboard.round = 9
**下一块应从 Round 10 开始。**

### 论文优化块 (Round 10-13) 任务清单

1. **§3 (Q1 水流模型) 更新**:
   - 加入 R3 重力模型描述 (Manning 公式)
   - 加入 M1 vs M2 结果对比表 (3118 vs 4049 min, +32%)
   - 更新截面积说明: 题面已给 4m×3m

2. **§4 (Q2 逃生路径) 更新**:
   - 替换逃生时间: 旧 2-11 min → 新 11-17 min
   - 加入动态水位模型描述
   - 加入步行速度规则说明 (4/1/2 m/s)
   - 说明出口选择依据

3. **§5 (Q3/Q4) 更新**:
   - 更新数值匹配 Q3/Q4 结果
   - 说明双源合并策略

4. **§6 (验证) 更新**:
   - 加入重力效应验证 (M2/M1 比率)
   - 加入动态水位验证

5. **§7 (局限) 更新**:
   - 移除"重力效应缺失" (已修复)
   - 加入 R3 参数 (gravity_strength) 敏感性分析需求
   - 保留分流系数未知的局限

### 模型冻结建议
- Q1 模型 (R1/R3) 已连续通过 3 轮验证，**建议 Round 10 后冻结 Q1 champion**
- Q2 模型经过 2 轮迭代，建议 Round 11 后再决定冻结

### 本块产出文件清单

**核心文档**
- `MODEL_SELECTION.md` — 全面更新 (Round 7)
- `PAPER_STORYLINE.md` — 全面更新 (Round 8)
- `scoreboard.json` — round=9, block=2
- `block_002_key_results.json` — R1 vs R3 对比
- `block_002_final_results.json` — 完整 Q1-Q4 结果

**建模脚本 (权威)**
- `scripts/d_longrun/run_pipeline.py` — 统一建模管线 (仅此脚本)
- `scripts/d_longrun/q1_water_flow.py` — R1/R2/R3 模型 (管线依赖)
- `scripts/d_longrun/data_reader.py` — 数据加载
- `scripts/d_longrun/verification.py` — 验证 (45 项)

**结果 xlsx (19 个文件)**
- 7 Q1 xlsx 文件 (包含两矿井节点/巷道时间)
- 12 Q2/Q4 xlsx 文件 (包含逃生路径和时间)
- Excel 模板格式遵循附件3

**分轮记录**
- `round_006_summary.md` ~ `round_009_summary.md`
- `verification_round_006.json`
