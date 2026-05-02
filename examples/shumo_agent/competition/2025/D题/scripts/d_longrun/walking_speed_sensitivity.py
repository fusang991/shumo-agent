"""
Walking Speed Sensitivity Analysis for D题 Escape Paths.

Tests how different walking speed assumptions affect escape feasibility and
escape time. Addresses the question: "Would the escape conclusion change if
walking speeds were different from the problem's stated values?"

Problem-stated speeds:
  - Dry tunnel: 4 m/s (240 m/min)
  - Shallow water, against flow: 1 m/s (60 m/min)
  - Shallow water, with flow: 2 m/s (120 m/min)
  - Depth > 0.3m: blocked

Test scenarios:
  1. Baseline: 4/1/2 m/s (problem statement)
  2. All dry: 4 m/s everywhere (optimistic, no water)
  3. All slow: 1 m/s everywhere (pessimistic, injured worker)
  4. Half speed: 2/0.5/1 m/s (half of problem speeds, safety margin)
  5. Double speed: 8/2/4 m/s (running, unrealistic upper bound)
  6. All 2 m/s: constant moderate speed
"""
import sys, os, json, heapq, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, compute_edge_lengths, build_adjacency, euclidean_dist_3d
from run_pipeline import (
    compute_water_flow, find_nearest_node,
    compute_escape_routes, find_exits_by_coords,
    WORKERS, EXIT_COORDS, Q1_SOURCES, Q3_SOURCES,
)

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'

# Speed scenarios: (name, dry_m_min, against_m_min, with_m_min)
SPEED_SCENARIOS = [
    ('baseline_4_1_2',    240.0,  60.0, 120.0),   # Problem-stated
    ('all_dry_4',         240.0, 240.0, 240.0),   # No water penalty
    ('all_slow_1',         60.0,  60.0,  60.0),   # Pessimistic constant
    ('half_speed_2_0.5_1',120.0,  30.0,  60.0),   # Half of problem
    ('all_moderate_2',    120.0, 120.0, 120.0),   # Constant moderate
    ('crawl_0.5',          30.0,  30.0,  30.0),   # Very slow (crawling)
]


def run_speed_scenario(mine_id, water_node_times, water_tunnel_times, speeds):
    """Run escape routing with custom walking speeds."""
    from run_pipeline import (
        compute_escape_routes as cer,
        SPEED_DRY, SPEED_AGAINST, SPEED_WITH,
    )

    # Temporarily override speed constants
    import run_pipeline as rp
    orig_dry = rp.SPEED_DRY
    orig_against = rp.SPEED_AGAINST
    orig_with = rp.SPEED_WITH
    rp.SPEED_DRY = speeds[0]
    rp.SPEED_AGAINST = speeds[1]
    rp.SPEED_WITH = speeds[2]

    nodes, edges = load_mine(mine_id)
    exits = find_exits_by_coords(nodes, EXIT_COORDS[mine_id])
    escape_func = cer(nodes, edges, water_node_times, water_tunnel_times, exits)

    results = []
    for wi, wpos in enumerate(WORKERS[mine_id], 1):
        nearest, _ = find_nearest_node(nodes, wpos)
        dist, parent, exit_node = escape_func(nearest)
        if dist:
            results.append({
                'worker': wi,
                'position': list(wpos),
                'exit_node': exit_node,
                'escape_time_min': round(dist[exit_node], 2),
                'safe': True,
            })
        else:
            results.append({
                'worker': wi,
                'position': list(wpos),
                'exit_node': None,
                'escape_time_min': None,
                'safe': False,
            })

    # Restore
    rp.SPEED_DRY = orig_dry
    rp.SPEED_AGAINST = orig_against
    rp.SPEED_WITH = orig_with

    return results


