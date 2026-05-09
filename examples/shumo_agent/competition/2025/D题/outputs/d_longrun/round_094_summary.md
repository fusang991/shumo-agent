# Round 94 Summary — Block 37 (Modeling), Round 1/4

## 本轮目标
Block 36→37 过渡 + 气体扩散定量模型 + 全量验证

## 理解当前状态
- Round 93: Block 36 (paper_optimization) §7.2方向性约束集成 + §7.3反斜杠修复
- 全部 4 问 frozen, 验证 78/78, 审计 74/74, 管线可重复 28/28
- 当前论文 §7 局限: 有毒气体(A22)仅定性提及，未定量分析
- 现有 `GasHazardConstraint`: GAS_DELAY_FACTOR=1.5 (气体=水的1.5倍)，物理不正确

## 内部方案比较 (Brainstorming)

| 方案 | 描述 | 风险 | 估算工作量 |
|------|------|------|-----------|
| A: 气体扩散定量模型 | 独立气体传播模型，7种通风速度场景 | 气体参数未校准，可能过于推测 | 1.5-2轮 |
| B: 深度验证冲刺 | 不新增模型，仅加强验证 | 低风险，递减收益 | 0.5轮/轮 |
| C: 概率安全因子 | 10000样本MC，从确定性"全部安全"到概率P(safe) | 与已有MC(500样本)重叠 | 1-2轮 |

**采纳**: 方案 A(气体模型) + B(深度验证)混合。气体模型解决唯一无定量分析的局限(A22)，验证确保门禁通过。

## 计划实施
1. ✅ 完成 Block 36 → Block 37 过渡 (scoreboard更新)
2. ✅ 调用 problem-framing (当前建模块开始)
3. ✅ 设计并实现气体扩散定量模型 (`gas_dispersion_model.py`)
4. ✅ 运行全量验证 (新增4项气体检查)
5. ✅ 更新 MODEL_SELECTION.md 和 scoreboard

## 实施细节
- **gas_dispersion_model.py**: 独立气体传播模型，7种通风速度场景(0.1-10 m/s + 水耦合参考)
- **与现有模型差异**: 气体在空气中独立传播(非水的1.5倍)，使用相同Dijkstra网络但不同传播速度
- **验证更新**: verification.py 新增4项气体扩散检查

## 核心发现
1. **全部场景全部工人安全**: 所有气体速度下(0.1-10 m/s)，6/6工人成功到达出口
2. **临界通风速度 0.5 m/s**: ≥0.5 m/s时气体可能在逃生过程中到达某些巷道段
3. **慢扩散完全安全 (0.1 m/s)**: 气体到达时间远大于逃生时间(66-382 min vs 11-17 min)
4. **现有1.5×水耦合模型低估风险**: 该模型未捕捉独立气体扩散的潜在危害
5. **保守估计**: 零浓度阈值假设，实际风险低于模型估计

## 验证结果
- 验证计数: 78 → **82/82** (新增4项气体扩散检查)
- 新增验证项:
  - `GasDispersion_all_workers_safe_across_scenarios`: ✅
  - `GasDispersion_slow_diffusion_no_hazard`: ✅
  - `GasDispersion_weak_ventilation_hazard_limited`: ✅
  - `GasDispersion_water_coupled_reference_safe`: ✅
- 全部82项通过，0失败

## 模型状态
- 所有4问保持 **frozen** (气体分析不改变水流或逃生模型)
- `gas_dispersion_model.py`: **challenger** (量化A22局限)
- 模型状态: Q1 frozen, Q2 frozen, Q3 frozen, Q4 frozen

## 下一轮建议 (Round 95)
- 5轮检查点: 生成 score_round_095.json + judge_round_095.md
- 10轮路线复盘 (Rounds 85-95): 检查是否有方向漂移、重复劳动
- 运行 adversarial-judge skill
