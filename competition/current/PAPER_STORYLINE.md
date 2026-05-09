# MCM 2026 Problem B — 论文叙事主线 (PAPER_STORYLINE.md)
> Version: Segment 8 Final (Rounds 66-75)
> Status: Submission-ready. All 5 problem tasks modeled. Models frozen. Paper 25 content pages + 1 AI report. Compiled with zero warnings. 521/521 verification checks passing. Joint sensitivity: SE Pareto-optimal in 100% of 20K LHS samples. Probabilistic UQ: zero CI overlap between SE and rocket.
> Next: Submission packaging or optional low-priority enhancements.

---

## 本题核心困难

**在三种运输技术——太空电梯、传统火箭、混合方案——之间，考虑成本、时间、可靠性、水供给和环境影响，为 100,000 人月球殖民地的 ~100M 吨运输需求找到最优方案。题面本身暗示电梯是更先进的技术，但模型必须公平比较并量化差距。**

### 困难的具体数学形式

给定：
- 总物资 M = 1.0 × 10⁸ t
- 太空电梯运力 C_e = 3 × 179,000 = 537,000 t/yr（题面给定）
- 火箭每次载荷 P_r ∈ [100, 150] t，年发射频率受基地特定约束
- ISRU 减少因子 f_isru ∈ [0, 0.85]

求最小化 {成本 C, 时间 T, 环境影响 E} 的运输策略 s ∈ {elevator, rocket, hybrid}。

**核心困难**：电梯成本最低（$240K/t）且运力固定（537K t/yr）；火箭成本高 8.3× 且运力低 10.8×（~50K t/yr）；任何单一路径在无 ISRU 时都需要百年尺度。但 ISRU 假设本身具有不确定性。

---

## 关键建模洞察 (Segments 1-3)

### 洞察 1 (ISRU 是必要条件)
无 ISRU 时，即使全部使用 3 个 Galactic Harbours，运输 100M 吨需要 **189 年**。ISRU 使电梯方案时间降至 **58 年**（中度 ISRU, 70%），首次进入合理规划区间。

### 洞察 2 (电梯是 Pareto 最优)
在 0-100% 电梯/火箭混合扫描中，**100% 电梯总是 Pareto 前沿上唯一的点**。火箭只能以极高成本换取极低吞吐量——例如在 ISRU 下 50 年约束无可行解，75 年及以上约束全部为 100% SE。

### 洞察 3 (成本差异跨越数量级)
- 电梯每吨成本（含 apex→Moon 火箭）：$240,000/t
- 火箭每吨成本：$2,000,000/t
- SE vs Rocket NPV (3%)：$3.5T vs $8.5T

### 洞察 4 (环境影响差距更大)
电梯间接 CO₂ = 1.5 Mt（假设可再生能源）；火箭直接 CO₂ = 243 Mt + 黑碳排放。差距 **162×**。

### 洞察 5 (非完美运行不改变排序)
所有可靠性场景下，100% SE 保持 Pareto 最优。SE 与火箭的吞吐量差距从完美条件的 **10.8×** 扩大到挑战条件的 **12.4×**，因为电梯的失效模式影响更小。

### 洞察 6 (简单吞吐量比较已决定排序)
论文 Section 3.5 明确承认：基本除法（SE: 537K t/yr vs Rocket: 50K t/yr）已确定排序。所有精细化模型的价值在于**幅度估计**而非**排序决策**。

---

## 三类运输方案 Champion 表 (Round 20 Frozen)

| 方案 | State | 核心理由 | 淘汰方案 |
|------|:-----:|---------|---------|
| **主路线** | **FROZEN** | 成本 $7.2T, 时间 58yr, 环境最优, 不可靠性下仍可行 | Rocket Only ($55.2T, 603yr, 162× CO₂) |
| **混合方案** | champion | 100% SE = 唯一 Pareto 最优点 | 任何火箭分配都增加成本和/或时间 |
| **ISRU** | **FROZEN** | 使项目在 58 年内可行；文献支持的 70% | 无 ISRU (189yr) 不现实 |

### 每个子模型的 Champion 理由

