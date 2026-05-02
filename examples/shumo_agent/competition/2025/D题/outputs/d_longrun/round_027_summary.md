# Round 27 Summary (全局第27轮 — Block 10 Modeling Round 2/4)

## 本轮方案

- 更新 MODEL_SELECTION.md：加入 Manning 校准结论
- 扩展 verification.py：新增 Manning 交叉验证（验证项 51 → 59）

## 完成内容

### 1. MODEL_SELECTION.md 更新

- **新增 "Manning 模型校准" 章节**：包含 Manning 物理基础、R3 vs Manning 结构差异对比表、M2 模型比较表、5 条关键结论
- **风险状态更新**：α 参数物理校准风险从 "still uncertain" 移至 "closed"
- **模型结构不确定性更新**：加入 Manning 对比量化（R3 vs Manning max ~14%）
- Manning 模型作为 `challenger` 加入，R3 α=1.0 保留 `frozen`

### 2. 验证脚本扩展

`verification.py` 新增 10 项 Manning 检查：

| 检查项 | 内容 | 门禁 |
|--------|------|:----:|
| Manning_Mine1_runs | Manning 在 M1 上运行正常 | ≥ 1 node |
| Manning_Mine2_runs | Manning 在 M2 上运行正常 | ≥ 1 node |
| Manning_M2_less_conservative | Manning M2 max < R3 M2 max | max < R3×1.05 |
| Manning_M2_gravity_detectable | Manning 仍检测到重力效应 | max > source+5% |
| Manning_Escape_M{1,2}_W{1..3}_safe | Manning 水流下工人仍安全 | escape < water |

### 3. 验证结果

- **59/59 通过** (原 49 + 新增 10)
- Manning 交叉验证确认 R3 为安全侧保守估计
- Manning 模型下所有工人仍然安全

## 验证项历史

| 轮次 | 验证项数 | 通过 |
|:----:|:-------:|:---:|
| Round 24 | 49 | 49 |
| Round 27 | 59 | 59 |

## 下一轮计划

Round 28: 更新 PAPER_STORYLINE.md（加入 Manning 校准叙事），运行完整功能验证（连接性、单调性、逃生安全性、xlsx/JSON 一致性）。
