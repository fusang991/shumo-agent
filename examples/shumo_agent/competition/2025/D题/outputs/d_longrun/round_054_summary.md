# Round 54 Summary — Block 21 Paper Optimization (Round 1/1)

## Adopted Approach (vs Rejected Options)

**Approach A (adopted): Consolidation + Table Expansion + Verification**
- Merge §6 from 7→5 sub-sections (parameters + escape sensitivity; flow distribution + extended validation)
- Expand walking speed table from 3→6 rows to match text claim
- Fix cross-reference error in §7.2
- Run verification to confirm no numeric drift

**Approach B (rejected): Aggressive content pruning**
- Considered moving Monte Carlo details to appendix; rejected because Monte Carlo figures (§6.3 old/§6.3 new) are key validation evidence that judges expect in main text
- Considered removing flow distribution table; rejected because it answers a specific judge concern about分流 assumption

**Approach C (rejected): Full language polish pass**
- Language is already mature after Blocks 11/15/17/19 polish cycles
- Structure consolidation is higher priority than further wording tweaks

## Changes Made

### §6 Restructuring: 7→5 Sub-Sections

| Old | New | Rationale |
|-----|-----|-----------|
| §6.1 基本验证 | §6.1 基本验证 (unchanged) | — |
| §6.2 参数敏感性 (A, α) | → §6.2 参数敏感性分析 (merged) | Same class: single-parameter sensitivity |
| §6.3 逃生参数敏感性 (depth, speed) | → §6.2 (merged) | Same class: single-parameter sensitivity |
| §6.4 联合不确定性分析 | §6.3 联合不确定性分析 (unchanged) | Standalone topic with figures |
| §6.5 分流假设与极端场景 | → §6.5 扩展验证与边界分析 (merged) | Both extend beyond baseline model |
| §6.6 模型结构不确定性 | §6.4 模型结构不确定性 (unchanged) | Standalone heavyweight topic |
| §6.7 扩展验证 (多约束/通知延迟/水深) | → §6.5 (merged) | Both extend beyond baseline model |

All `\label` names preserved; LaTeX auto-resolves all `\ref` cross-references.

### Walking Speed Table: 3→6 Rows

New columns added (逆水, 顺水 speeds) for full transparency. New rows:

| Scenario | Dry(m/min) | Against(m/min) | With(m/min) | Max escape(min) |
|----------|:---------:|:-------------:|:----------:|:--------------:|
| 全干巷 (4 m/s) | 240 | 240 | 240 | 16.97 |
| 半速 (2/0.5/1 m/s) | 120 | 30 | 60 | 33.93 |
| 全中速 (2 m/s) | 120 | 120 | 120 | 33.93 |

Values from `walking_speed_sensitivity.json` Q4 results (conservative). Text "全速 0.5 m/s 极端低速" fixed to "0.5 m/s 极端低速".

### Cross-Reference Fix
- §7.2: "节 节" double deleted

## Verification

- LaTeX compilation: 0 errors, PDF generated (3.4 MB)
- `verification.py`: **66/66 passed, 0 failed** (Round 54)
- All frozen states unchanged
- No numeric drift since Block 20 audit

## Adversarial Judge Verdict

**continue** — No blocking issues found.

1. **Wrong solution risk**: Unchanged from Round 53 (Dijkstra propagation validated via R2 bound, Manning cross-check, parameter sensitivity, multi-constraint framework)
2. **Foundation assumption**: Dijkstra simultaneous propagation → tested through R2 (serial 2.9x bound)
3. **Simpler model**: R1 is already simplest; R3 is simplest gravity-extension
4. **Sample-specific results**: Escape time absolute values (11-17 min) are mine-specific, but robustness conclusion (escape << water arrival) validated across 500 MC samples, 14-33x Q factor, 190 min notification delay
5. **Decision objective**: Each question's objective (minimize arrival/escape time) is clearly stated in paper equations
6. **Format compliance**: 66/66 verification includes xlsx format checks
7. **Unsupported claims**: No new overclaims introduced; existing claims remain evidence-bounded

## Polish Example Record

**Example 1: Table-Text Consistency**

原句/问题片段:
步行速度敏感性表只显示 3 行（基准/全慢速/爬行），但正文称"6 种步行速度场景"。

问题分析:
表-文数量不一致（3 vs 6），评委可能视为夸大。完整数据已在 JSON 中存在。

改进后:
表格补齐 6 行，新增全干巷(16.97 min)、半速(33.93 min)、全中速(33.93 min)三行。增加逆水和顺水速度列使速度规则透明。文本消除"全速"歧义。

**Example 2: Sub-Section Consolidation**

原句/问题片段:
§6 含 7 个子节：参数敏感性(6.2)、逃生参数敏感性(6.3)、分流假设(6.5)、扩展验证(6.7)。

问题分析:
6.2 和 6.3 同为单参数敏感性分析，放在相邻子节造成内容分散。6.5 和 6.7 同为"标准验证之外的验证"，分开削弱层次感。

改进后:
5 个子节：基本验证 → 参数敏感性分析(合并水流参数与逃生参数) → 联合不确定性分析 → 模型结构不确定性 → 扩展验证与边界分析(合并分流、极端场景、多约束、延迟分析)。每节验证主线清晰。

## Remaining Issues

| Issue | Severity | Status |
|-------|----------|--------|
| Manning model structure difference ~19.4% | Honest limitation | Remains in §7.1 (not fixable) |
| Flow distribution simplification <2.5% | Honest limitation | Remains in §7.1 (not fixable) |
| 强声明(最优、完全可靠等) | Minor | Not found; paper uses evidence-bounded language |
| Summary table across all 4 questions | Optional | Could add to §5 or §8 for judge readability |

## State

- **Round**: 54 | **Block**: 21 | **Block Complete**: false (paper optimization block, 1 round executed)
- **Verification**: 66/66 ✅
- **Compilation**: 0 errors ✅
- **Champion**: All 4 questions frozen ✅
- **§6 Structure**: 5 sub-sections (was 7)

## Next Block Suggestion

Block 22 (Round 55+): If returning to modeling, consider whether any gaps remain given all 4 questions frozen. If continuing paper optimization, consider:
1. Adding a summary comparison table in §5 (Q1-Q4 side-by-side with key results) for judge readability
2. Full strong-claims audit (scan entire paper for "最优", "完全", "任何", "所有" without qualifiers)
3. Verify all appx figure/table citations match after the §6 renumbering
