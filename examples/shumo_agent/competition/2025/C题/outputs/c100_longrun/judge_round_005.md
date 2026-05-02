# 阶段裁判报告 — Round 5

## 本阶段新增的可验证产物

| 产物 | 路径 | 状态 |
|------|------|------|
| 题面 Markdown | `problem.md` | ✓ 已验证 |
| 数据说明 | `attachment.md` | ✓ 已验证 |
| 数据画像 | `data_profile.py` | ✓ 运行通过 |
| Q1 基线模型 | `q1_baseline_comparison.json` | ✓ 两步法 vs OLS |
| Q1 增强混合效应模型 | `q1_enhanced_comparison.json` | ✓ A1/A2/C 三方案 |
| Q1 拟合图 | `figures/q1_enhanced_fit.png` | ✓ 已生成 |
| 数据质量检查 | `data_quality_check.py` | ✓ 运行通过 |
| 独立验证器 (LOPO-CV) | `independent_verifier.py` | ✓ R² = -0.08 (关键发现) |
| Q2 基线模型 | `q2_baseline_comparison.json` | ✓ CART vs 临床分组 |
| Q2 精化模型 | `q2_results.json` | ✓ 含左删失处理 |
| Scoreboard | `scoreboard.json` | ✓ 初始版本 |

## 哪些结论被增强

1. **混合效应模型 (A2)** 的固定效应显著（BMI p=0.021, 孕周² p<0.001）
2. **CART 分组** 与临床分组性能相当，分组更均衡
3. **检测误差 (±20%)** 对 Q2 结果影响极小
4. **高 BMI → 晚达标 → 高风险** 趋势明确

## 哪些结论被推翻

1. ❌ **Round 1 认为 BMI 不显著** ← 被 Round 2 的完整混合效应模型推翻（BMI 实际 p=0.021）
2. ❌ **模型条件 R² = 0.89 不代表预测能力强** ← 被 Round 3 LOPO-CV 推翻（验证 R² = -0.08）
3. ❌ **Round 4 达标时间中位数 12.8 周** ← 被左删失修正为 11.6 周

## 仍未充分验证的结果

1. ⚠️ **Q2 的左删失处理**：向后外推假设（10周时 Y 浓度=0）可能不准确
2. ⚠️ **Q1 模型对新孕妇的预测能力**：固定效应 R² 未独立评估
3. ⚠️ **风险函数**：阶梯函数（1,2,3）的等距假设无临床依据

## 路线评估

### 当前路线
- 按 "Q1→Q2→Q3→Q4" 顺序推进
- 混合效应模型 + CART 分组 + 阶梯风险

### 问题
1. **Q3/Q4 尚未开始**，进度低于阶段建议
2. **MODEL_SELECTION.md** 未创建
3. **无 xlsx 输出**，无论文

### 否决判断
**本轮门禁：❌ 未通过**

阻塞问题：
1. Q3 模型未实现
2. Q4 模型未实现
3. MODEL_SELECTION.md 未创建
4. 无 xlsx 输出
5. 无论文产出

### 建议
- 加速推进：Round 6-8 完成 Q3，Round 9-10 完成 Q4
- Round 10 再做第二次门禁检查