def run_all_scenarios():
    """Run all speed scenarios for Q2 and Q4 on both mines."""
    print("=" * 70)
    print("WALKING SPEED SENSITIVITY ANALYSIS")
    print("=" * 70)

    results = {
        'speed_scenarios': [s[0] for s in SPEED_SCENARIOS],
        'scenario_details': {
            s[0]: {'dry_m_min': s[1], 'against_m_min': s[2], 'with_m_min': s[3]}
            for s in SPEED_SCENARIOS
        },
        'q2_results': {},
        'q4_results': {},
        'conclusions': [],
    }

    for scenario_name, dry_speed, against_speed, with_speed in SPEED_SCENARIOS:
        speed_tuple = (dry_speed, against_speed, with_speed)
        print(f"\n{'#'*60}")
        print(f"# Scenario: {scenario_name}")
        print(f"#   Dry={dry_speed} m/min, Against={against_speed} m/min, With={with_speed} m/min")
        print(f"{'#'*60}")

        for mid in [1, 2]:
            nodes, edges = load_mine(mid)
            nt_q1, tt_q1, _ = compute_water_flow(nodes, edges, Q1_SOURCES[mid],
                                                  use_gravity=(mid == 2))

            q2_esc = run_speed_scenario(mid, nt_q1, tt_q1, speed_tuple)
            results['q2_results'].setdefault(scenario_name, {})[f'mine{mid}'] = q2_esc

            # Q4: use Q3 water times
            from run_pipeline import compute_dual_source_flow, Q3_SOURCES, Q3_B_DELAY
            nt_q3, tt_q3 = compute_dual_source_flow(
                nodes, edges,
                Q1_SOURCES[mid], Q3_SOURCES[mid],
                Q3_B_DELAY[mid],
                use_gravity=(mid == 2),
            )
            q4_esc = run_speed_scenario(mid, nt_q3, tt_q3, speed_tuple)
            results['q4_results'].setdefault(scenario_name, {})[f'mine{mid}'] = q4_esc

            # Print summary
            for esc_label, esc_data in [('Q2', q2_esc), ('Q4', q4_esc)]:
                times = [w['escape_time_min'] for w in esc_data if w['safe']]
                all_safe = all(w['safe'] for w in esc_data)
                print(f"  Mine {mid} {esc_label}: safe={all_safe}, "
                      f"times={times}, max={max(times) if times else 'N/A'} min")

    # === Conclusions ===
    print(f"\n{'='*70}")
    print("CONCLUSIONS")
    print(f"{'='*70}")

    # Check: are all scenarios safe?
    all_safe = True
    for scenario_name, *_ in SPEED_SCENARIOS:
        for mid in [1, 2]:
            for q_label in ['q2_results', 'q4_results']:
                for w in results[q_label].get(scenario_name, {}).get(f'mine{mid}', []):
                    if not w['safe']:
                        all_safe = False
                        print(f"  FAIL: {scenario_name} M{mid} {q_label} W{w['worker']} blocked")

    if all_safe:
        print("  ✅ All workers safe across ALL walking speed scenarios")
        results['conclusions'].append("All workers safe across all tested walking speed scenarios")

    # Compare max escape times
    baseline_key = 'baseline_4_1_2'
    for mid in [1, 2]:
        for q_label in ['q2_results', 'q4_results']:
            base_max = max(
                w['escape_time_min'] for w in results[q_label]
                .get(baseline_key, {}).get(f'mine{mid}', []) if w['safe']
            ) if results[q_label].get(baseline_key, {}).get(f'mine{mid}', []) else 0

            print(f"\n  M{mid} {q_label} max escape time vs baseline ({base_max:.2f}min):")
            for scenario_name, *_ in SPEED_SCENARIOS:
                workers = results[q_label].get(scenario_name, {}).get(f'mine{mid}', [])
                if workers:
                    max_t = max(w['escape_time_min'] for w in workers if w['safe'])
                    ratio = max_t / base_max if base_max > 0 else 0
                    print(f"    {scenario_name:<25}: {max_t:>8.2f} min ({ratio:.2f}x baseline)")

    # Water arrival time comparison: slowest escape vs fastest water
    print(f"\n  Water arrival vs worst-case escape:")
    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        nt_q1, _, _ = compute_water_flow(nodes, edges, Q1_SOURCES[mid],
                                          use_gravity=(mid == 2))
        fastest_water = min(nt_q1.values())
        # Find worst-case escape (all_slow_1 scenario)
        worst_escape = 0
        for scenario_name, *_ in SPEED_SCENARIOS:
            for q_label in ['q2_results', 'q4_results']:
                workers = results[q_label].get(scenario_name, {}).get(f'mine{mid}', [])
                for w in workers:
                    if w['safe'] and w['escape_time_min'] > worst_escape:
                        worst_escape = w['escape_time_min']

        safety_margin = fastest_water / worst_escape if worst_escape > 0 else 0
        print(f"    M{mid}: fastest water={fastest_water:.2f}min, worst escape={worst_escape:.2f}min, "
              f"margin={safety_margin:.1f}x")
        results['conclusions'].append(
            f"M{mid} safety margin: {safety_margin:.1f}x (fastest water vs worst-case walking)"
        )

    # Save
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    outpath = os.path.join(OUTPUT_DIR, 'walking_speed_sensitivity.json')
    with open(outpath, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved: {outpath}")
    return results


if __name__ == '__main__':
    run_all_scenarios()
