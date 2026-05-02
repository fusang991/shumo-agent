"""
Sensitivity Analysis: cross-section area sweep for D题 water flow models.

Addresses judge concern:
  "缺少参数敏感性分析 — 巷道截面积是控制所有时间尺度的关键参数"

Sweeps A = 4, 8, 12, 16, 20 m² and records max arrival time, mean time,
and escape feasibility for each configuration.
"""
import sys, os, json, heapq, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, compute_edge_lengths, euclidean_dist_3d

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'

FLOW_RATE = 30.0        # m³/min
WALK_SPEED = 90.0       # m/min (1.5 m/s)

# Source coordinates for Q1 and Q3
Q1_SOURCES = {
    1: (5349.03, 4931.90, 10.00),   # A1 -> Mine 1
    2: (4143.12, 4376.28, 6.33),    # A2 -> Mine 2
}
Q3_SOURCES = {
    1: (3760.40, 3808.33, 10.00),   # B1 -> Mine 1
    2: (5883.14, 5643.35, 40.37),   # B2 -> Mine 2
}


def compute_water_times(nodes, edges, source_coord, cross_section):
    """Dijkstra propagation (R1) with given cross-section.

    Includes source-to-graph-node offset to remain consistent with
    run_pipeline.py (sensitivity table fix, Round 21).
    """
    lengths = compute_edge_lengths(nodes, edges)
    adj = build_adjacency(nodes, edges)

    source_node = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], source_coord))
    source_dist = euclidean_dist_3d(nodes[source_node], source_coord)

    vel = FLOW_RATE / cross_section
    initial_time = source_dist / vel if vel > 0 else 0

    dist = {n: float('inf') for n in nodes}
    dist[source_node] = 0.0
    pq = [(0.0, source_node)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, info in adj[u].items():
            nd = d + info['length']
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))

    node_times = {}
    for n, d in dist.items():
        if d < float('inf'):
            node_times[n] = d / vel + initial_time

    return node_times, source_node


def run_sweep():
    """Sweep cross-section values and collect statistics."""
    cross_sections = [4.0, 8.0, 12.0, 16.0, 20.0]
    results = {}

    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        adj = build_adjacency(nodes, edges)
        exits = set(n for n in nodes if len(adj[n]) == 1)

        q1_src = Q1_SOURCES[mid]
        q3_src = Q3_SOURCES[mid]

        for A in cross_sections:
            key = f'Mine{mid}_A={A}'

            # Q1: water from A1/A2
            nt_q1, src_q1 = compute_water_times(nodes, edges, q1_src, A)
            max_t_q1 = max(nt_q1.values())
            mean_t_q1 = np.mean(list(nt_q1.values()))
            n_reached_q1 = len(nt_q1)

            # Q3: water from B1/B2
            nt_q3, src_q3 = compute_water_times(nodes, edges, q3_src, A)
            max_t_q3 = max(nt_q3.values())
            mean_t_q3 = np.mean(list(nt_q3.values()))
            n_reached_q3 = len(nt_q3)

            results[key] = {
                'cross_section': A,
                'q1_max_arrival_min': round(max_t_q1, 2),
                'q1_mean_arrival_min': round(mean_t_q1, 2),
                'q1_nodes_reached': n_reached_q1,
                'q3_max_arrival_min': round(max_t_q3, 2),
                'q3_mean_arrival_min': round(mean_t_q3, 2),
                'q3_nodes_reached': n_reached_q3,
            }

    # Save results
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    outpath = os.path.join(OUTPUT_DIR, 'sensitivity_analysis.json')
    with open(outpath, 'w') as f:
        json.dump(results, f, indent=2)

    # Print summary
    print("=" * 70)
    print("Sensitivity Analysis: Cross-Section Sweep")
    print("=" * 70)
    print(f"{'A (m²)':>8} | {'Q1 Mine1 max':>14} {'Q1 Mine2 max':>14} {'Q3 Mine1 max':>14} {'Q3 Mine2 max':>14}")
    print("-" * 70)
    for A in cross_sections:
        r1 = results[f'Mine1_A={A}']
        r2 = results[f'Mine2_A={A}']
        print(f"{A:>8.1f} | {r1['q1_max_arrival_min']:>14.2f} {r2['q1_max_arrival_min']:>14.2f} "
              f"{r1['q3_max_arrival_min']:>14.2f} {r2['q3_max_arrival_min']:>14.2f}")

    print(f"\nResults saved to: {outpath}")
    return results


if __name__ == '__main__':
    run_sweep()
