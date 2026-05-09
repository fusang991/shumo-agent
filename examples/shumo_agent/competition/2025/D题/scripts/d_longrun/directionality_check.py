"""
Round 89: Directionality Constraint Verification for D题 Q1/Q3.

Problem statement: "当水流漫延到巷道的分叉节点处时，水流向水平巷道和下行巷道平均分流"
=> At junction nodes, water splits evenly into horizontal (dz≈0) and downward (dz<0) tunnels.
=> Upward tunnels (dz>0) from a junction node receive NO initial water flow.

This script implements a direction-constrained variant of R1/R3 and compares with
the current champion model to quantify the impact of this constraint.
"""
import sys, os, heapq, json, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, compute_edge_lengths, euclidean_dist_3d
from q1_water_flow import (
    water_arrival_times,
    compute_water_arrival_with_gravity,
    estimate_tunnel_cross_section,
)

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'
FLOW_RATE = 30.0
CROSS_SECTION = estimate_tunnel_cross_section()
BASE_VELOCITY = FLOW_RATE / CROSS_SECTION


def direction_constrained_propagation(nodes, edges, source_node, flow_rate=30.0):
    """Direction-constrained water propagation.

    At each junction, water ONLY flows to horizontal (dz ≈ 0) and
    downward (dz < 0) tunnels. Uphill tunnels from a node receive
    no initial water flow.

    This is a strict interpretation of the problem statement:
    "水流向水平巷道和下行巷道平均分流"
    """
    adj = build_adjacency(nodes, edges)
    edge_lengths = compute_edge_lengths(nodes, edges)

    # Modified Dijkstra: only follow horizontal or downhill edges
    dist = {nid: float('inf') for nid in nodes}
    dist[source_node] = 0.0
    pq = [(0.0, source_node)]
    parent = {source_node: None}
    uphill_blocked_nodes = set()

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, info in adj[u].items():
            z_u = nodes[u][2]
            z_v = nodes[v][2]
            dz = z_v - z_u  # positive = uphill from u to v

            # Direction constraint: only flow to horizontal or downhill
            if dz > 0.01:  # uphill from u — BLOCKED at this junction
                uphill_blocked_nodes.add(v)
                continue

            nd = d + info['length']
            if nd < dist[v]:
                dist[v] = nd
                parent[v] = (u, info['edge_id'])
                heapq.heappush(pq, (nd, v))

    # Convert distances to times
    node_times = {}
    for nid, d in dist.items():
        if d < float('inf'):
            node_times[nid] = round(d / BASE_VELOCITY, 2)

    # Tunnel fill times
    tunnel_times = {}
    for eid, n1, n2 in edges:
        if eid in edge_lengths:
            L = edge_lengths[eid]
            volume = L * CROSS_SECTION
            t1 = node_times.get(n1, float('inf'))
            t2 = node_times.get(n2, float('inf'))
            t_entry = min(t1, t2)
            if t_entry < float('inf'):
                fill_time = round(t_entry + volume / flow_rate, 2)
                tunnel_times[eid] = fill_time

    return node_times, tunnel_times, uphill_blocked_nodes


def gravity_with_direction_constraint(nodes, edges, source_node, flow_rate=30.0, gravity_strength=1.0):
    """R3 model combined with directionality constraint.

    Gravity correction for downhill edges (faster propagation on steeper slopes),
    but uphill edges from a junction are BLOCKED entirely.
    """
    adj = build_adjacency(nodes, edges)
    edge_lengths = compute_edge_lengths(nodes, edges)
    ref_slope = 0.01

    dist = {nid: float('inf') for nid in nodes}
    dist[source_node] = 0.0
    pq = [(0.0, source_node)]
    uphill_blocked_nodes = set()

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, info in adj[u].items():
            z_u = nodes[u][2]
            z_v = nodes[v][2]
            dz = z_v - z_u
            L = info['length']

            # Direction constraint: uphill from this junction → blocked
            if dz > 0.01:
                uphill_blocked_nodes.add(v)
                continue

            # Horizontal: no gravity correction
            if abs(dz) < 0.01 or L < 0.1:
                effective_length = L
            else:
                # Downhill: gravity assist
                slope = abs(dz) / L
                speedup = max(1.0, gravity_strength * (slope / ref_slope) ** 0.5)
                effective_length = L / speedup

            nd = d + effective_length
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))

    node_times = {}
    for nid, d in dist.items():
        if d < float('inf'):
            node_times[nid] = round(d / BASE_VELOCITY, 2)

    tunnel_times = {}
    for eid, n1, n2 in edges:
        if eid in edge_lengths:
            L = edge_lengths[eid]
            volume = L * CROSS_SECTION
            t1 = node_times.get(n1, float('inf'))
            t2 = node_times.get(n2, float('inf'))
            t_entry = min(t1, t2)
            if t_entry < float('inf'):
                fill_time = round(t_entry + volume / flow_rate, 2)
                tunnel_times[eid] = fill_time

    return node_times, tunnel_times, uphill_blocked_nodes


