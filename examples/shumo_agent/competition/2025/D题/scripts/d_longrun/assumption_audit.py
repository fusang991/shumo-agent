"""
Round 90: Formal Model Assumption Audit

Documents every assumption across D problem models (Q1-Q4),
with evidence, impact assessment, and falsifiability check.

This is a documentation and analysis script, not a model implementation.
"""
import sys, os, json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'


def get_mine_stats():
    """Get basic mine stats for context."""
    stats = {}
    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        zs = [c[2] for c in nodes.values()]
        stats[mid] = {
            "n_nodes": len(nodes),
            "n_edges": len(edges),
            "z_range": f"{min(zs):.2f} - {max(zs):.2f}",
            "z_mean": sum(zs) / len(zs),
        }
    return stats


def assumption_audit():
    """Comprehensive assumption audit."""

    stats = get_mine_stats()

    assumptions = {
        # ============ Q1/Q3: Water Flow ============
        "A01_flow_velocity_uniform": {
            "model": "Q1/Q3",
            "assumption": "水流速度恒定 v = Q/A，忽略瞬态效应（压力波、涌浪、充满后承压流）",
            "type": "physics_simplification",
            "evidence": "题面未指定瞬态模型。Manning 物理模型对比确认结构差异 ~14% (M2 max)。Q 安全因子 14-33x 覆盖瞬态加速。",
            "evidence_strength": "strong",
            "impact_if_wrong": "低估早期水流速度。但 Q 安全因子和 Manning 对比表明结论鲁棒。",
            "impact_on_escape": "none",
            "falsifiability": "需要实测突水传播数据。不可在当前数据下证伪。",
            "status": "accepted_with_validation",
            "mitigation": "Manning 交叉模型验证 + Q 敏感性分析 + R2 上界参考",
        },
        "A02_dijkstra_propagation": {
            "model": "Q1/Q3",
            "assumption": "水流沿 Dijkstra 最短路径传播，忽略同时多路径充填和回流",
            "type": "physics_simplification",
            "evidence": "单调性检查 0/975 违规。R2 体积模型 2.9x 上界确认 Dijkstra 不是病态快。级联注水模型对比（Round 89）确认方向性偏差。",
            "evidence_strength": "strong",
            "impact_if_wrong": "低估某些节点的到达时间（通过迂回路径可能更快或更慢）。R2 上界提供保守参考。",
            "impact_on_escape": "none",
            "falsifiability": "需要真实水流到达数据。不可在当前数据下证伪。",
            "status": "accepted_with_validation",
            "mitigation": "R2 体积模型上界验证 + 级联注水模型结构对比",
        },
        "A03_flow_splitting_equal": {
            "model": "Q1/Q3",
            "assumption": "水流在分叉节点处向所有出口平均分流，忽略体积加权或方向加权",
            "type": "physics_simplification",
            "evidence": "等分 vs 体积加权分流差异 <2.5% (Round 18)。等分更保守（安全侧）。",
            "evidence_strength": "strong",
            "impact_if_wrong": "分流比例偏差影响各个支路的水量分配，平均影响 <2.5%。",
            "impact_on_escape": "none",
            "falsifiability": "体积加权分流已实现并对比，差异可忽略。",
            "status": "closed",
            "mitigation": "等分/体积加权交叉验证 (Round 18)",
        },
        "A04_directionality_constraint": {
            "model": "Q1/Q3",
            "assumption": "水流可向所有方向传播（Dijkstra 无方向约束），而非仅水平/下行巷道",
            "type": "problem_interpretation",
            "evidence": "题面规定'水流向水平巷道和下行巷道平均分流'。当前 R3 通过重力修正减缓上行速度但未阻断。级联注水模型（Round 89）量化偏差 225-469%。",
            "evidence_strength": "medium",
            "impact_if_wrong": "M2 上行节点到达时间被低估 225-469%。不影响逃生结论（到达时间仍远 > 逃生窗口）。",
            "impact_on_escape": "none",
            "falsifiability": "物理上水确实能通过充满后承压上行，因此级联注水模型可能是更正确的解读。",
            "status": "acknowledged_limitation",
            "mitigation": "Round 89 级联模型对比 + MODEL_SELECTION.md 记录",
        },
        "A05_gravity_correction_symmetric": {
            "model": "Q1/Q3 (R3)",
            "assumption": "重力修正采用对称方式：下坡加速（√(slope/ref)）和上坡减速（线性，3x cap），α 参数相同",
            "type": "physics_approximation",
            "evidence": "Manning 物理模型对比显示非对称性（下坡极快 17-172x，上坡极慢 0.15-0.6x）。R3 对称修正与 Manning 非对称物理不一致。",
            "evidence_strength": "strong",
            "impact_if_wrong": "R3 对称修正给出保守估计（上坡减速不足但下坡加速不足，净效果安全侧）。Manning 模型确认全部工人安全。",
            "impact_on_escape": "none",
            "falsifiability": "Manning 物理模型已实现并对比。结构差异不可参数化消除。",
            "status": "closed",
            "mitigation": "Manning 物理模型对比 (Round 26) + 报告重力效应范围 [6.6%, 38.4%]",
        },
        "A06_source_matching": {
            "model": "Q1/Q3",
            "assumption": "突水源连接到最近的图节点，初始偏移距离按均匀流速计算时间",
            "type": "geometric_approximation",
            "evidence": "M1 源偏移 198m, M2 源偏移 65m。偏移一致化后（Round 21）所有敏感性数值与管线一致。",
            "evidence_strength": "strong",
            "impact_if_wrong": "偏移距离误差最多影响几十米对应的时间（~10 min vs 3000+ min）。不影响结论。",
            "impact_on_escape": "none",
            "falsifiability": "已检查最近节点距离，确认无歧义。",
            "status": "closed",
            "mitigation": "偏移一致化修复 (Round 21)",
        },
        "A07_tunnel_cross_section": {
            "model": "Q1/Q3",
            "assumption": "巷道断面 12 m² (4m × 3m 矩形)，忽略拱形断面",
            "type": "geometry_simplification",
            "evidence": "题面给出巷道断面为宽 4m、高 3m 的矩形。12 m² 是题设值。",
            "evidence_strength": "strong (by problem statement)",
            "impact_if_wrong": "截面积 A=4~20 m² 敏感性分析显示最大时间范围 1039~5196 min。结论跨截面积鲁棒。",
            "impact_on_escape": "none (escape << water arrival)",
            "falsifiability": "题面明确给定矩形断面 4m × 3m。",
            "status": "closed",
            "mitigation": "截面积敏感性分析 (Round 6)",
        },
        "A08_initial_water_depth": {
            "model": "Q1/Q3",
            "assumption": "初始水位 0.1m（水流首次到达后能保持的高度）",
            "type": "problem_statement",
            "evidence": "题面明确给出 0.1m 初始水位。",
            "evidence_strength": "strong (by problem statement)",
            "impact_if_wrong": "初始水位影响深度内插斜率。已在 0.3m 判据下验证不影响逃生。",
            "impact_on_escape": "none",
            "falsifiability": "题面给定值。",
            "status": "closed",
            "mitigation": "题面约束，无需验证",
        },
        "A09_linear_tunnel_filling": {
            "model": "Q1/Q3",
            "assumption": "巷道线性充水：水深从 0 线性增加到 3m，从 entry_time 到 fill_time",
            "type": "physics_simplification",
            "evidence": "合理近似。线性插值在验证中一致使用。",
            "evidence_strength": "medium",
            "impact_if_wrong": "非线性填充改变特定时刻水深。0.3m 判据涉及水深阈值，但 3000+ min 到达 vs 18 min 逃生意味着水深始终为 0。",
            "impact_on_escape": "none (water hasn't arrived during escape)",
            "falsifiability": "需要真实注水数据。不可在当前数据下证伪。",
            "status": "accepted_approximation",
            "mitigation": "在论文 §7 记录为简化假设",
        },
        "A10_dual_source_independent": {
            "model": "Q3",
            "assumption": "双源独立传播后取较早到达时间，忽略水流的交互和合流效应",
            "type": "physics_simplification",
            "evidence": "双源间距大（M1: A1→B1 ~1400m, M2: A2→B2 ~2200m）。第二源延迟 4-5 min。合流效应发生在两个水源的传播前缘相遇时。",
            "evidence_strength": "medium",
            "impact_if_wrong": "合流区水流速度可能短暂变化。但逃生窗口 18 min << 水流时间，不影响逃生。",
            "impact_on_escape": "none",
            "falsifiability": "可模拟合流模型，但合流对逃生的影响仍为零。",
            "status": "accepted_approximation",
            "mitigation": "已在论文和验证中记录为简化",
        },
        "A11_flow_rate_constant": {
            "model": "Q1/Q3",
            "assumption": "突水流量恒定为 30 m³/min",
            "type": "problem_statement",
            "evidence": "题面给出'各突水点的突水量均为 30 m³/min'。",
            "evidence_strength": "strong (by problem statement)",
            "impact_if_wrong": "Q=10~300 m³/min 敏感性分析（Round 18）显示所有场景下工人安全。Q 安全因子 M1=33x, M2=14x。",
            "impact_on_escape": "none (Q=300x 仍安全)",
            "falsifiability": "题面给定值。敏感性已验证。",
            "status": "closed",
            "mitigation": "Q 敏感性分析 (Round 18) + 双应力分析 (Q=300 × 半速)",
        },

        # ============ Q2/Q4: Escape ============
        "A12_walking_speeds": {
            "model": "Q2/Q4",
            "assumption": "步行速度严格按题面：干巷 4m/s, 逆水 ≤0.3m 时 1m/s, 顺水 ≤0.3m 时 2m/s, >0.3m 不通行",
            "type": "problem_statement",
            "evidence": "严格遵循题面规则。所有逃生路径使用此速度规则验证。",
            "evidence_strength": "strong (by problem statement)",
            "impact_if_wrong": "速度敏感性（Round 23）显示 6 种速度场景（含 0.5 m/s 爬行）全部安全。",
            "impact_on_escape": "all_workers_safe_in_all_scenarios",
            "falsifiability": "题面给定值。速度敏感性已覆盖极端情况。",
            "status": "closed",
            "mitigation": "步行速度敏感性分析 (Round 23)",
        },
        "A13_notification_time": {
            "model": "Q2/Q4",
            "assumption": "Q2: 突水 1 分钟后发布逃生通知; Q4: 第二突水点突水 1 分钟后调整方案",
            "type": "problem_statement",
            "evidence": "题面明确给出。通知延迟敏感性（Round 35）确认延迟到 60 min 仍安全。",
            "evidence_strength": "strong (by problem statement + sensitivity)",
            "impact_if_wrong": "通知延迟 60 min 内不影响安全。更长的延迟可能影响。",
            "impact_on_escape": "safe_within_60min_delay",
            "falsifiability": "通知延迟敏感性已分析 (Round 35)",
            "status": "closed",
            "mitigation": "通知延迟敏感性分析",
        },
        "A14_water_depth_threshold": {
            "model": "Q2/Q4",
            "assumption": "水深 ≤0.3m 时可涉水通行（按方向定速），>0.3m 不可通行",
            "type": "problem_statement",
            "evidence": "题面明确给出。0.3m 是判据边界。",
            "evidence_strength": "strong (by problem statement)",
            "impact_if_wrong": "阈值变化可能改变某些路径可用性。但水深在逃生窗口内始终为 0（水未到达）。",
            "impact_on_escape": "none (depth=0 during escape)",
            "falsifiability": "题面给定值。实际逃生时水深=0 使阈值无关。",
            "status": "closed",
            "mitigation": "题面约束",
        },
        "A15_water_depth_interpolation": {
            "model": "Q2/Q4",
            "assumption": "水深(t) = 3 × (t - entry_time) / (fill_time - entry_time)，线性内插",
            "type": "physics_simplification",
            "evidence": "线性近似，在物理上合理。逃生时(t=1~18 min)水深对所有节点=0。",
            "evidence_strength": "medium",
            "impact_if_wrong": "不影响逃生（水深始终为 0）。",
            "impact_on_escape": "none",
            "falsifiability": "不影响任何结论。",
            "status": "accepted_approximation",
            "mitigation": "无必要；不影响逃生",
        },
        "A16_dijkstra_escape": {
            "model": "Q2/Q4",
            "assumption": "逃生路径 = Time-Dependent Dijkstra 最短时间路径，忽略人群密度和恐慌行为",
            "type": "path_planning",
            "evidence": "拥堵分析（Round 65）确认工人不同时占用共享巷道段，拥堵 <0.001 min。独立逃生假设成立。",
            "evidence_strength": "strong",
            "impact_if_wrong": "拥堵可能增加逃生时间。但量化后 <0.001 min，可忽略。",
            "impact_on_escape": "negligible (<0.001 min)",
            "falsifiability": "行人流拥堵分析已独立验证 (Round 65)",
            "status": "closed",
            "mitigation": "逃生拥堵分析 (Round 65)",
        },
        "A17_simultaneous_start": {
            "model": "Q2/Q4",
            "assumption": "所有工人在通知后立即同时开始逃生",
            "type": "operational_simplification",
            "evidence": "合理操作假设。通知发出后工人立即响应。",
            "evidence_strength": "medium",
            "impact_if_wrong": "错峰逃生减少拥堵（已验证的拥堵 <0.001 min）。同时开始是最坏情况。",
            "impact_on_escape": "conservative (worst case)",
            "falsifiability": "不影响结论（同时开始是最保守假设）。",
            "status": "accepted_approximation",
            "mitigation": "已是最保守假设",
        },
        "A18_exit_always_available": {
            "model": "Q2/Q4",
            "assumption": "出口始终可用（不被水淹没、不坍塌）",
            "type": "operational_simplification",
            "evidence": "出口位于地面标高，理论上不被矿井水淹没。M2 出口 Z=36.15/8.69m。",
            "evidence_strength": "medium",
            "impact_if_wrong": "出口阻塞需要备用出口。当前每个矿井有 2 个出口。如果均阻塞则工人需其他逃生方式。",
            "impact_on_escape": "potential (if both exits blocked)",
            "falsifiability": "需要出口状态数据。无数据支撑进一步分析。",
            "status": "acknowledged_limitation",
            "mitigation": "论文 §7 记录为局限性。每个矿井 2 出口降低同时阻塞概率。",
        },
        "A19_independent_escape": {
            "model": "Q2/Q4",
            "assumption": "工人独立逃生，互不干扰",
            "type": "operational_simplification",
            "evidence": "拥堵分析确认工人路径在时域上分离。同一巷道段被两个工人同时占用概率极低。",
            "evidence_strength": "verified (Round 65)",
            "impact_if_wrong": "已量化拥堵 <0.001 min，可忽略。",
            "impact_on_escape": "negligible",
            "falsifiability": "行人流拥堵分析已独立验证。",
            "status": "closed",
            "mitigation": "逃生拥堵分析 (Round 65)",
        },
        "A20_tunnel_segment_traversable": {
            "model": "Q2/Q4",
            "assumption": "水深 >0.3m 时巷道完全不可通行（二值判据）",
            "type": "problem_statement",
            "evidence": "题面：'当巷道内水面高度为超过 0.3 m 时，不建议涉水通行'→ 实现为不可通行。",
            "evidence_strength": "strong (by problem statement)",
            "impact_if_wrong": "若 >0.3m 仍可缓慢通行，则部分边界情况路径可用。但水深在逃生窗口内始终为 0。",
            "impact_on_escape": "none (depth=0 during escape)",
            "falsifiability": "题面给出的是'不建议'而非'禁止'，但严格实现为不可通行是合理和安全侧选择。",
            "status": "accepted",
            "mitigation": "题面解读选择",
        },
        # ============ Cross-cutting ============
        "A21_mine_network_static": {
            "model": "All",
            "assumption": "矿井网络结构在逃生过程中不变（无坍塌、无二次突水）",
            "type": "operational_simplification",
            "evidence": "题面未提供动态网络数据。二次灾害（坍塌、爆炸、毒气）无法建模。",
            "evidence_strength": "weak (no data available)",
            "impact_if_wrong": "网络结构变化可能阻塞逃生路径。但无数据支撑进一步分析。",
            "impact_on_escape": "unknown but bounded",
            "falsifiability": "需要动态网络数据。当前数据不支持量化。",
            "status": "acknowledged_limitation",
            "mitigation": "论文 §7 记录为局限性",
        },
        "A22_toxicity_gas_ignored": {
            "model": "All",
            "assumption": "忽略突水伴随的毒气、爆炸等次生灾害",
            "type": "scope_limitation",
            "evidence": "题面仅关注水流漫延和逃生，未提供毒气/爆炸数据。多约束框架（Round 31）可扩展但无数据支持。",
            "evidence_strength": "weak (out of scope)",
            "impact_if_wrong": "毒气可能比水流更快扩散并威胁工人。逃生路径可能需要考虑气体浓度。",
            "impact_on_escape": "unknown (out of scope)",
            "falsifiability": "无数据。论文 §7 已记录。",
            "status": "acknowledged_limitation",
            "mitigation": "论文 §7 记录。多约束框架提供扩展接口。",
        },
    }

    # Summary by status
    status_counts = {}
    for aid, a in assumptions.items():
        s = a["status"]
        status_counts[s] = status_counts.get(s, 0) + 1

    # Summary by impact
    impact_summary = {
        "none": sum(1 for a in assumptions.values() if a["impact_on_escape"] == "none"),
        "negligible": sum(1 for a in assumptions.values() if "negligible" in str(a.get("impact_on_escape", "")).lower()),
        "verified_safe": sum(1 for a in assumptions.values() if "safe" in str(a.get("impact_on_escape", "")).lower()),
        "acknowledged_limitation": sum(1 for a in assumptions.values() if a["status"] == "acknowledged_limitation"),
    }

    result = {
        "total_assumptions": len(assumptions),
        "status_summary": status_counts,
        "impact_summary": impact_summary,
        "assumptions": assumptions,
        "critical_assumptions": [
            aid for aid, a in assumptions.items()
            if a.get("impact_on_escape") in ("potential", "unknown but bounded", "unknown (out of scope)")
        ],
    }

    return result


