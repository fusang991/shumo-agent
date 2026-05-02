# Round 138 总结 — Q1+Q4 代码脆弱性审计

## 轮次信息
- **全局轮次**: 138 (本20轮分段 R138-R157 的第 1 轮)
- **类型**: 代码审计 + 小修复

## 内容

### 阶段 1: 理解状态
从 Round 137 继续，项目已完成全部建模求解，进入 post-100 收尾模式。Scoreboard round=137, 全部门禁通过。

### 阶段 2: 本轮计划 (Brainstorming)
**候选方案对比:**
1. **Q1 求解器代码审计** — 逐行读 solve_q1_baseline.py 和 solve_q1_enhanced.py
2. **Q4 求解器代码审计** — 逐行读 solve_q4_baseline.py 和 solve_q4_refined.py  
3. **数据完整性检查** — 检查原始数据解析

**选定: 方案 1 (Q1 审计优先)**。理由: Q1 可信度 ★★☆☆☆ 最低。

### 阶段 3: 实施 — 代码审计发现

#### Q1 (solve_q1_baseline.py + solve_q1_enhanced.py)
| # | 严重度 | 问题 | 位置 | 影响 |
|---|--------|------|------|------|
| 1 | 微小 | `y_pred_fe` 变量名歧义 — 实际包含 FE+RE 预测值 | enhanced.py:181 | 不影响计算，仅代码可读性 |
| 2 | 微小 | `n_params` 统计错误 — 用 BLUP 维度替代方差参数数 | enhanced.py:155-156 | 不影响 AIC/BIC (statsmodels 正确计算)，仅 JSON 报告字段 |
| 3 | 微小 | 基线模型 R² 计算在中心化 Y 上进行，导致条件 R² 虚高 | baseline.py:143 | 已在 R71 LOPO-CV 中彻底分析并记录 |

**结论**: Q1 代码无严重 bug。条件 R²=0.89 的虚假性已在 LOPO-CV (R71) 和方差分解 (R72) 中完整记录。

#### Q4 (solve_q4_baseline.py + solve_q4_refined.py)
| # | 严重度 | 问题 | 位置 | 影响 |
|---|--------|------|------|------|
| 1 | **中等** | **阈值灵敏度数据丢失** — JSON 中 threshold_sensitivity 所有值硬编码为 None，实际计算但未保存 | baseline.py:296-298 | 不影响下游分析（无脚本使用该字段），但属于数据质量问题。**已修复** |
| 2 | 中等 | **OCSVM/异常检测方法无 CV** — 训练和评估在同一样本上进行，指标偏乐观 | refined.py:194-208, anomaly_comparison.py:170-174 | 早期探索结果偏乐观，但最终 Q4 推荐方案 (Xconc 阈值) 不依赖这些结果。R84 L1O 和 R87 Bootstrap 提供了正确的统计推断 |
| 3 | 微小 | `sample_weights` 死代码 — 计算但未传入 RF（RF 使用 class_weight="balanced" 替代） | refined.py:139-140 | 无影响 |

### 阶段 4: 验证
- Q4 baseline threshold_sensitivity 修复已验证: JSON 中 5 个阈值均有 g实际 acc/f1/检测率值 ✅
- RF 结果与修复前一致 (random_state=42 保证可复现) ✅
- Z=3.0 时异常检出率 0.0% — 与之前模型选择记录一致 ✅

### 阶段 5: 总结

**本轮修复:**
- `solve_q4_baseline.py`: threshold_sensitivity JSON 字段从硬编码 None 改为实际计算值

**本轮记录但未修复:**
- Q4 OCSVM 无 CV 问题 — 对最终结论无影响，无需回退历史
- Q1 变量命名和参数统计问题 — 不影响计算结果

**下一轮建议:**
- R139: 跨模型一致性检查
- R140: 全验证器回归 + 阶段裁判 (每 5 轮门禁)
