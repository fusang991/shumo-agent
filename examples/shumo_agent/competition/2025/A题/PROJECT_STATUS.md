# 2025 CUMCM A题 项目状态

## 项目概况
- **题目**: 烟幕干扰弹的投放策略
- **进度**: 🟡 第2轮长周期实验进行中 — 30轮闭环
- **最新状态**: 第4/30轮完成 — 优化策略对比 + 自适应两步法推荐
- **本轮完成**: R1(门禁验证) → R2(Q2交叉验证) → R3(遮蔽判据对比) → R4(优化策略对比)
- **核心发现**: 方案A/B最优策略完全不兼容(交叉验证均为0.00s)；粗网格遗漏"尖峰"最优；Q2方案B最优4.90s独立确认
- **上一轮进度**: 已完成运动学模型选择 + Q1-Q5全量重算 + 灵敏度分析 + 风场分析（详见上一周期LONG_CYCLE_SUMMARY.md）
- **本轮新增**: 方案感知Q2搜索器、高精度搜索验证、搜索策略对比、交叉验证、偏差量化

## 求解结果（方案B: 继承水平速度，物理正确模型）

| 问题 | 旧结果(方案A) | 新结果(方案B) | 关键变化 |
|------|--------------|--------------|---------|
| Q1 | 0.00s | **1.45s** | 方案B炸弹继承速度多飞432m，LOS垂距4.75m<10m有效 |
| Q2 | 4.85s | **4.90s** | 角178°速87m/s投放0s起爆2.62s，参数与旧完全不同 |
| Q3 | 4.85s | **4.90s** | 与Q2同(额外弹因相对速度约束无法改善) |
| Q4 | 5.00s | **14.90s** | FY2和FY3在方案B下均可有效遮蔽！ |
| Q5 | 13.85s | **19.55s** | FY3+F1覆盖M1，FY2+FY5覆盖M2 |

## 补充分析结论

### 灵敏度分析（方案B）
- **Q2 (FY1→M1, 178°/87m/s)**: 飞行方向角断崖式敏感 — ±2%→0.00s(完全失效); 速度稳健(±20%→-0.5s); 投放延时因已为0无影响; 起爆延时稳健偏弱(+20%→-2.0s)
- **Q4 FY2 (→M1, 260°/80m/s)**: 所有参数±2%扰动即→0.00s; 仅起爆延时稍有窗口(±5%→部分保留)
- **Q4 FY3 (→M1, 95°/140m/s)**: 角度相对最稳健(+2%仅降0.8s); 投放/速度断崖式敏感
- **Q5 FY2→M2 (225°/102m/s)**: 角度-1%→0.00s(完全失效); 速度-2%→0.00s; 投放±2%在边缘
- **Q5 FY5→M2 (130°/140m/s)**: 极窄窗口; 角度/投放/速度扰动均→0.00s(仅精确值有效)
- **核心结论**: 方案B最优参数普遍呈"尖峰"特性—微小偏差即完全失效，实际应用中需极高精度控制

### 风场影响（方案B）
- **y方向(侧风)破坏性最大**：5m/s侧风+y使Q2遮蔽从4.9s降至2.2s; 侧风-y→0.0s
- **x方向(顺/逆风)影响有限**：±5m/s顺/逆风变化<0.6s
- **FY3→M1最敏感**: 任何y方向侧风(±5m/s)均→0.0s
- **FY2→M2相对最健壮**: 5m/s侧风+y→2.4s, 侧风-y→1.4s(仍有部分遮蔽)
- **侧风下恢复有限**: 重优化可恢复至约50%基线值(如Q2:4.9→2.4s; FY3→M1:5.8→3.3s)

### FY4/FY5几何约束
- FY4距所有导弹LOS在xy平面垂距>1650m，z偏差>580m
- FY5距所有导弹LOS在xy平面垂距>1560m
- 确认几何不可行（1008参数组合搜索+标准evaluate双重验证）