| 子模型 | Champion | State | 采用理由 |
|--------|---------|:-----:|---------|
| 成本模型 | C1: Linear Rate | FROZEN | 简单透明，适合基线；±50% 敏感性已验证 |
| 时间模型 | T1: Deterministic Sequential | FROZEN | 满吞吐量线性推进，保守估计 |
| ISRU 假设 | Moderate (70%) | FROZEN | 文献支持；保守/激进作为灵敏度边界 |
| NPV 贴现 | 3% 真实贴现率 | FROZEN | 长期空间基础设施合理中值 |
| 可靠性场景 | Moderate (因子 0.885) | FROZEN | 反映真实工程环境 |
| 发射基地 | L1: Site-specific Physics | FROZEN | 637 组合验证，比均匀模型精确 2.5× |
| 水需求 | ISS-level (90% recycling) | FROZEN | 73K t/yr Earth-sourced |

---

## 最终推荐路线

**Space Elevator System + Moderate ISRU (70%)** — 推荐理由：

1. **时间可行**：58 年（2050-2108）首次进入百年以内
2. **成本可承受**：$7.2T（NPV $3.5T @ 3%），年均 $124B
3. **环境可接受**：间接 CO₂ 1.5 Mt，零大气污染
4. **风险可控**：非完美条件仅延长至 66-82 年
5. **水供给**：月球冰 + 90% 回收 + 电梯年运 73,000t = $17.5B/yr

---

## 最重要的数字和结论

| 指标 | Elevator + ISRU | Rocket Only (10-site) | 比例 |
|------|:--------------:|:-------------------:|:----:|
| 总成本 | $7.2T | $55.2T | 1 : 7.7 |
| 完成时间 | 58 yr | 603 yr | 1 : 10.4 |
| CO₂ 运营排放 | 1.5 Mt | 243 Mt | 1 : 162 |
| CO₂ 全生命周期 | 4.67 Mt (grid) / 3.23 Mt (renewable) | 735.41 Mt | 1 : 157 / 1 : 228 |
| 发射次数 | 0 | 220,935 | — |
| 年水运力需求 | 73,000 t | 73,000 t + 584 发/年 | — |

### Round 11 关键修正
火箭 timeline 从 241 年 **修正为 603 年**（2.5× 更差），因为 Round 1-4 使用均匀假设（100 发/年/基地），Round 11 使用基地特定约束。

---

## Summary Sheet 要点

- **问题**：将 ~100M 吨物资运到月球建设 100,000 人殖民地
- **核心发现**：无 ISRU 时任何方案需 >189 年；ISRU + 电梯实现 58 年完成
- **推荐方案**：Space Elevator System + 中度 ISRU
- **关键数字**：$7.2T, 58 yr, 1.5 Mt CO₂
- **环境结论**：电梯相比火箭减少 99.4% CO₂

## Recommendation Letter 要点

- ISRU 是项目时间可行的唯一路径
- Space Elevator 是最优基荷运输方式
- 火箭保留用于初始部署和关键补充
- 需建立环境监测和碳补偿计划
- **注意**：避免 "only strategy" 绝对化表述，改为 "most practical" 或 "best"

---

## 论文结构 (Final, 25 pages)

| 章节 | 内容 | 来源 | 状态 |
|:----:|------|------|:----:|
| 1. Introduction | 题目背景、核心矛盾、论文结构 | problem.md | ✅ |
| 2. Assumptions | ISRU 假设、单位系统、成本假设 | MODEL_SELECTION.md | ✅ |
| 3. Baseline Model | 变量定义、三种方案公式 + 吞吐量对比洞察 | round001 | ✅ |
| 4. ISRU & Optimization | ISRU 分析、混合扫描 Pareto、break-even、VoI | round002-003, R16, R30 | ✅ |
| 5. Refined Analysis | NPV、发射基地选择、敏感性、非线性效应、harbour staging | round004, 011, 014, R21 | ✅ |
| 6. Imperfect Operations | 可靠性场景、非完美运行下混合方案 | round006, 017 | ✅ |
| 7. Water & Environment | 水需求分析、环境影响、减排策略、full LCA | round006, 018, R26, R32 | ✅ |
| 8. Validation | 442 checks, TOPSIS MCDA, indep re-derivation, boundary analysis | all rounds | ✅ |
| 9. Recommendation | 推荐信 | | ✅ |

