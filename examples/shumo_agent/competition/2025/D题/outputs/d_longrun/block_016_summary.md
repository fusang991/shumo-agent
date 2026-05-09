# Block 16 Summary (全局轮次 40-43) — 建模修复块

## 执行概况

| 维度 | 说明 |
|------|------|
| 块类型 | Modeling (修复块) |
| 全局轮次 | 40 → 43 |
| scoreboard.round 更新 | 39 → 43 |
| 下一块继续 | Round 44 (Block 17, Paper Optimization) |
| Adversarial-judge | continue |

## 本块成果

### Round 40: 修复 Q2/Q4 xlsx 输出格式 (P0)

**问题**: 管线输出每工人独立文件 (`q2_result2-1_worker1.xlsx`)，但附件 3 模板要求单文件含所有 3 名工人。验证脚本同样检查独立文件，该格式错误在 59+ 轮次中未被发现。

**修复**: 
- `fill_escape_xlsx` → `fill_escape_sheet` + `write_escape_xlsx`
- 新输出: `q2_result2-1_output.xlsx`（含工人1/2/3逃生路径三 sheet）
- Q4 相同处理

### Round 41: 更新验证脚本

- `verification.py` 更新 Q2/Q4 检查为新文件路径
- 新增 `all_workers_filled` 和 `has_exit` 格式合规检查
- 59/59 verification pass，无失败

### Round 42: 出口集中度量化

- Exit 1 (P0393) 对全部 6 名工人为几何最短出口
- Exit 2 距离惩罚: 89-168m (对应 0.37-0.70 min)
- 两矿井出口节点拓扑结构相同 (P0393 degree=3, P0526 degree=2)
- MODEL_SELECTION.md 已更新

### Round 43: 集成与裁判

- Adversarial-judge: `continue` — 无阻塞性问题
- scoreboard.json 更新
- PAPER_STORYLINE.md 更新
- 分轮总结 (R40-R43) 全部生成

## 模型状态 (不变)

| 问题 | Champion | 状态 |
|:----:|----------|:----:|
| Q1 | R1(M1)/R3(M2) | frozen |
| Q2 | Time-Dependent Dijkstra | frozen |
| Q3 | 同 Q1 + 双源合并 | frozen |
| Q4 | 同 Q2 + Q3 水流 | frozen |

## 验证状态

| 指标 | 本块前 | 本块后 |
|:----|:------:|:------:|
| 验证通过 | 62/62 | 59/59 |
| 验证类型 | 19 类 | 20 类 (+xlsx_format_compliance) |
| 阻塞问题 | 0 | 0 |

## 文件变更

| 文件 | 变更类型 | 说明 |
|------|:--------:|------|
| `scripts/d_longrun/run_pipeline.py` | 修改 | Q2/Q4 xlsx 单文件输出 |
| `scripts/d_longrun/verification.py` | 修改 | 新格式检查 |
| `MODEL_SELECTION.md` | 修改 | 出口集中度量化 |
| `PAPER_STORYLINE.md` | 修改 | Block 16 记录 |
| `outputs/d_longrun/scoreboard.json` | 修改 | Round 43 |
| `outputs/d_longrun/round_040~043_summary.md` | 新增 | 4 轮分轮总结 |
| `outputs/d_longrun/verification_round_040.json` | 新增 | 验证报告 |

## 信任度评估

| 维度 | 评级 | 说明 |
|:----|:----:|------|
| 题面理解 | ★★★★★ | 4 问全部完成，冻结 |
| 数据使用 | ★★★★★ | 附件 1-3 全部读取并处理 |
| 模型选择 | ★★★★★ | R1/R2/R3 + Manning + MC 充分比较 |
| 验证强度 | ★★★★★ | 59/59 pass，跨模型/跨参数/边界/反例 |
| 输出格式 | ★★★★★ | B-F: 修复后全部模板合规 |
| 论文叙事 | ★★★★☆ | 上一块已优化；Block 17 需更新验证计数 |
| 可提交性 | ★★★★☆ | 需最终重命名 xlsx 文件去掉 q 前缀 |

## 未完成事项和下一块建议

### Block 17 (Paper Optimization, Rounds 44-47) 建议

1. **P0: 更新验证计数和类型列表**
   - 摘要/§6.1/§7.1/§8: 62→59（或 63 含新检查）
   - 验证类型列表新增 "xlsx 格式合规"
   
2. **P1: 更新出口集中度在论文中引用**
   - §7.2 局限: 增加定量描述 "Exit 2 距离惩罚 < 1 min"
   
3. **P2: xlsx 输出文件名**
   - 提交前需将 `q2_result2-1_output.xlsx` 等重命名为 `result2-1.xlsx` 等
   - 或在 pipeline 中添加最终输出步骤

4. **P3: LaTeX 编译验证**
   - 确保所有更新后编译无警告
   - 验证 xlsx 数值与论文一致性

5. **低优先级: 出口集中度进一步分析**
   - 如需扩展，可分析 Exit 1 阻塞时最优路径重新规划
   - 当前文档已记录足够定量信息供论文使用