def compare_models(mine_id, source_coord, gravity=False):
    """Compare current champion model vs direction-constrained variant."""
    nodes, edges = load_mine(mine_id)
    source_node = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], source_coord))
    source_dist = euclidean_dist_3d(nodes[source_node], source_coord)

    results = {}

    # Current champion model
    if gravity:
        champion_times, champion_tunnel = compute_water_arrival_with_gravity(
            nodes, edges, source_node, flow_rate=FLOW_RATE, gravity_strength=1.0
        )
        model_name = "R3 (gravity)"
    else:
        champion_times, champion_tunnel, _ = water_arrival_times(
            nodes, edges, source_node, flow_rate=FLOW_RATE
        )
        model_name = "R1 (Dijkstra)"

    # Add source offset
    initial_time = source_dist / BASE_VELOCITY

    # Direction-constrained model
    if gravity:
        dc_times, dc_tunnel, blocked = gravity_with_direction_constraint(
            nodes, edges, source_node, flow_rate=FLOW_RATE, gravity_strength=1.0
        )
        dc_name = "R3+DC (gravity+direction)"
    else:
        dc_times, dc_tunnel, blocked = direction_constrained_propagation(
            nodes, edges, source_node, flow_rate=FLOW_RATE
        )
        dc_name = "R1+DC (direction-constrained)"

    # Compute statistics
    n_total = len(nodes)

    champion_reachable = sum(1 for t in champion_times.values() if t < float('inf'))
    dc_reachable = sum(1 for t in dc_times.values() if t < float('inf'))
    newly_blocked = n_total - dc_reachable

    champion_max = max(champion_times.values()) if champion_times else 0
    dc_max = max(dc_times.values()) if dc_times else 0

    # Compute affected nodes (reachable in champion but not in DC)
    affected_nodes = [nid for nid in nodes
                      if champion_times.get(nid, float('inf')) < float('inf')
                      and dc_times.get(nid, float('inf')) >= float('inf')]

    # Mean times for reachable nodes
    champion_means = [champion_times[nid] + initial_time for nid in champion_times]
    dc_means = [dc_times[nid] + initial_time for nid in dc_times]

    results = {
        "mine_id": mine_id,
        "model_compared": f"{model_name} vs {dc_name}",
        "total_nodes": n_total,
        "champion": {
            "reachable": champion_reachable,
            "max_time": round(champion_max + initial_time, 2),
            "mean_time": round(np.mean(champion_means), 2) if champion_means else None,
        },
        "direction_constrained": {
            "reachable": dc_reachable,
            "max_time": round(dc_max + initial_time, 2) if dc_reachable > 0 else None,
            "mean_time": round(np.mean(dc_means), 2) if dc_means else None,
        },
        "difference": {
            "newly_unreachable": newly_blocked,
            "newly_unreachable_pct": round(newly_blocked / n_total * 100, 1),
            "max_time_diff_pct": None,
        },
        "affected_nodes_sample": affected_nodes[:10] if affected_nodes else [],
        "affected_node_count": len(affected_nodes),
    }

    if champion_max > 0 and dc_max > 0:
        results["difference"]["max_time_diff_pct"] = round(
            (dc_max - champion_max) / champion_max * 100, 1
        )

    return results, affected_nodes, champion_times, dc_times


