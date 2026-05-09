# Round 47 Summary — Extended Uncertainty Analysis (with Manning n)

## 本轮定位
Block 18 第三轮。将 Manning n 参数加入联合不确定性分析框架，运行 500 样本 4 参数 LHS。

## 闭环记录

### 理解
现有的不确定性分析（Round 17, 200 LHS）覆盖 α、A、Q 但不包括 n。Round 45 的单因子 n 扫描已确认 n 影响小，但需要联合分析来确认 n 与其他参数无交互效应。

### 计划
1. 创建 `extended_uncertainty.py`：4 参数 LHS (n, α, A, Q)，500 样本
2. 对每个样本：运行 Manning 全模型（M1/M2）+ 逃生检查
3. 计算参数重要性（Pearson r）
4. 与现有不确定性结果对比

### 实施
- 新建 extended_uncertainty.py 脚本
- 实现自定义 Manning 水流模型函数（支持变化 n, Q, A）
- 运行 500 样本（后台，约几秒完成）

### 关键结果

| 指标 | Manning 重力效应 |
|:----:|:----------------:|
| Mean | 5.4% |
| 90% CI | [3.2%, 8.7%] |
| Range | [2.6%, 17.4%] |
| 逃生安全 | **500/500 (100%)** |

**参数重要性 (Manning 重力效应)**:
- 截面积 A: |r| = 0.68 （负相关，A 增大 → 速度减慢 → 重力效应减弱）
- **n: |r| = 0.48**（n 增大 → 下坡 Manning 速度减慢 → 重力效应减弱方向上与 A 方向一致但机制不同）
- 流量 Q: |r| = 0.32
- α: |r| = 0.02（α 不影响 Manning 模型）

**R3 重力效应（仅 α, A, Q）**: mean=31.8%, 90% CI=[22.6%, 37.4%] — 与 Round 17 一致

### 核心结论
1. **加入 n 不改变任何已有结论** — 逃生 100% 安全，参数重要性排序基本不变
2. **n 是 Manning 重力效应的第二重要参数**（仅次于 A），但影响的是 5.4% 的效应量级，不影响逃生可行性
3. **结构不确定性仍占主导** — R3 vs Manning 的 19.4% 模型差异远大于 n 参数不确定性

### 论文使用建议
- §6（联合参数不确定性）可将 "3 参数" 改为 "4 参数"，新增 n
- 不需要为 n 新增独立子节或段落

### 已生成产物
- `scripts/d_longrun/extended_uncertainty.py`
- `outputs/d_longrun/extended_uncertainty.json`
