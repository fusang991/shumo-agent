# Round 6 Summary (全局第6轮，建模块 Block 2 Round 1/4)

## 本轮方案比较 (Brainstorming)

**核心矛盾**: 附件1 (平面, Z=10) 和附件2 (三维, Z范围 0-71.5m) 在当前 R1 模型下得到几乎相同的到达时间。

| 方案 | 策略 | 评价 |
|------|------|------|
| **A: 改良坡度修正模型 (采纳)** | Manning 公式: v ∝ sqrt(slope)，下坡加速/上坡减速 | 物理依据明确，实现简单，已有 R3 基础 |
| B: 总水头驱动传播 | Bernoulli 原理，水从高水头向低水头优先 | 理论优美但附加复杂度无法验证 |
| C: 流量分配+能量耗散 | 节点流量平衡+沿程损失 | 参数过多，overkill |

## 本轮完成内容

### 1. R3 重力修正模型改良
- **物理升级**: 使用 Manning 明渠流原理 (`v ∝ sqrt(slope)`)
  - 下坡: 有效长度 = L / sqrt(slope/ref_slope)，速度提升
  - 上坡: 有效长度 = L × min(3.0, 1 + slope/ref_slope)，阻力增加
  - 平坦: 无修正，等价于 R1
- **代码**: `scripts/d_longrun/q1_water_flow.py` — `compute_water_arrival_with_gravity()` 更新

### 2. 统一建模管线
- **新建**: `scripts/d_longrun/run_pipeline.py`
  - 自动感知矿井类型: Mine 1 (平面) → R1, Mine 2 (三维) → R3
  - 使用题目给出的出口坐标，而非 degree-1 节点
  - 生成 Q1-Q4 所有 xlsx 结果
  - 同时保存 JSON 摘要供验证

### 3. 验证强化
- **更新**: `scripts/d_longrun/verification.py`
  - 重力模型单调性检查使用有效距离（而非图距离）
  - 新增重力效应量化检查 (M2/M1 比率 > 10%)
  - 新增逃生安全性检查 (所有工人逃离时间 < 最早水流到达时间)
- **结果**: 45/45 验证通过

### 4. 关键结果对比

| 指标 | Round 5 (R1 for both) | Round 6 (R1/R3 per mine) | 变化 |
|------|----------------------|--------------------------|------|
| M1 Q1 最大到达时间 | ~3038 min | 3118 min (+80 min) | 增加初始偏移计算 |
| M2 Q1 最大到达时间 | ~3038 min | **4049 min** | **+33% 重力效应** |
| M1 逃生时间 | 2-11 min | 30-45 min | 使用题目出口坐标 |
| M2 逃生时间 | 2-11 min | 30-45 min | 使用题目出口坐标 |
| 验证通过 | 34/34 | **45/45** | 验证更全面 |

### 5. 模型状态更新
- **Champion 变更**: 从"R1 全题"变为"按矿井选择"
  - 附件1 (平面): R1 Dijkstra
  - 附件2 (三维): R3 重力修正
- **晋级理由**: R3 在 Mine 2 上产生了 32% 的差异化结果，同时 Mine 1 不受影响
- R2 (体积 BFS) 仍为 challenger，提供物理上界参考

## 评估与验证

| 检查项 | 结果 | 说明 |
|--------|------|------|
| 单调性 (有效距离) | 0/975 违规 | 使用重力量效距离检查 |
| 源节点最小时间 | 通过 | 所有模型 |
| 重力效应 | 通过 | M2/M1 比率 1.32 > 1.10 |
| 逃生安全 | 通过 | 所有工人逃生 < 最早水到达 |
| 出口可达性 | 通过 | 所有出口可达 |
| 文件完整性 | 通过 | 所有 Q1-Q4 xlsx 存在 |
| 集成验证 | 45/45 通过 | |

## 本轮产物

### 新增/修改文件
| 文件 | 类型 | 说明 |
|------|------|------|
| `scripts/d_longrun/run_pipeline.py` | **新增** | 统一建模管线 |
| `scripts/d_longrun/q1_water_flow.py` | 修改 | R3 重力模型改良 |
| `scripts/d_longrun/verification.py` | 修改 | 重力 + 逃生验证 |
| `outputs/d_longrun/q1_result1-1_output.xlsx` | **重生成** | Mine1 Q1 (R1) |
| `outputs/d_longrun/q1_result1-2_output.xlsx` | **重生成** | Mine2 Q1 (R3 重力) |
| `outputs/d_longrun/q2_result2-1/2_worker*.xlsx` | **重生成** | Q2 逃生 (新出口) |
| `outputs/d_longrun/q3_result3-1/2_output.xlsx` | **重生成** | Q3 双源水流 |
| `outputs/d_longrun/q4_result4-1/2_worker*.xlsx` | **重生成** | Q4 逃生 |
| `outputs/d_longrun/pipeline_results.json` | **新增** | 管线摘要 |
| `outputs/d_longrun/verification_round_006.json` | **新增** | 验证报告 |
| `outputs/d_longrun/round_006_summary.md` | **新增** | 本文件 |
| `outputs/d_longrun/scoreboard.json` | 更新 | round=6 |
| `MODEL_SELECTION.md` | 更新 | R3 晋级 champion (M2) |

## 仍未解决的问题

1. **论文未更新**: 需在论文优化块更新 §3-Q1, §4-Q2, §5-Q3/Q4 的数值
2. **截面积工程依据**: 需要矿业工程规范支撑 12 m² 合理性
3. **步行速度敏感性**: v=1.0, 1.5, 2.0 m/s 三种情景
4. **动态水位模型**: 从二进制安全/不安全变为渐进淹没判据
5. **出口选择争议**: 使用题目坐标 vs degree-1 节点的结果差异需论证

## 下一轮 (Round 7) 建议

1. 对截面积 A 做工程文献调研，为 12 m² 提供依据
2. 步行速度敏感性分析 (v = 1.0, 1.5, 2.0 m/s)
3. 动态水位模型：水在巷道中渐进上升，逃生窗口更精确
4. 开始更新 PAPER_STORYLINE.md 反映 R3 结果
