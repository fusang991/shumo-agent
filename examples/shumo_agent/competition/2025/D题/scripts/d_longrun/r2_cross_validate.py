"""
R2 Model Cross-Validation: Volume-Based BFS vs R1 (Dijkstra) vs R3 (Gravity).

Compares water propagation predictions across all three models for both mines.
R2 serves as a physical upper bound: water fills tunnels sequentially by volume,
which is the most conservative (slowest) propagation assumption.

Outputs:
  - Per-edge time comparison table (top-20 deviating edges)
  - Model ratio statistics (R2/R1, R3/R1, R2/R3)
  - Summary for paper verification section
"""
import sys, os, json, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, compute_edge_lengths, build_adjacency
from q1_water_flow import (
    water_arrival_times,           # R1
    volume_based_propagation,      # R2
    compute_water_arrival_with_gravity,  # R3
    estimate_tunnel_cross_section,
)

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'
FLOW_RATE = 30.0


def run_cross_validation():
    """Run R1, R2, R3 on both mines and compare results."""
    results = {
        'models': ['R1_Dijkstra', 'R2_VolumeBFS', 'R3_Gravity'],
        'mines': {},
        'summary': {},
    }

    for mid in [1, 2]:
        print(f"\n{'='*60}")
        print(f"Mine {mid} Cross-Validation")
        print(f"{'='*60}")

        nodes, edges = load_mine(mid)
        lengths = compute_edge_lengths(nodes, edges)
        cross_section = estimate_tunnel_cross_section()

        # Source coordinates (Q1 sources)
        source_coords = {
            1: (5349.03, 4931.90, 10.00),
            2: (4143.12, 4376.28, 6.33),
        }
        src_coord = source_coords[mid]
        source_node = min(nodes.keys(), key=lambda n: (
            (nodes[n][0]-src_coord[0])**2 +
            (nodes[n][1]-src_coord[1])**2 +
            (nodes[n][2]-src_coord[2])**2
        )**0.5)
        # Compute source-to-graph access distance (same as main pipeline)
        source_dist = ((nodes[source_node][0]-src_coord[0])**2 +
                       (nodes[source_node][1]-src_coord[1])**2 +
                       (nodes[source_node][2]-src_coord[2])**2)**0.5
        cross_section = estimate_tunnel_cross_section()
        vel = FLOW_RATE / cross_section
        initial_time = source_dist / vel if vel > 0 else 0

        print(f"Source node: {source_node} (access distance: {source_dist:.2f}m, initial offset: {initial_time:.2f}min)")
        print(f"Total edges: {len(edges)}")

        # Apply initial_time offset to node/tunnel times
        def offset_times(times, offset):
            return {k: round(v + offset, 2) for k, v in times.items()}

        # R1: Dijkstra propagation
        nt_r1_raw, tt_r1_raw, _ = water_arrival_times(nodes, edges, source_node, FLOW_RATE)
        nt_r1 = offset_times(nt_r1_raw, initial_time)
        tt_r1 = offset_times(tt_r1_raw, initial_time)

        # R2: Volume-based BFS
        nt_r2_raw, tt_r2_raw = volume_based_propagation(nodes, edges, source_node, FLOW_RATE)
        nt_r2 = offset_times(nt_r2_raw, initial_time)
        tt_r2 = offset_times(tt_r2_raw, initial_time)

        # R3: Gravity-corrected (only relevant for Mine 2)
        if mid == 2:
            nt_r3_raw, tt_r3_raw = compute_water_arrival_with_gravity(
                nodes, edges, source_node, FLOW_RATE, gravity_strength=1.0
            )
            nt_r3 = offset_times(nt_r3_raw, initial_time)
            tt_r3 = offset_times(tt_r3_raw, initial_time)
        else:
            nt_r3, tt_r3 = nt_r1, tt_r1  # R3 = R1 for flat mine

        # === Node-level comparison ===
        r1_nt = {n: nt_r1.get(n, float('inf')) for n in nodes}
        r2_nt = {n: nt_r2.get(n, float('inf')) for n in nodes}
        r3_nt = {n: nt_r3.get(n, float('inf')) for n in nodes}

        r1_max = max(v for v in r1_nt.values() if v < float('inf'))
        r2_max = max(v for v in r2_nt.values() if v < float('inf'))
        r3_max = max(v for v in r3_nt.values() if v < float('inf'))

        r1_mean = np.mean([v for v in r1_nt.values() if v < float('inf')])
        r2_mean = np.mean([v for v in r2_nt.values() if v < float('inf')])
        r3_mean = np.mean([v for v in r3_nt.values() if v < float('inf')])

        # Node-level ratio (compare only nodes reached by both)
        r2_vs_r1_ratios = []
        r3_vs_r1_ratios = []
        for n in nodes:
            t1 = r1_nt.get(n)
            t2 = r2_nt.get(n)
            t3 = r3_nt.get(n)
            if (t1 is not None and t1 < float('inf') and
                t2 is not None and t2 < float('inf')):
                r2_vs_r1_ratios.append(t2 / t1 if t1 > 0 else 1.0)
            if (t1 is not None and t1 < float('inf') and
                t3 is not None and t3 < float('inf')):
                r3_vs_r1_ratios.append(t3 / t1 if t1 > 0 else 1.0)

        # === Edge-level comparison ===
        edge_comparisons = []
        for eid, n1, n2 in edges:
            t1_r1 = tt_r1.get(eid, float('inf'))
            t1_r2 = tt_r2.get(eid, float('inf'))

            if t1_r1 < float('inf') and t1_r2 < float('inf'):
                L = lengths.get(eid, 0)
                ratio = t1_r2 / t1_r1 if t1_r1 > 0 else 1.0
                edge_comparisons.append({
                    'edge_id': eid,
                    'length_m': round(L, 2),
                    'r1_time_min': round(t1_r1, 2),
                    'r2_time_min': round(t1_r2, 2),
                    'r2_r1_ratio': round(ratio, 4),
                    'deviation_pct': round((ratio - 1) * 100, 1),
                })

        # Sort by deviation (largest R2/R1 ratio first)
        edge_comparisons.sort(key=lambda x: x['r2_r1_ratio'], reverse=True)

        # === Edge-level: R3 vs R1 (Mine 2 only) ===
        r3_edge_comparisons = []
        if mid == 2:
            for eid, n1, n2 in edges:
                t1_r1 = tt_r1.get(eid, float('inf'))
                t1_r3 = tt_r3.get(eid, float('inf'))
                if t1_r1 < float('inf') and t1_r3 < float('inf'):
                    L = lengths.get(eid, 0)
                    ratio = t1_r3 / t1_r1 if t1_r1 > 0 else 1.0
                    r3_edge_comparisons.append({
                        'edge_id': eid,
                        'length_m': round(L, 2),
                        'r1_time_min': round(t1_r1, 2),
                        'r3_time_min': round(t1_r3, 2),
                        'r3_r1_ratio': round(ratio, 4),
                        'deviation_pct': round((ratio - 1) * 100, 1),
                    })
            r3_edge_comparisons.sort(key=lambda x: x['r3_r1_ratio'], reverse=True)

        # === Statistics ===
        r2_ratio_mean = np.mean(r2_vs_r1_ratios) if r2_vs_r1_ratios else 0
        r2_ratio_max = max(r2_vs_r1_ratios) if r2_vs_r1_ratios else 0
        r2_ratio_min = min(r2_vs_r1_ratios) if r2_vs_r1_ratios else 0
        r2_ratio_std = np.std(r2_vs_r1_ratios) if r2_vs_r1_ratios else 0

        r3_ratio_mean = np.mean(r3_vs_r1_ratios) if r3_vs_r1_ratios else 0
        r3_ratio_max = max(r3_vs_r1_ratios) if r3_vs_r1_ratios else 0
        r3_ratio_min = min(r3_vs_r1_ratios) if r3_vs_r1_ratios else 0
        r3_ratio_std = np.std(r3_vs_r1_ratios) if r3_vs_r1_ratios else 0

        # Edges with >50% deviation
        high_dev = [e for e in edge_comparisons if e['deviation_pct'] > 50]
        high_dev_r3 = [e for e in r3_edge_comparisons if e['deviation_pct'] > 50] if mid == 2 else []

        mine_result = {
            'mine_id': mid,
            'node_count': len(nodes),
            'edge_count': len(edges),
            'r1_max_min': round(r1_max, 2),
            'r1_mean_min': round(r1_mean, 2),
            'r2_max_min': round(r2_max, 2),
            'r2_mean_min': round(r2_mean, 2),
            'r3_max_min': round(r3_max, 2),
            'r3_mean_min': round(r3_mean, 2),
            'r2_vs_r1': {
                'ratio_mean': round(r2_ratio_mean, 4),
                'ratio_max': round(r2_ratio_max, 4),
                'ratio_min': round(r2_ratio_min, 4),
                'ratio_std': round(r2_ratio_std, 4),
                'high_deviation_edges_gt50pct': len(high_dev),
                'nodes_compared': len(r2_vs_r1_ratios),
            },
            'r3_vs_r1': {
                'ratio_mean': round(r3_ratio_mean, 4),
                'ratio_max': round(r3_ratio_max, 4),
                'ratio_min': round(r3_ratio_min, 4),
                'ratio_std': round(r3_ratio_std, 4),
                'high_deviation_edges_gt50pct': len(high_dev_r3) if mid == 2 else 0,
                'nodes_compared': len(r3_vs_r1_ratios),
            },
            'top10_r2_deviation_edges': edge_comparisons[:10],
        }

        if mid == 2:
            mine_result['top10_r3_deviation_edges'] = r3_edge_comparisons[:10]

        results['mines'][f'mine{mid}'] = mine_result

        # === Print report ===
        print(f"\n  {'Metric':<30} {'R1':>12} {'R2':>12} {'R3':>12}")
        print(f"  {'-'*70}")
        print(f"  {'Max arrival (min)':<30} {r1_max:>12.2f} {r2_max:>12.2f} {r3_max:>12.2f}")
        print(f"  {'Mean arrival (min)':<30} {r1_mean:>12.2f} {r2_mean:>12.2f} {r3_mean:>12.2f}")

        print(f"\n  R2/R1 ratio: mean={r2_ratio_mean:.4f}, max={r2_ratio_max:.4f}, "
              f"min={r2_ratio_min:.4f}, std={r2_ratio_std:.4f}")
        print(f"  R3/R1 ratio: mean={r3_ratio_mean:.4f}, max={r3_ratio_max:.4f}, "
              f"min={r3_ratio_min:.4f}, std={r3_ratio_std:.4f}")
        print(f"  Edges with R2/R1 > 1.5: {len(high_dev)}/{len(edge_comparisons)}")

        if high_dev:
            print(f"\n  Top-5 highest R2 deviation edges:")
            for e in high_dev[:5]:
                print(f"    {e['edge_id']}: R1={e['r1_time_min']:.1f}, "
                      f"R2={e['r2_time_min']:.1f}, ratio={e['r2_r1_ratio']:.3f}")

    # === Overall summary ===
    m1 = results['mines']['mine1']
    m2 = results['mines']['mine2']

    results['summary'] = {
        'R2_upper_bound_confirmed': {
            'mine1': m1['r2_max_min'] >= m1['r1_max_min'],
            'mine2': m2['r2_max_min'] >= m2['r1_max_min'],
        },
        'R2_R1_ratio_range': {
            'mine1': f"{m1['r2_vs_r1']['ratio_min']:.4f} - {m1['r2_vs_r1']['ratio_max']:.4f}",
            'mine2': f"{m2['r2_vs_r1']['ratio_min']:.4f} - {m2['r2_vs_r1']['ratio_max']:.4f}",
        },
        'R2_max_time_vs_R1': {
            'mine1': f"{m1['r2_max_min']:.2f} vs {m1['r1_max_min']:.2f} "
                     f"(ratio={m1['r2_max_min']/m1['r1_max_min']:.4f})",
            'mine2': f"{m2['r2_max_min']:.2f} vs {m2['r1_max_min']:.2f} "
                     f"(ratio={m2['r2_max_min']/m2['r1_max_min']:.4f})",
        },
        'R3_R1_ratio_range': {
            'mine2': f"{m2['r3_vs_r1']['ratio_min']:.4f} - {m2['r3_vs_r1']['ratio_max']:.4f}",
        },
    }

    # === Print final conclusions ===
    print("\n" + "=" * 60)
    print("CROSS-VALIDATION CONCLUSIONS")
    print("=" * 60)
    s = results['summary']
    for k, v in s.items():
        print(f"\n  {k}:")
        if isinstance(v, dict):
            for sk, sv in v.items():
                print(f"    {sk}: {sv}")
        else:
            print(f"    {v}")

    # Save
    outpath = os.path.join(OUTPUT_DIR, 'r2_cross_validation.json')
    with open(outpath, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nFull results saved: {outpath}")

    return results


if __name__ == '__main__':
    run_cross_validation()