### 相对速度约束
- 导弹300m/s vs 无人机130m/s → 时间窗口仅~13s
- 同机多弹起爆点集中在x方向1.5km范围内，空间重叠严重

## 项目结构

```
competition/2025/A题/
├── problem.md                    # 题面Markdown
├── PROJECT_STATUS.md             # 本文件
├── integration_verify.py         # 集成验证脚本
├── 附件/                         # 原始模板xlsx
│   ├── result1.xlsx
│   ├── result2.xlsx
│   └── result3.xlsx
├── scripts/
│   ├── physics_model.py          # 核心物理模型
│   ├── solve_q2_fast.py          # 快速评估引擎
│   ├── xlsx_writer.py            # xlsx写入工具
│   ├── solve_q1.py               # Q1求解器
│   ├── verify_q1.py              # Q1几何验证
│   ├── solve_q2.py               # Q2优化(旧)
│   ├── solve_q2_fast.py          # Q2快速优化(+Q3-Q5共享)
│   ├── solve_q3.py               # Q3多弹求解
│   ├── solve_q3_enhanced.py      # Q3增强求解(差异化起爆延时)
│   ├── solve_q4.py               # Q4多机求解
│   ├── solve_q5.py               # Q5初步求解
│   ├── solve_q5_final.py         # Q5最终求解
│   ├── sensitivity_analysis.py   # 灵敏度分析(±20%扰动)
│   ├── explore_fy4_fy5.py        # FY4/FY5航线探索(v1)
│   ├── explore_fy4_fy5_v2.py     # FY4/FY5标准evaluate验证
│   ├── wind_analysis.py          # 风场与空气阻力分析
│   └── visualize_scenario.py     # 3D可视化
├── outputs/
│   ├── q1_results.json
│   ├── q2_results.json
│   ├── q2_scan_summary.json
│   ├── q3_results.json
│   ├── q3_enhanced_results.json
│   ├── q4_results.json
│   ├── q5_results.json
│   ├── sensitivity_analysis.json
│   ├── fy4_fy5_exploration.json
│   ├── fy4_fy5_standard_search.json
│   ├── wind_analysis.json
│   ├── result1.xlsx              # Q3输出
│   ├── result2.xlsx              # Q4输出
│   ├── result3.xlsx              # Q5输出
│   ├── figures/                  # 可视化图片
│   │   ├── q2_scene_3d.png
│   │   ├── q1_q2_comparison.png
│   │   └── shielding_timeline.png
│   ├── logs/
│   └── tables/
└── paper/
    ├── cumcmthesis.cls
    ├── main.tex
    ├── main.pdf                  # 10页已编译论文
    ├── metadata.tex
    └── sections/
        ├── abstract.tex
        ├── keywords.tex
        ├── problem_restatement.tex
        ├── problem_analysis.tex
        ├── assumptions.tex
        ├── symbols.tex
        ├── modeling.tex
        ├── results.tex           # 含灵敏度/风场/FY4FY5分析
        └── conclusion.tex        # 含改进方向
```

## 完成度评估（更新于 长周期2 R2）

### 模型选择基础设施（本轮新增）
- **独立验证器**: ✅ `scripts/model_selection/verify_q1_independent.py` — 方案无关、多dt收敛性验证、LOS垂距扫描、反例测试
- **双方案集成验证**: ✅ `integration_verify_v2.py` — 同时验证方案A旧基线和方案B新模型，12组51项检查
- **Q1深度门禁测试**: ✅ 方案A=0.00s, 方案B=1.45s, dt收敛性确认(spread=0.06s), LOS垂距确认(4.72m<10m)
- **反例测试(FY1@90°)**: ✅ 确认两种方案几何本质差异
- **Q2增强交叉验证**: ✅ 方案A/B全网格搜索、高精度验证、交叉验证、搜索策略对比
- **交叉验证结论**: ✅ 方案A/B最优参数互不兼容(互相评估均为0.00s)，旧结果在正确物理下完全无效
- **搜索策略对比**: ✅ 粗网格遗漏尖峰(4.75s vs 真最优4.90s)；推荐步长≤2m/s
- **遮蔽判据全场景对比**: ✅ 判据A(任意点)最保守，Q2差异达0.25-0.30s；边界约25%位置存在分歧
- **优化策略正式对比**: ✅ D(自适应两步法)推荐；A粗网格慢且遗漏；B随机完全失效

