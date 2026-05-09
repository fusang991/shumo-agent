# Round 64 Summary — Block 25 Paper Optimization

**Date**: 2026-05-03
**Type**: Paper Optimization
**Block**: 25, Paper Optimization
**All 4 questions**: frozen, no model changes

---

## Brainstorming: 2 Approaches Compared

| Option | Focus | Key Trade-off |
|--------|-------|---------------|
| **A: Conservative (adopted)** | Minimal §6 paragraph insertion + verification count fix + cross-references | Lower risk, faster, focused on WARN items |
| B: Integrated | New §6.5 subsection + abstract update + richer narrative | Stronger narrative but risk of over-integration for minor verification |

**Adopted**: A (Conservative with strategic cross-references).

**Rejection rationale**: Dual-stress is a verification detail (tests joint tail risk of already-tested single factors). Not headline-worthy for abstract. A short paragraph in §6.5 suffices.

---

## Changes Made

### P0: Verification count 66→70

Updated from 66 (old paper) to 70 (after adding dual-stress checks to verification.py):

| File | Change |
|------|--------|
| `main.tex` (abstract) | "66 项" → "70 项"; added dual-stress sentence |
| `06_validation.tex §6.1` | "66 项" → "70 项" |
| `07_limitations.tex §7.1` | "66 项" → "70 项" |
| `08_conclusion.tex §8` | "66 项" → "70 项"; added dual-stress to verification list |
| `verification.py` | Added 4 dual-stress checks (DualStress_file_exists, lowQ_crawl_all_safe, highQ_halfspeed_all_safe, core_findings_present) |

### P0: Dual-stress analysis added to §6.5

New `\subsubsection*{双应力极端场景分析}` between 极端场景压力测试 and 多约束验证与临界流量分析. Contains 3 key findings as bullet list:

1. **Q=30 × crawl**: All 12/12 workers safe — no joint tail risk within problem parameters
2. **Q=300 × half-speed**: All 12/12 safe — most informative boundary (10× water + 50% speed reduction)
3. **Failure requires BOTH Q≥100 AND speed≤0.5 m/s** — far outside problem parameters

### P1: Walking speed cross-reference

Added sentence after §6.2 walking speed table: acknowledges Q=30 context, references dual-stress analysis.

### P1: Conclusion update

Added "双应力极端场景分析" to conclusion paragraph listing verification methods.

### Verification script update

`verification.py` now includes 4 automated dual-stress checks, bringing total to 70/70.

---

## Verification Results

| Check | Result |
|------|--------|
| LaTeX compilation | ✅ 21 pages, no errors |
| Verification script | ✅ **70/70 passed** (0 failed) |
| Dual-stress automated checks | ✅ 4/4 passed |

---

## Polish Example Record

**例 1: Dual-stress paragraph — from raw JSON to paper narrative**

原句/问题片段:
（不存在——双应力分析结果从未进入过论文正文。adversarial-judge WARN item #3: "Dual-stress results not yet in paper"）

问题分析:
Block 24 产出了完整的 7 场景双应力分析（dual_stress_analysis.json），但结果仅在 MODEL_SELECTION.md 中存在。论文正文中步行速度敏感性仅报告了在 Q=30 下的 6 种速度场景全部安全，但未说明该结论在更高 Q 下是否仍然成立。adversarial-judge 指出不加双应力交叉引用可能让评委质疑"是否测试过极端联合工况"。

改进后:
在 §6.5 新增"双应力极端场景分析"段落，以 3 点 bullet 形式报告核心发现。同时，在 §6.2 步行速度分析末尾添加交叉引用语句，明确说明 0.5m/s 安全的 Q=30 参数前提。dual-stress 数据从 JSON 变为论文叙事。

**例 2: Verification count 66→70 一致性修复**

原句/问题片段:
论文全文称"66 项验证检查"，verification.py 输出 66/66，scoreboard 记录 67/67。

问题分析:
三种来源的数字不一致：论文 66、scoreboard 67、verification.py 66。scoreboard 的 +1 来自 Block 24 手动添加的 dual-stress 检查，但从未进入 verification.py。这种不一致在评委交叉检查时会产生负面印象。

改进后:
统一为 70/70。在 verification.py 中新增 4 项自动化 dual-stress 检查（JSON 文件存在、低 Q×爬行安全、高 Q×半速安全、核心结论完整性）。论文全文、scoreboard 和验证脚本数字完全一致。

---

## Adversarial-Judge WARN Items Closure

| WARN Item | Status | How Addressed |
|-----------|--------|---------------|
| #1: Abstract "all safe" framing | Not changed | Framing remains within problem parameter context; §6.2 and §6.5 now explicitly bound claims with Q/speed conditions |
| #2: Walking speed 0.5m/s crawl without dual-stress qualifier | ✅ Closed | Cross-reference added to §6.2 after walking speed table |
| #3: Dual-stress not in paper | ✅ Closed | New §6.5 subsection + conclusion mention |

---

## Model State

| Q | Champion | Frozen | Verification |
|---|----------|:------:|:------------:|
| Q1 | R1(M1)/R3(M2) | ✅ | 70/70, dual-stress confirmed |
| Q2 | Time-dependent Dijkstra | ✅ | 70/70, dual-stress confirmed |
| Q3 | R1(M1)/R3(M2) | ✅ | Dual-source merge verified |
| Q4 | Time-dependent Dijkstra | ✅ | Same as Q2 + Q3 water verified |

---

## Next Block Suggestion

**Block 26 (Modeling, Round 65)** recommended priorities:
- If continuing paper optimization: final polish of §6 structure, verify all 14 figures are referenced, check xlsx filenames against submission template.
- If continuing modeling: consider exploring exit capacity model (congestion during simultaneous evacuation) as an enhancement — no changes to frozen models needed.

**Block 25 complete. Next: Block 26 (Modeling, Round 65).**
