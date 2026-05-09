# Round 86 总结 — Block 33 建模块 (第3轮, 管线可重复性验证)

## 基本信息

| 项目 | 值 |
|------|----|
| 全局轮次 | 86 |
| Block | 33 |
| 类型 | Modeling — 管线可重复性验证 |
| 前一轮 | Round 85 (Adversarial Judge: CONTINUE) |

## 本轮闭环

### 0. Brainstorming

**核心问题**: Round 84 的 xlsx-JSON 统计修复是否破坏了管线可重复性？

**候选方案**:
- **A: 仅运行快速验证** — 节省时间但可能遗漏 new/old 不一致
- **B: 完整管线从零运行 + 逐值对比 + verification + audit** ✅ **采纳**
- **C: 仅运行 reproducibility_check.py** — 但该脚本需适配新的 run_q3 返回值

**采纳**: B。运行完整管线、reproducibility_check、verification、audit，确认所有数值精确可重现。

### 1. 理解项目状态

- Round 84 修复了 `run_q1/run_q3` 的 JSON 统计，使均值反映 xlsx 模板节点数（662）而非全图节点数（663）
- `run_q3` 的返回值从 4 个变为 6 个（新增 `written_count, written_mean`）
- `reproducibility_check.py` 和 `run_pipeline.py __main__` 需相应更新

### 2. 计划

1. 更新 `reproducibility_check.py` 适配新的 run_q3 返回值 ✅
2. 更新 `run_q1` 返回模板过滤后的均值（`written_mean` 而非 `mean_time`） ✅
3. 运行完整管线 + reproducibility_check 28/28 ✅
4. 运行 verification 78/78 ✅
5. 运行 audit 74/74 ✅

### 3. 实施

**管线运行**: 从零运行 `run_pipeline.py (α=1.0)`，覆盖全部 4 问 × 2 矿井。

**修复的脚本**:
1. `reproducibility_check.py:85` — run_q3 解包从 4 变量改为 6 变量
2. `run_pipeline.py:436` — run_q1 返回 `written_mean` 而非全图 `mean_time`
3. `run_pipeline.py:408,412` — run_q1 print 更新为区分全图/模板均值

**所有数值完全重现**:

| 指标 | 新值 | 参考值 | 匹配? |
|------|:----:|:------:|:-----:|
| M1 Q1 max | 3117.51 | 3117.51 | ✅ |
| M1 Q1 mean (xlsx) | 1185.39 | 1185.39 | ✅ |
| M2 Q1 max | 4048.50 | 4048.50 | ✅ |
| M2 Q1 mean (xlsx) | 1355.14 | 1355.14 | ✅ |
| M1 Q3 max | 3046.97 | 3046.97 | ✅ |
| M2 Q3 max | 4048.50 | 4048.50 | ✅ |
| M1 逃生 (W1/W2/W3) | 14.85/11.23/16.94 | 14.85/11.23/16.94 | ✅ |
| M2 逃生 (W1/W2/W3) | 11.26/16.97/14.58 | 11.26/16.97/14.58 | ✅ |

### 4. 验证

- ✅ **Reproducibility check: 28/28 通过**（之前 26/28，2 项均值不一致现已修复）
- ✅ **Verification: 78/78 通过**
- ✅ **Audit: 74/74 通过**（JSON-xlsx 均值一致）

### 5. 本轮结论

- ✅ **管线完全可重复**：从零运行产生的所有数值与参考精确一致
- ✅ Round 84 的 xlsx-JSON 统计修复经完整管线验证，无回归
- ✅ 全链路一致性确认：pipeline → xlsx → JSON → reproducibility → verification → audit

## 管线可重复性确认

```
run_pipeline.py (α=1.0)
    ├── Q1 M1 → max=3117.51, mean=1185.39 (xlsx) ✅
    ├── Q2 M1 → 3 workers safe ✅
    ├── Q3 M1 → max=3046.97 ✅
    ├── Q4 M1 → 3 workers safe ✅
    ├── Q1 M2 → max=4048.50, mean=1355.14 (xlsx) ✅
    ├── Q2 M2 → 3 workers safe ✅
    ├── Q3 M2 → max=4048.50 ✅
    └── Q4 M2 → 3 workers safe ✅
reproducibility_check.py → 28/28 ✅
verification.py → 78/78 ✅
audit_submission.py → 74/74 ✅
```

## 模型状态

未改变。全部 4 问保持 frozen。

## 下一轮建议

Round 87: Block 33 总结。汇总 4 轮成果，更新 scoreboard，输出交接指令至论文优化块。
