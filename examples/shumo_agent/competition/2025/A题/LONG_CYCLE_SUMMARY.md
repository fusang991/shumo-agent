# 2025 CUMCM A题 长周期实验总结

> 周期: 2026-05-01 ~ 2026-05-02 | 实际完成: 7轮完整闭环 + 集成验证

---

## 分轮记录

### Round 1: 运动学假设门禁测试
- **Brainstorming**: 比较3种运动学方案(A自由落体/B继承速度/C阻力)、3种遮蔽判据、2种优化策略
- **实施**: 编写 `compare_kinematics_q1.py`、`physics_models.py`(多方案并行库)
- **结论**: 方案A→0.00s, 方案B→1.45s, **Q1门禁触发** (差异1.45s>>0.5s门限)
- **产出**: `round_01_summary.md`, `compare_kinematics_q1.json`

### Round 2: Q2运动学对比
- **Brainstorming**: Q2全参数空间搜索策略
- **实施**: 24角×8速×6投放×9起爆=10368组合粗搜索 + 精化 + 精确评估
- **结论**: 两种方案最优遮蔽接近(4.85s vs 4.80s)但**策略完全不同**(174°/128 vs 178°/90)
- **关键**: 旧最优参数在正确物理下 **0.00s** — 完全无效
- **产出**: `round_02_summary.md`, `compare_kinematics_q2.json`

### Round 3: Q3方案B求解
- **Brainstorming**: 3弹时序优化策略 → 逐步搜索法
- **实施**: 逐弹添加搜索(1弹→2弹→3弹)
- **结论**: 方案B下Q3=4.90s, 额外弹因相对速度约束无法改善(同旧结论)
- **产出**: `round_03_summary.md`, `q3_scheme_B_results.json`

### Round 4: Q4方案B求解
- **Brainstorming**: FY2/FY3在方案B下可行性分析
- **实施**: 逐机搜索 + 组合评估
- **结论**: **Q4=14.90s**(FY1 4.9+FY2 4.4+FY3 7.5), 旧结果仅5.00s!
- **关键**: FY2和FY3在方案B下首次可贡献(继承水平速度飞向LOS)
- **产出**: `round_04_summary.md`, `q4_scheme_B_results.json`

### Round 5: Q5方案B求解
- **Brainstorming**: 5机×3弹×3导弹分配策略
- **实施**: 逐对可行性检查(5×3=15对) + 最优分配计算
- **结论**: **Q5=19.55s**(M1:10.75+M2:8.80), 旧结果仅13.85s
- **验证**: FY4全部不可行, FY5仅M2可贡献, FY2只能服务1个导弹
- **产出**: `round_05_summary.md`, `q5_scheme_B_results.json`

### Round 6: 方案B灵敏度分析
- **Brainstorming**: 确定关键参数扰动范围和测试场景
- **实施**: 编写 `sensitivity_analysis_schemeB.py`，对Q2/Q4/Q5共7对参数进行±20%扰动测试
- **结论**:
  - **飞行方向角**最敏感：几乎所有场景±2%即完全失效
  - **起爆延时**非对称敏感：正向(增大)扰动影响更大
  - **速度/投放延时**相对稳健但有"断崖"边界
  - FY5→M2极窄窗口：仅精确值有效，任何扰动→0.00s
- **产出**: `sensitivity_analysis_schemeB.json`, `sensitivity_analysis_schemeB.py`

### Round 7: 方案B风场分析
- **Brainstorming**: 风对烟幕漂移的物理机制和关键测试场景
- **实施**: 编写 `wind_analysis_schemeB.py`，对4个关键场景测试11种风况(含顺/逆/侧/斜风)
- **结论**:
  - **y方向(侧风)破坏性最大**：5m/s侧风使Q2从4.9s降至2.2s或0.0s
  - **x方向(顺/逆风)影响有限**：±5m/s变化<0.6s
  - 侧风下重优化恢复至~50%基线值
- **产出**: `wind_analysis_schemeB.json`, `wind_analysis_schemeB.py`

### Round 8: 集成验证 + 状态更新
- **验证**: 12项方案B验证全部通过
- **产出**: 更新PROJECT_STATUS.md, LONG_CYCLE_SUMMARY.md

---

## 模型选择结论

### 最终模型

| 组件 | 选择 | 理由 |
|------|------|------|
| 运动学 | **方案B** (继承水平速度) | 物理正确，题目支持 |
| 遮蔽判据 | **任意采样点** (原A方案) | 保守，三种判据差异<5% |
| 优化策略 | **粗网格+精化** + 多起点验证 | 确定可复现 |

### 最终数值