---

## 仍存在的问题 (Round 27 — All Resolved)

All known issues from earlier rounds have been resolved:

1. ~~**Harbour staging**~~ → ✅ **R21: 5-30% timeline increase, champion unchanged**
2. ~~**环境 LCA**~~ → ✅ **R26: Full lifecycle (manufacturing + propellant + operations) confirms 1:157-228 ratio**
3. ~~**推荐信措辞**~~ → ✅ **R22: Softened to "most practical strategy"**
4. ~~火箭 100 发/年/基地的频率假设~~ → ✅ **Round 11 已修正为基地特定约束模型**
5. ~~论文需要填充具体结果~~ → ✅ **全部 9 节已填充，23 页 PDF**

**Segment 3 status: All problem tasks complete with comprehensive verification.**

---

*Last updated: Round 65 (2026-05-09)*
*Status: Segment 7 complete (Rounds 58-65). Enhancement pass: 6 vector figures added (Pareto, TOPSIS radar, timeline bars, CO2 bars, ISRU breakeven, reliability), references expanded 5→13, recommendation letter updated with env min S6, water demand sensitivity (150 L/person/day) added. All verifications pass (55/55 paper-JSON, 12/12 independent). Paper compiles cleanly: 25 content pages + 1 AI report, 0 warnings.*

---

## Segment 9 Plan (Rounds 76-85)

### Strategy
Enhancement + packaging phase. Address 4 advisory items from adversarial judge, then create submission package.

| Round | Focus | Expected Outcome |
|:-----:|-------|-----------------|
| 76 | Baseline + plan | Verification pass, segment plan |
| 77 | NPV methodology | Check annual spend profile |
| 78 | ISRU asymmetry | Different ISRU by transport mode |
| 79 | Environmental metrics | O₃, noise, debris, land use |
| 80 | Manufacturing constraints | 367 rockets/yr feasibility + gate |
| 81 | Paper integration | Merge within 25-page limit |
| 82 | Submission packaging | ZIP archive |
| 83 | Final adversarial judge | Final CONTINUE |
| 84 | Final polish | Fix judge issues |
| 85 | Segment handoff | Scoreboard, summary |

### Paper Changes Expected
- Section 4: Add ISRU asymmetry note (2-3 sentences)
- Section 5: Add NPV methodology note (2-3 sentences)
- Section 7: Extend env impact table with O₃, noise, debris (table extension)
- Section 8: Add manufacturing constraint to limitations (2-3 sentences)
- Total: 10-15 additional sentences, compensated by tightening elsewhere

---

## Segment 4 Additions (Rounds 28-35)

### New Insights for Paper

| Insight | Round | Where to Add | Why Important |
|---------|:-----:|:-----------:|--------------|
| ISRU break-even thresholds | 30 | Section 4 | SE enters 100yr at ISRU ≥ 48%; Rocket always >500yr |
| Value of Information ($4.60T) | 30 | Section 4 | Quantifies value of early ISRU demonstration |
| TOPSIS MCDA ranking | 31 | Section 8-9 | Formal decision framework with weight sensitivity |
| Environmental minimization quantified | 32 | Section 7 | 7 strategies with cost/timeline/CO2 trade-offs |
| Water is operational, not construction | 33 | Section 7 | Zero additional timeline; $17.5B/yr ongoing |
| Boundary/robustness conditions | 34 | Section 8 | Recommendation robust to 22 parameter variations |

### Candidate Paper Section Updates

**Section 4 (ISRU)**: Add:
- ISRU break-even thresholds table
- Value of Information calculation ($4.60T)
- "ISRU determines feasibility, not ranking" conclusion

**Section 7 (Water & Environment)**: Add:
- Clear separation: construction water vs operational water
- First-year water dynamics (219K t vs steady 73K t)
- Quantified environmental minimization strategies

**Section 8 (Validation)**: Add:
- TOPSIS MCDA results (brief)
- Boundary analysis summary (robustness conditions)
- Independent re-derivation result (R29)

