# 阶段裁判报告 — Round 165（第二十七次门禁 / R161-R165 段）

## 本段 (Rounds 161-165) 工作内容

| 轮次 | 内容 | 类型 |
|------|------|------|
| R161 | 论文审计: 读审 11 个 section 文件, 发现并修复 2 处 Q4 特异性数字错误 (87.7%→89.2%) | 论文修缮 |
| R162 | 修复后验证 + 批量运行 risk_function/q4_type/left_censoring | 验证 |
| R163 | q4_threshold_search + q1_early_trajectory + LC_partial_id + generate_figures (6/6) | 验证 |
| R164 | q1_variance_decomposition + q4_anomaly_comparison + q4_label_analysis + xlsx-json | 验证 |
| R165 | 阶段裁判 (本轮) | 门禁 |

## 本段新增可验证产物

- `round_161_summary.md` ~ `round_164_summary.md` — 4 轮次总结
- `judge_round_165.md` — 阶段裁判报告
- LaTeX 修复: `modeling.tex` + `abstract_en.tex` (Xconc Spec 87.7%→89.2%)

## 裁判评估

### 哪些结论被增强

1. **论文数值一致性提升**: 修复 2 处规格化错误, paper-JSON 20/20 一致
2. **全分析脚本可复现**: 已运行 20+ 分析脚本全部正常, 输出与预期一致
3. **图表可重新生成**: generate_figures 6/6 正常
4. **Q4 方法对比一致**: EllipticEnvelope F1=0.500 最优但非显著, Xconc 排名 2/22

### 哪些结论被推翻

**无。**

## 门禁判定

| 条件 | 状态 | 证据 |
|------|------|------|
| JSON 输出完整性 | ✅ | Q1-Q4 全部有 JSON |
| 新旧结果对比 | ✅ | 全脚本与归档一致 |
| 模型假设数 ≥2 | ✅ | 23 候选 |
| 独立验证器 | ✅ | independent_verifier, test_full_reproduction |
| xlsx-JSON 一致 | ✅ | 3/3 |
| 论文-JSON 一致 | ✅ | 20/20 |
| 搜索范围记录 | ✅ | scoreboard 包含 |
| 候选数量记录 | ✅ | 23 候选 |
| 未验证声称 | ✅ | 0 |
| 已修复一致性 | ✅ | 2 处 paper 修复确认正确 |

**Round 165 门禁: ✅ 通过**

## 建议

本段 5 轮完成论文修缮 + 全分析脚本回归。后续 R166-R177 建议: 回顾归档 + 段总结。