def print_audit_report(result):
    """Print formatted audit report."""
    print("=" * 80)
    print("FORMAL MODEL ASSUMPTION AUDIT — D Problem (Round 90)")
    print("=" * 80)

    # Overview
    print(f"\nTotal assumptions documented: {result['total_assumptions']}")
    print(f"\nStatus distribution:")
    for s, c in sorted(result["status_summary"].items()):
        print(f"  {s}: {c}")

    print(f"\nImpact on escape:")
    for s, c in sorted(result["impact_summary"].items()):
        print(f"  {s}: {c}")

    # Critical assumptions
    print(f"\n{'='*80}")
    print("CRITICAL ASSUMPTIONS (potential/unknown escape impact)")
    print("=" * 80)
    for aid in result["critical_assumptions"]:
        a = result["assumptions"][aid]
        print(f"\n[{aid}] {a['assumption']}")
        print(f"  Model: {a['model']}")
        print(f"  Impact: {a['impact_on_escape']}")
        print(f"  Evidence: {a['evidence']}")
        print(f"  Status: {a['status']}")
        print(f"  Mitigation: {a['mitigation']}")

    # All assumptions with weak evidence
    print(f"\n{'='*80}")
    print("ASSUMPTIONS WITH WEAK EVIDENCE")
    print("=" * 80)
    weak = [(aid, a) for aid, a in result["assumptions"].items()
            if a["evidence_strength"] == "weak"]
    if weak:
        for aid, a in weak:
            print(f"\n[{aid}] {a['assumption']}")
            print(f"  Impact on escape: {a['impact_on_escape']}")
            print(f"  Status: {a['status']}")
    else:
        print("  None — all weak-evidence assumptions already addressed.")

    # Status that still need attention
    print(f"\n{'='*80}")
    print("ACTION ITEMS")
    print("=" * 80)
    actions = [(aid, a) for aid, a in result["assumptions"].items()
               if a["status"] in ("acknowledged_limitation", "accepted_approximation",
                                  "accepted_with_validation")]
    if actions:
        for aid, a in actions:
            print(f"  [{a['status']}] {aid}: {a['assumption'][:60]}...")
    else:
        print("  All assumptions closed or verified.")

    return result


def main():
    result = assumption_audit()

    # Print report
    print_audit_report(result)

    # Save
    outpath = os.path.join(OUTPUT_DIR, 'assumption_audit_round90.json')
    with open(outpath, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\nAudit saved to: {outpath}")

    # Update MODEL_SELECTION.md appendix
    print(f"\nRun: update MODEL_SELECTION.md with assumption audit summary.")
    print(f"\nDone.")


if __name__ == '__main__':
    main()
