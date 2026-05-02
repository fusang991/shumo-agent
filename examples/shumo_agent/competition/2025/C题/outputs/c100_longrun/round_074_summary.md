# Round 74 总结 — Q4 异常检测方法综合比较

## 本轮计划
比较6种无监督异常检测方法 + Xconc阈值基准, 验证Xconc阈值是否真正最优。

## 核心发现

### 方法排行榜 (全特征, Top 5)
1. **EllipticEnvelope_Full**: F1=0.5000 (Sens=0.4167, Spec=0.9778)
2. **Xconc < -0.024**: F1=0.4118 (Sens=0.5833, Spec=0.8889) ← 最高敏感度
3. **IsolationForest_Full**: F1=0.4000
4. **LOF_Full**: F1=0.4000
5. **HBOS_Full**: F1=0.4000

### 重要发现
- **全特征(9维) > 仅Z分数 > Z+Xconc**: 加入GC/BMI改善所有方法
- **Xconc阈值仍是最高敏感度**: 对临床应用(不漏检)更重要
- **EllipticEnvelope Precision高**: 但敏感度低, 会漏掉一半多异常
- **首次检测仅12异常**: vs 数据报告17, 说明部分异常在后续随访中出现
- **集成投票不优于单方法**: 投票≥1/6 Sens=0.75但Spec=0.75

### 对Q4结论
- Xconc阈值仍推荐(F1虽排第二但敏感度最高, 临床场景敏感度优先)
- EllipticEnvelope可作为备选(高精度场景)
- 17异常样本硬约束, 所有方法F1<0.5, 无法区分非整倍体亚型

## 本轮产出
| 文件 | 说明 |
|------|------|
| `scripts/c100_longrun/q4_anomaly_comparison.py` | 6方法×3特征集 + 集成投票 |
| `outputs/c100_longrun/q4_anomaly_comparison_r74.json` | 22种方法对比结果 |

## 下一轮 (R75)
阶段裁判 — R75 门禁检查 + 路线复盘 + scoreboard更新
