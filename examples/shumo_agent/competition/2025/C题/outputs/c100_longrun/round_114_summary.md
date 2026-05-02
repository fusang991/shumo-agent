# Round 114 总结 — LaTeX 标签/引用一致性审计

## 内容
扫描全部 11 个 .tex 文件，提取所有 `\label{}` 和 `\ref{}`/`\pageref{}` 并交叉验证。

## 审计结果
| 类型 | 数量 |
|------|------|
| `\label{}` | 12 |
| `\ref{}` / `\pageref{}` | 12 |
| 未匹配引用 | 0 ✅ |
| 未使用标签 | 0 ✅ |

## 标签清单
- `fig:q1_fit`, `fig:q1_variance_decomp` — Q1 图
- `fig:q2_attainment`, `fig:q2_scatter` — Q2 图
- `fig:q3_importance`, `fig:q3_lc_bounds` — Q3 图
- `fig:q4_xconc`, `fig:q4_ocsvm`, `fig:q4_method_heatmap` — Q4 图
- `tab:summary` — 综合结果表
- `tab:appendix_q1`, `tab:appendix_lc` — 附录表

## 结果
全部通过。新增 `check_label_refs.py` 验证脚本。