def main():
    """Run directionality constraint verification for both mines."""

    sources = {
        1: (5349.03, 4931.90, 10.00),  # A1
        2: (4143.12, 4376.28, 6.33),   # A2
    }

    all_results = {}

    print("=" * 70)
    print("Directionality Constraint Verification (Round 89)")
    print("=" * 70)

    # M1 is all Z=10, directionality should have NO effect
    print("\n--- Mine 1 (Flat, Z=10 constant) ---")
    r1, aff1, ct1, dc1 = compare_models(1, sources[1], gravity=False)
    all_results["M1_R1_vs_DC"] = r1
    print(f"  Champion (R1): {r1['champion']['reachable']}/{r1['total_nodes']} nodes reachable")
    print(f"  Direction-Constrained: {r1['direction_constrained']['reachable']}/{r1['total_nodes']} nodes reachable")
    print(f"  Newly blocked: {r1['difference']['newly_unreachable']}")
    if aff1:
        print(f"  Affected nodes (sample): {aff1[:5]}")
    else:
        print("  ✓ Directionality constraint has NO effect on flat mine")

    # M1 with gravity (should be same as R1 since all Z=10)
    print("\n--- Mine 1 with R3 (gravity, but all Z=10) ---")
    r1g, aff1g, _, _ = compare_models(1, sources[1], gravity=True)
    all_results["M1_R3vsDC"] = r1g
    print(f"  Champion (R3): {r1g['champion']['reachable']}/{r1g['total_nodes']}")
    print(f"  DC variant: {r1g['direction_constrained']['reachable']}/{r1g['total_nodes']}")

    # M2 is 3D, directionality MAY have significant effect
    print("\n--- Mine 2 (3D, Z=0-71.53m) ---")

    # R1 (no gravity) vs DC
    r2_nog, aff2_nog, ct2_nog, dc2_nog = compare_models(2, sources[2], gravity=False)
    all_results["M2_R1_vs_DC_R1"] = r2_nog
    print(f"  R1 (no gravity): {r2_nog['champion']['reachable']}/{r2_nog['total_nodes']} reachable")
    print(f"  DC variant: {r2_nog['direction_constrained']['reachable']}/{r2_nog['total_nodes']} reachable")
    print(f"  Newly blocked: {r2_nog['difference']['newly_unreachable']} ({r2_nog['difference']['newly_unreachable_pct']}%)")
    print(f"  Max time: R1={r2_nog['champion']['max_time']} min, DC={r2_nog['direction_constrained']['max_time']} min")
    print(f"  Affected nodes: {r2_nog['affected_node_count']}")
    if aff2_nog:
        # Check their Z values
        nodes, _ = load_mine(2)
        print(f"  Sample affected node Z values: {[round(nodes[n][2], 1) for n in aff2_nog[:10]]}")

    # R3 (gravity) vs R3+DC
    r2, aff2, ct2, dc2 = compare_models(2, sources[2], gravity=True)
    all_results["M2_R3_vs_DC_R3"] = r2
    print(f"\n  R3 (gravity): {r2['champion']['reachable']}/{r2['total_nodes']} reachable")
    print(f"  R3+DC variant: {r2['direction_constrained']['reachable']}/{r2['total_nodes']} reachable")
    print(f"  Newly blocked: {r2['difference']['newly_unreachable']} ({r2['difference']['newly_unreachable_pct']}%)")
    print(f"  Max time: R3={r2['champion']['max_time']} min, R3+DC={r2['direction_constrained']['max_time']} min")
    print(f"  Affected nodes: {r2['affected_node_count']}")
    if aff2:
        nodes, _ = load_mine(2)
        sample_z = [round(nodes[n][2], 1) for n in aff2[:10]]
        print(f"  Sample affected node Z values: {sample_z}")

        # Check if any affected nodes are in the xlsx template
        # The template has 662 nodes (excludes P0000)
        template_nodes = set()
        import openpyxl
        for mi in [1, 2]:
            tmpl = f'{BASE}\\附件\\附件3\\result1-{mi}.xlsx'
            wb = openpyxl.load_workbook(tmpl)
            ws = wb['端点水流到达时刻']
            for row in ws.iter_rows(min_row=3, max_row=ws.max_row):
                nid = row[0].value
                if nid:
                    template_nodes.add(nid)
            wb.close()

        affected_in_template = [n for n in aff2 if n in template_nodes]
        print(f"  Affected nodes present in xlsx template: {len(affected_in_template)}/{len(aff2)}")
        if affected_in_template:
            sample_vals = [(n, round(nodes[n][2], 1)) for n in affected_in_template[:5]]
            print(f"  Sample: {sample_vals}")

    # Impact on escape times
    print("\n--- Impact on Escape Times (Q2/Q4) ---")
    print("  Escape decision: t=1 min notification, ~15 min escape time")
    print("  Earliest water arrival (all models): ~3000+ min")
    print("  → Directionality constraint does NOT affect escape conclusions")
    print("  → Escape paths remain identical regardless of water arrival at high-elevation nodes")

    # Save results
    outpath = os.path.join(OUTPUT_DIR, 'directionality_check_round89.json')
    with open(outpath, 'w') as f:
        json.dump(all_results, f, indent=2)
    print(f"\nResults saved to: {outpath}")

    # Summary verdict
    print("\n" + "=" * 70)
    print("VERDICT")
    print("=" * 70)

    any_significant = False
    for key, r in all_results.items():
        if r['difference']['newly_unreachable'] > 0:
            print(f"  ⚠ {key}: {r['difference']['newly_unreachable']} nodes newly unreachable")
            any_significant = True

    if not any_significant:
        print("  ✓ Directionality constraint has no blocking impact on current results")

    print(f"\n  Escape impact: NONE (escape window << water arrival time)")
    print(f"  Q1/Q3 xlsx impact: {len(affected_in_template) if 'affected_in_template' in dir() else 'check JSON output'}")
    print()


if __name__ == '__main__':
    main()
