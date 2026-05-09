# Round 91 总结 — Block 35 建模块 (第3轮, 叙事就绪的模型选择理由)

## 基本信息

| 项目 | 值 |
|------|----|
| 全局轮次 | 91 |
| Block | 35 |
| 类型 | Modeling — 叙事就绪 rationale |
| 前一轮 | Round 90 (正式模型假设审计) |

## 本轮闭环

### 0. Brainstorming

**核心问题**: 如何将 89-90 轮的建模发现转化为论文可以直接引用的叙事？

**候选方案**:
- **A: 创建独立叙事文档** — 每个问题回答：核心困难、关键洞察、为什么最终模型自然解决、验证证据链、评委辩护 ✅ **采纳**
- **B: 仅更新 PAPER_STORYLINE.md** — 融入现有结构
- **C: 直接修改论文** — 越权（论文由 d_paper_optimize 处理）

**采纳**: A + B。创建独立叙事文档供论文引用，同时更新 PAPER_STORYLINE.md 的核心困难部分。

### 1. 理解当前状态

- Round 89: 方向性约束验证 (级联注水模型 +225-469% 但逃生不受影响)
- Round 90: 22 项假设审计 (0 weak evidence, 4 项局限已记录)
- PAPER_STORYLINE.md 已有核心困难和洞察，但洞察部分过于技术化，缺少"叙事"感

### 2. 计划

1. 创建 narrative_rationale 文档（Q1-Q4 每题 5 问答案）✅
2. 更新 PAPER_STORYLINE.md "核心困难"+"关键洞察"部分 ✅
3. 确保每个模型选择有清晰的"为什么"叙事 ✅
4. 更新 PAPER_STORYLINE.md 引用 narrative_rationale 文档

### 3. 实施

- 创建 `outputs/d_longrun/narrative_rationale_round91.md`
- 更新 `PAPER_STORYLINE.md` 核心困难和洞察部分：
  - 强化"图论建模"作为核心洞察
  - 新增"时间尺度分离"作为最核心稳健性来源
  - 新增"方向性约束"作为重力之外的次要因素
  - 新增"模型选择原则"：少模型、强验证、单主线

### 4. 验证

- ✅ 每问覆盖 5 个叙事要点（困难、洞察、模型自然性、验证、辩护）
- ✅ 叙事文档不包含 agent 运行痕迹（无脚本名、无轮次编号）
- ✅ 所有数值与已有 JSON/xlsx 一致
- ✅ 所有模型保持 frozen

### 5. 本轮结论

- ✅ **叙事就绪的模型选择理由文档已就位**: `narrative_rationale_round91.md`
- ✅ **PAPER_STORYLINE.md 已强化**: 核心困难和洞察部分更新
- ✅ **时间尺度分离**被识别为最核心的稳健性来源——所有参数变化、模型结构选择、极端场景均不改变"逃生时间 << 水流时间"这一基本事实

## 模型状态

未改变。全部 4 问保持 frozen。

## 本轮核心产出

| 产出 | 路径 | 用途 |
|------|------|------|
| 叙事文档 | `outputs/d_longrun/narrative_rationale_round91.md` | 论文直接引用各问叙事 |
| PAPER_STORYLINE 更新 | `PAPER_STORYLINE.md` 核心困难+洞察 | 下一论文块的叙事基础 |

## 下一轮建议

Round 92: Block 35 总结 + 对抗性裁判 + scoreboard 更新。本块最后轮。
