---
name: polish-example
description: Improve mathematical modeling paper language and presentation through concrete before-analysis-after examples. Use when Codex edits contest-paper prose for style, academic tone, clarity, aesthetics, overclaim reduction, figure/table captions, conclusions, abstracts, or removal of engineering/agent/process language.
---

# Polish Example

Use this skill when polishing paper language or presentation quality.

## Required Format

For every non-trivial prose improvement, record a compact example in the working summary or revision note:

```markdown
原句/问题片段:
...

问题分析:
...

改进后:
...
```

Keep each example short. Prefer 1-3 sentences per field.

## What To Improve

- Replace process logs with modeling rationale.
- Replace implementation counts with evidence categories.
- Replace vague praise with concrete results.
- Replace overclaims with evidence-bounded claims.
- Turn limitations into model-choice rationale.
- Make figure/table captions conclusion-bearing.
- Make abstract and conclusion result-oriented.

## Example Patterns

### Process Log To Academic Rationale

原句/问题片段:
本研究共开发 44 个脚本和 32 项验证器，证明结果可靠。

问题分析:
脚本数量是工程过程，不是论文贡献。评委更关心验证覆盖了哪些风险。

改进后:
本文通过独立复现、扰动实验、边界条件测试和论文-结果一致性检查验证模型可靠性。

### Overclaim To Evidence-Bounded Claim

原句/问题片段:
Xconc 阈值是最优女胎异常判定方法。

问题分析:
“最优”需要限定搜索空间和样本条件，且异常样本量较小。

改进后:
在本文测试的阈值规则和机器学习模型中，Xconc 阈值在当前样本上取得最高 F1，但其泛化能力仍受异常样本量限制。

### Negative Result To Modeling Insight

原句/问题片段:
多因素模型预测效果很差，因此 Q3 无法进一步优化。

问题分析:
直接说“很差”显得消极，应说明它如何影响模型选择。

改进后:
多因素模型的交叉验证表现接近随机，说明现有协变量不足以支持个体化预测；因此本文采用更稳健的 BMI 分层区间推荐。

### Caption With Conclusion

原句/问题片段:
图 3 BMI 与达标时间散点图。

问题分析:
标题只描述内容，没有告诉评委图支持了什么结论。

改进后:
图 3 BMI 与达标时间关系。高 BMI 组达标时间分布右移，支持按 BMI 分层给出 NIPT 推荐区间。

## Final Check

After polishing, scan the changed text for:

- "Round", "Rxx", "agent", "脚本数量", "验证器数量" in main text.
- unsupported "最优", "证明", "显著优于", "完全可靠".
- repeated numbers that must match JSON/xlsx.
- captions that only name a figure but do not state a conclusion.
