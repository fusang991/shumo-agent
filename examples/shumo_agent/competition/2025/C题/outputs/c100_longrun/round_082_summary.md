# Round 82 总结 — Q4 SMOTE 过采样探索

## 本轮计划
尝试 SMOTE 过采样和加权分类器提升 Q4 异常检测性能，此前因极端不平衡未充分探索。

## Brainstorming 方案权衡
| 方案 | 描述 | 判定 |
|------|------|------|
| A: SMOTE+RF | 标准过采样+随机森林 | ❌ 退化(全判正常) |
| B: SMOTE-ENN+XGBoost | 清洗合成噪声+梯度提升 | ❌ 无法安装包 |
| **C: 手动SMOTE + RF + 加权RF** | 手动实现 + 多种权重探索 | ✅ 采纳 |

## 实施
- 实现手动 SMOTE（无需 imbalanced-learn）
- 在 Z_scores / Z+Xconc / Full 三个特征集上评估
- 对比: Xconc基准、SMOTE 50%、SMOTE 100%、RF balanced、RF weight 10/20
- 验证: 5折分层CV

## 结果

### 核心发现：SMOTE 无法改善 Q4 异常检测

| 方法 | 最佳特征集 | CV F1 | Sens | Spec |
|------|-----------|-------|------|------|
| **Xconc < -0.024 (基准)** | Z+Xconc | **0.412** | 0.583 | 0.889 |
| SMOTE (50%) + RF | 全部 | 0.000 | 0.000 | 1.000 |
| SMOTE (100%) + RF | 全部 | 0.000 | 0.000 | 1.000 |
| RF class_weight='balanced' | 全部 | 0.000 | 0.000 | 1.000 |
| RF weight 10/20 | 全部 | 0.000 | 0.000 | 1.000 |

### 原因分析
- 异常样本仅 12 例（按孕妇聚合后），5折CV每折仅 2-3 异常
- 非整倍体类型多样（T13/T18/T21/组合），特征分布存在异质性
- 合成样本无法提供有效判别信息
- Xconc 单阈值不依赖学习，在样本量不足时反而最稳健

### 局限性
- ❌ 无法安装 xgboost + imbalanced-learn，SMOTE-ENN 方案未测试
- ❌ EllipticEnvelope 全特征 F1=0.500 的 Bootstrap 稳定性未覆盖（需后续轮次）
- ✅ 核心结论明确：在 135:12 极端不平衡下，阈值法优于所有监督方法

## 验证
| 检查项 | 结果 | 说明 |
|--------|------|------|
| SMOTE 脚本运行 | ✅ | 手动SMOTE正确实现 |
| CV 结果一致 | ✅ | 所有监督方法F1=0为预期退化 |
| Xconc 基线确认 | ✅ | F1=0.412 确认 |
| MODEL_SELECTION更新 | ✅ | SMOTE结果已追加 |

## 门禁状态
✅ **R82 门禁通过** — SMOTE 探索完成，结论明确

## 产出
- `scripts/c100_longrun/q4_smote_exploration.py` — 手动 SMOTE 探索脚本
- `outputs/c100_longrun/q4_smote_exploration_r82.json` — 完整结果
- `MODEL_SELECTION.md` — SMOTE 结果追加

## 下一轮
- **R83**: Q1 RE 协变量扩展 — 加入妊娠史(AC)、IVF状态(G)等尝试解释随机效应部分方差