### 主问题求解（继承自上一周期）
- **运动学模型选择**: ✅ 方案B(继承水平速度)确认为正确模型，方案A(自由落体)已弃用
- **Q1 求解**: ✅ 方案B下1.45s (vs 旧0.00s)
- **Q2 求解**: ✅ 方案B最优4.90s (vs 旧4.85s)
- **Q3 求解**: ✅ 方案B最优4.90s (vs 旧4.85s)
- **Q4 求解**: ✅ 方案B最优14.90s (vs 旧5.00s) — 重大改善
- **Q5 求解**: ✅ 方案B最优19.55s (vs 旧13.85s) — 重大改善
- **FY4/FY5验证**: ✅ 确认几何不可行(FY4全部0.00s, FY5仅M2:3.60s)
- **结果文件**: ✅ 已生成result1-3.xlsx(方案B)
- **灵敏度分析(方案B)**: ✅ 完成Q2/Q4/Q5关键参数±20%扰动分析
- **风场分析(方案B)**: ✅ 完成4个场景×11种风况分析
- **论文**: ❌ 待更新运动学假设和结果
- **集成验证**: ✅ 51/51通过(integration_verify_v2.py)

## 已知问题（更新于 Round 1）

1. **【关键】运动学假设错误**: `physics_model.py`中`bomb_trajectory()`假设炸弹脱离后无水平速度，与物理规律矛盾。方案B(继承水平速度)为正确模型。
2. **Q1门禁触发**: 方案A→0.00s vs 方案B→1.45s，差异1.45s>0.5s门限。旧结论不可作为最终答案。
3. **所有旧结果待重算**: Q2-Q5旧结果全部基于方案A，需在方案B下重新求解。
4. **可视化中文**: 需安装CJK字体
5. **烟幕扩散**: 未考虑云团膨胀稀释
6. **多导弹同时遮蔽**: 交叉影响未优化

## 输出文件清单

| 文件 | 说明 | 状态 |
|------|------|------|
| `outputs/q1_results.json` | Q1计算结果 (0.00s) | ✓ |
| `outputs/q2_results.json` | Q2最优参数 (4.85s) | ✓ |
| `outputs/q2_scan_summary.json` | Q2网格扫描结果 | ✓ |
| `outputs/q3_results.json` | Q3三弹结果 (4.85s) | ✓ |
| `outputs/q3_enhanced_results.json` | Q3差异化起爆延时搜索 | ✓ |
| `outputs/q4_results.json` | Q4三机结果 (5.00s) | ✓ |
| `outputs/q5_results.json` | Q5全场景结果 (13.85s) | ✓ |
| `outputs/sensitivity_analysis.json` | 灵敏度分析完整数据 | ✓ |
| `outputs/fy4_fy5_exploration.json` | FY4/FY5搜索v1 | ✓ |
| `outputs/fy4_fy5_standard_search.json` | FY4/FY5标准评估搜索 | ✓ |
| `outputs/wind_analysis.json` | 风场分析数据 | ✓ |
| `outputs/result1.xlsx` | Q3输出xlsx | ✓ |
| `outputs/result2.xlsx` | Q4输出xlsx | ✓ |
| `outputs/result3.xlsx` | Q5输出xlsx | ✓ |
| `paper/main.pdf` | 论文 (10页) | ✓ |