### Key Numbers

| New Value | Source | Section |
|-----------|:------:|:-------:|
| SE Pareto-optimal at ALL ISRU levels | R30 | 4 |
| VoI = $4.60T | R30 | 4 |
| TOPSIS: SE score 0.948-0.980 (all scenarios) | R31 | 8-9 |
| Combined env min: $7.70T, 99.6% CO2 reduction | R32 | 7 |
| Water timeline impact: 0yr additional | R33 | 7 |
| Rocket needs >10.8x capacity to compete | R34 | 8 |
| SE needs <9.3% capacity to lose | R34 | 8 |

## Segment 8 Additions (Rounds 66-75)

### New Verification Results

| Insight | Round | Where Added | Why Important |
|---------|:-----:|:-----------:|--------------|
| 5 paper inconsistencies found and fixed | 66-67 | Sections 1,6,7,8,9, Summary | Audit improved paper accuracy for MCM judging |
| Multi-factor joint sensitivity: SE wins 100% | 68-69 | Section 8 | Stronger than Round 34 "3 extremes" claim |
| Probabilistic UQ: zero CI overlap | 70-71 | Section 8 | SE 95% CI [68, 316]yr vs Rocket [507, 2639]yr |
| Asymptotic robustness: 7 simultaneous extremes | 68-69 | Section 8 | Even 1% SE capacity with anti-SE params: SE on Pareto |

### Key Numbers

| New Value | Source | Section |
|-----------|:------:|:-------:|
| SE Pareto-optimal in 100% of 20K LHS samples | R68 | 8 |
| SE timeline 95% CI [68, 316] yr | R71 | 8 |
| Rocket timeline 95% CI [507, 2639] yr | R71 | 8 |
| Most influential: ISRU fraction (ρ=-0.69), SE capacity (ρ=-0.66) | R71 | 8 |
| P(SE ≤ 100yr) = 20.0%, P(Rocket ≤ 100yr) = 0.0% | R71 | 8 |

## Segment 11 Closing-Mode Verification (Rounds 96-105)

**No paper changes in this segment.** The paper was at the 25-page limit. Segment 11 focused on independent verification and problem compliance auditing.

### New Insights
- **Problem requirement compliance audit (R98)**: 64/64 checks confirm every problem requirement is addressed in the paper
- **Adversarial judge (R99)**: CONTINUE — all claims substantiated, no blocking issues
- **Submission-readiness independently confirmed**: Problem compliance audit + adversarial judge provide independent verification

### Verification Status
- Cumulative checks: 612/612 (all passing)
- Problem compliance: 64/64
- Independent re-derivation: 12/12
- Paper-JSON consistency: 55/55
- Final verification sweep: 29/29

### Key Conclusion
The paper has been independently verified against every explicit and implicit requirement in the problem statement. All 5 problem tasks are fully addressed. The project is submission-ready.

## Segment 13 Independent Verification (Rounds 111-120)

**No paper changes in this segment.** The paper was at the 25-page limit. Segment 13 focused on independent closing-mode verification: running all verification scripts, fixing cascading issues, and confirming submission-readiness with a fresh adversarial judge.

### New Insights
- **Verification script maintenance (R111-R112)**: Fixed 3 stale/cascading issues in R98, R87, and R103 verification scripts. None were model issues — all were path references and stale thresholds.
- **Paper content audit (R113)**: Read all 9 TeX sections as MCM judge. 6 minor observations (wording, rounding, source citations). **No blocking issues.**
- **Adversarial judge (R115)**: CONTINUE — all claims substantiated, no blocking issues.

### Verification Status
- Cumulative checks: 618+ (all passing)
- R29 independent re-derivation: 12/12
- R52 paper-JSON consistency: 55/55
- R87 consolidated: 27/27
- R98 problem compliance: 64/64
- R103 final sweep: 29/29
- Paper compilation: 26 pages, 0 errors

### Key Conclusion
All verification scripts pass cleanly. Paper reads well from MCM judge perspective. Adversarial judge confirms CONTINUE. The project remains submission-ready with no changes to models or findings.
