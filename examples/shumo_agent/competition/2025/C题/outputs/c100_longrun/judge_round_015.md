# 阶段裁判报告 — Round 15（第三次门禁）

## 本阶段 (Rounds 11-15) 新增的可验证产物

| 产物 | 路径 | 状态 |
|------|------|------|
| 论文图表 6 张 | `paper/c100_longrun/figures/fig1~6` | ✓ Round 11 |
| CART 分割点稳定性分析 | `sensitivity_analysis_q2.json` | ✓ Round 12 |
| 左删失假设敏感性 (5种) | `sensitivity_analysis_q2.json` | ✓ Round 12 |
| 女胎非整倍体类型画像 | `q4_type_specific_analysis.json` | ✓ Round 13 |
| 早期轨迹验证 | `q1_early_trajectory_validation.json` | ✓ Round 14 |
| 左删失修正模型 (Q2) | `q2_corrected_leftcensoring.json` | ✓ Round 15 |
| score_round_005.json | `outputs/c100_longrun/score_round_005.json` | ✓ 补充 |
| score_round_010.json | `outputs/c100_longrun/score_round_010.json` | ✓ 补充 |
| Round 12-15 总结 | `round_012~015_summary.md` | ✓ 4 轮 |

## Round 12 阻塞问题逐项检查

| 阻塞项 | 状态 | 解决证据 |
|--------|------|---------|
| CART 39.2 分割点不可靠 | ✓ 标记 | Bootstrap 仅 4-5% 复现, 建议合并 [37.1, 46.7) |
| 10w=0 外推假设未验证 | ❌ **不可修复** | 实际数据验证: 系统性低估 -2.28w (mean bias) |

## 哪些结论被增强

1. **CART 37 分割点稳健** (87.5% bootstrap 复现) ✅
2. **CART 29 分割点中等稳健** (40.5% ±1.0内) ✅
3. **Xconc 是女胎异常最强判别特征** (T18 d=-1.35, T13 d=-1.29) ✅
4. **女胎异常类型有不同Z值模式** (T13T18: ZX d=-4.49) — 表明不同类型需要不同诊断策略 ✅

## 哪些结论被推翻 ❌

1. ❌ **"10w=0 外推假设可接受"** (Round 12 结论) ← Round 14 推翻
   - 实际验证: 100% 低估, mean bias = -2.28w, RMSE = 2.93w
   - 隐含增长率 0.0116/w 与实际 0.0036/w 相差 3.2x
   - Round 12 敏感性分析仅测试了 Y(10w)=0.01/0.02, 未对比实际轨迹数据
   
2. ❌ **"Q2 中位达标 11.6w"** 需要修正为区间 [11.6, 12.8]w

## 仍未充分验证的结果

1. ⚠️ **Q4 One-Class SVM 泛化能力**: 17 异常样本不足以评估
2. ⚠️ **阶梯风险函数 (1/2/3)**: 等距假设无临床依据
3. ⚠️ **增长率外推 (growth-based)**: 来自非左删失孕妇的中位增长率 0.0036/w 可能不适用于左删失群体

## 路线评估

### 当前路线
- 已验证 CART 分割点结构稳健 (depth=2)
- 10w=0 外推被证伪 → 需改用区间估计
- 女胎异常判定应以 Xconc 为主要特征

### 阻塞判断
**本次门禁：✅ 有条件的通过**

10w=0 外推被证伪是重要发现, 但 Q2/Q3 结果和论文中的对应数值需要更新为区间估计。旧结果 (Round 5) 标注为已失效。

### 建议 (Rounds 16-25)
1. **紧急**: 更新论文中的 Q2/Q3 达标时间数字为区间估计
2. Q3 多因素模型改用区间估计 (上下界分别建模)
3. 重新评估女胎异常判定的 Xconc 阈值+Z值组合
4. Round 20 路线复盘: 检查是否陷入重复劳动