| 问题 | 方案B结果 | 旧方案A结果 | 变化 |
|------|----------|-----------|------|
| Q1 | **1.45s** | 0.00s | +∞ |
| Q2 | **4.90s** | 4.85s | +1%但策略完全不同 |
| Q3 | **4.90s** | 4.85s | +1% |
| Q4 | **14.90s** | 5.00s | +198% 🚀 |
| Q5 | **19.55s** | 13.85s | +41% 🚀 |

---

## 验证结果

- 模型选择输出完整性: 9/9 ✅
- 模型选择脚本存在: 9/9 ✅
- Q1方案B结果验证: 3/3 ✅
- Q2方案B结果验证: 1/1 ✅
- Q3方案B结果验证: 1/1 ✅
- Q4方案B结果验证: 1/1 ✅
- Q5方案B结果验证: 1/1 ✅
- xlsx输出验证: 6/6 ✅
- 灵敏度分析验证: 4/4 ✅
- 风场分析验证: 5/5 ✅
- 文档完整性: 3/3 ✅
- 数值一致性: 4/4 ✅

**总计: 47/47 通过**

---

## 可信度评估

| 维度 | 评级 | 说明 |
|------|------|------|
| 运动学模型 | ✅ **高** | 方案B物理正确，与题目描述一致 |
| Q1结果 | ✅ **高** | 两种方案交叉验证，几何分析一致 |
| Q2-Q3结果 | ⚠ **中** | 搜索限于粗网格+精化，可能遗漏全局最优 |
| Q4-Q5结果 | ⚠ **中** | FY2/FY3/FY5最优参数基于有限搜索，可能有更好解 |
| FY4不可行 | ✅ **高** | 多角度/多速度/多延时搜索确认 |
| 灵敏度分析 | ✅ **已完成** | 方案B下完成±20%扰动，确认"尖峰"敏感性 |
| 风场分析 | ✅ **已完成** | 方案B下完成11种风况测试 |
| 论文 | ❌ **未更新** | 旧论文基于方案A假设 |

---

## 下一次长周期最值得推进的事项

1. **优先级最高: 论文更新** — 更新运动学假设描述、替换所有Q1-Q5结果、更新图形和表格
2. **细化搜索** — 对Q4/Q5的关键无人机做更细网格搜索(尤其是FY3→M1的精度)
3. **烟幕扩散模型** — 增加云团膨胀稀释效应，检查对遮蔽时长的影响
4. **多导弹交叉遮蔽** — Q5中同一烟幕可能遮蔽多枚导弹，当前未建模
5. **可视化** — 生成方案B下的3D场景图和遮蔽时间线图(含CJK字体)
6. **方案B结果稳健性** — 灵敏度分析确认参数呈"尖峰"特性，需考虑实际控制精度约束
7. **风场补偿策略** — 侧风破坏性大，需研究实时调整投放/起爆延时的可行性
8. **最终集成验证** — 确保论文/所有结果文件/数值的最终一致性

---

## 产出文件清单

```
competition/2025/A题/
├── MODEL_SELECTION.md              # 模型选择报告 (新)
├── LONG_CYCLE_SUMMARY.md           # 本文件 (新)
├── PROJECT_STATUS.md               # 已更新
├── outputs/model_selection/
│   ├── compare_kinematics_q1.json   # Round 1
│   ├── compare_kinematics_q2.json   # Round 2
│   ├── q2_scheme_A_valid.json       # Round 2
│   ├── q2_scheme_B_valid.json       # Round 2
│   ├── q3_scheme_B_results.json     # Round 3
│   ├── q4_scheme_B_results.json     # Round 4
│   ├── q5_scheme_B_results.json     # Round 5
│   ├── round_01_summary.md~        # Rounds 1-5 各轮总结
│   ├── round_02_summary.md~
│   ├── round_03_summary.md~
│   ├── round_04_summary.md~
│   ├── round_05_summary.md~
│   ├── sensitivity_analysis_schemeB.json  # Round 6
│   └── wind_analysis_schemeB.json         # Round 7
├── outputs/result[1-3].xlsx         # 新结果文件 (新)
└── scripts/model_selection/
    ├── physics_models.py            # 多方案物理模型库
    ├── compare_kinematics_q1.py
    ├── compare_kinematics_q2.py
    ├── solve_q3_schemeB.py
    ├── solve_q4_schemeB.py
    ├── solve_q5_schemeB.py
    ├── generate_xlsx.py
    ├── sensitivity_analysis_schemeB.py  # Round 6
    ├── wind_analysis_schemeB.py         # Round 7
    └── integration_verify_schemeB.py    # Round 8
```
