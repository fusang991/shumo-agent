# Round 78 总结 — 图表增强

## 本轮计划
生成 3 张增强图表嵌入论文：Q1 方差分解、Q3 LC 边界图、Q4 方法比较热力图。

## 产出

### 3 张新图表

| 图表 | 文件 | 说明 |
|------|------|------|
| Fig 7 | `fig7_q1_variance_decomposition.png` | 双面板：左—FE R²(0.03) vs 条件R²(0.89)；右—方差成分(FE 20.3%、RE 82.3%、Resid 11.0%、非正交重叠13.6%) |
| Fig 8 | `fig8_q3_lc_bounds.png` | Manski 部分识别边界：三组的下限(10.0w)/上限(13.1-13.8w)/原估计值。高BMI组边界窄(47.6% LC)、低BMI组边界极宽(81.2% LC, n=16) |
| Fig 9 | `fig9_q4_method_heatmap.png` | 6方法×3特征集 F1 热力图。标注敏感度/特异度、每列最优方法 |

### 论文更新
- `paper/c100_longrun/sections/modeling.tex`：Fig 7 加入 Q1 验证段，Fig 8 加入 Q3 左删失段
- `paper/c100_longrun/sections/results.tex`：Fig 9 加入 Q4 结果段

### 编译验证
- LaTeX 编译通过：**16 页，9 张图表**，无错误
- 论文-JSON 一致性检查：**20/20 全部通过**

## 产出
| 文件 | 变更 |
|------|------|
| `scripts/c100_longrun/generate_figures_r78.py` | 新建 — 3张图表生成脚本 |
| `paper/c100_longrun/figures/fig7_q1_variance_decomposition.png` | 新建 |
| `paper/c100_longrun/figures/fig8_q3_lc_bounds.png` | 新建 |
| `paper/c100_longrun/figures/fig9_q4_method_heatmap.png` | 新建 |
| `paper/c100_longrun/sections/modeling.tex` | 更新 — 加入 Fig 7/8 引用 |
| `paper/c100_longrun/sections/results.tex` | 更新 — 加入 Fig 9 引用 |
| `outputs/c100_longrun/scoreboard.json` | 更新至 R78 |

## 下一轮 (R79)
论文最终编译 + 跨文件一致性检查。为 R80 阶段裁判做准备。
