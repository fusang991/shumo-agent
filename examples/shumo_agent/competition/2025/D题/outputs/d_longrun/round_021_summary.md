# Round 21 Summary (全局第21轮 — Block 8 Round 1/4)

## 本轮采用方案
**P0 修复：敏感性表水源接入距离偏移** — 修改 `sensitivity_analysis.py` 和 `depth_threshold.py`，使 `compute_water_times()` 包含水源至最近图节点的接入距离。

**淘汰方案：** 推迟修复到论文阶段 — 会导致论文中敏感性表继续与 Q1 节不一致，裁判扣分点无法关闭。

## 修改内容
- `sensitivity_analysis.py`: `compute_water_times()` 加入 `initial_time = source_dist / vel`
- `depth_threshold.py`: `compute_water_times()` 加入 `initial_time = source_dist / vel`

## 修复后数值
| A (m²) | 旧值 (无偏移) | 新值 (含偏移) | 匹配 Q1? |
|--------|-------------|-------------|:--------:|
| 4 | 1013.31 | 1039.17 | ✅ |
| 12 | 3038.29 | 3117.51 | ✅ |
| 20 | 5063.82 | 5195.84 | ✅ |

## 验证
- A=12 新值 3117.51 min 与 pipeline Q1 max 完全一致 ✅
- 截面积敏感性线性关系保持 (R²=1.0) ✅
- 深度阈值分析已更新，结果合理 ✅
