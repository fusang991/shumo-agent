"""
Manning n Sensitivity Analysis (Block 18, Round 45-46)

Purpose:
  The Manning physical flow model uses n=0.040 (typical rock tunnel roughness).
  This script quantifies how Manning's n uncertainty affects water arrival times,
  gravity effect estimates, and escape feasibility.

Manning's n range for rock tunnels:
  - Smooth rock:   0.025-0.035
  - Typical rock:  0.035-0.050
  - Rough/irregular: 0.050-0.070
  - Default used in Round 26: 0.040

This script does NOT change any frozen model — it quantifies uncertainty around
the existing Manning challenger model.
"""
import sys, os, json, heapq, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, compute_edge_lengths, euclidean_dist_3d
from manning_calibration import (
    run_manning_full, run_r1, run_r3,
    MANNING_N_DEFAULT, BASE_VELOCITY, CROSS_SECTION, FLOW_RATE, HYDRAULIC_RADIUS,
)

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'outputs', 'd_longrun')
OUTPUT_DIR = os.path.join(BASE) if not BASE.endswith('d_longrun') else BASE
# Fix path: use project outputs dir
PROJECT_BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUTPUT_DIR = os.path.join(PROJECT_BASE, 'outputs', 'd_longrun')

# Problem constants
TUNNEL_HEIGHT = 3.0
DEPTH_THRESHOLD = 0.3
SPEED_DRY = 240.0
SPEED_AGAINST = 60.0
SPEED_WITH = 120.0

EXIT_COORDS = {
    1: [(3252.16, 3326.63, 10.00), (3173.10, 2819.97, 10.00)],
    2: [(6336.99, 6073.22, 36.15), (6416.05, 6579.88, 8.69)],
}
WORKERS = {
    1: [(5808.18, 5367.75, 10.00), (5194.00, 4785.31, 10.00), (6190.81, 3434.29, 10.00)],
    2: [(4395.15, 4614.53, 6.59), (3398.34, 5965.56, 1.31), (3879.44, 4125.47, 6.22)],
}
Q1_SOURCES = {1: (5349.03, 4931.90, 10.00), 2: (4143.12, 4376.28, 6.33)}


def find_nearest_node(nodes, coord):
    nearest = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], coord))
    return nearest, euclidean_dist_3d(nodes[nearest], coord)


def find_exits_by_coords(nodes, exit_coords_list):
    return {min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], c)) for c in exit_coords_list}


def escape_check_for_n(nodes, edges, water_nt, exits, worker_pos):
    """Check escape feasibility under Manning water times. Returns (safe, escape_time, exit_node)."""
    adj = build_adjacency(nodes, edges)
    lengths = compute_edge_lengths(nodes, edges)
    start_node, _ = find_nearest_node(nodes, worker_pos)

    dist = {n: float('inf') for n in nodes}
    parent = {}
    dist[start_node] = 0.0
    pq = [(0.0, start_node)]

    while pq:
        t, u = heapq.heappop(pq)
        if t > dist[u]:
            continue
        if u in exits:
            return True, dist[u], u

        for v, info in adj[u].items():
            eid = info['edge_id']
            L = lengths.get(eid, info['length'])

            t1 = water_nt.get(u, float('inf'))
            t2 = water_nt.get(v, float('inf'))
            entry_time = min(t1, t2)
            fill_time = max(t1, t2)  # conservative: tunnel filled when both ends have water

            if t < entry_time:
                depth = 0.0
                speed = SPEED_DRY
            elif t >= fill_time or fill_time < float('inf') and fill_time - entry_time < 0.01:
                depth = TUNNEL_HEIGHT
                continue  # fully flooded
            else:
                duration = fill_time - entry_time
                depth = TUNNEL_HEIGHT * (t - entry_time) / duration if duration > 0 else TUNNEL_HEIGHT
                if depth <= 0.0:
                    speed = SPEED_DRY
                elif depth <= DEPTH_THRESHOLD:
                    speed = SPEED_WITH if t1 <= t2 else SPEED_AGAINST
                else:
                    continue  # too deep

            arrival = t + L / speed
            if arrival < dist[v]:
                dist[v] = arrival
                parent[v] = (u, eid)
                heapq.heappush(pq, (arrival, v))

    return False, None, None


def manning_velocity_for_n(slope, n):
    """Manning velocity for a given n (m/min)."""
    if slope <= 1e-8:
        return BASE_VELOCITY
    v_ms = (1.0 / n) * (HYDRAULIC_RADIUS ** (2.0 / 3.0)) * (slope ** 0.5)
    return max(v_ms * 60.0, BASE_VELOCITY)


def run_n_sweep(n_values=None):
    """Run Manning n sensitivity sweep."""
    if n_values is None:
        n_values = [round(0.020 + i * 0.005, 3) for i in range(11)]  # 0.020 to 0.070

    print("=" * 70)
    print("Manning n Sensitivity Analysis")
    print("=" * 70)
    print(f"\nScanning n ∈ [{min(n_values)}, {max(n_values)}], {len(n_values)} values")

    results = {
        "n_values_tested": n_values,
        "default_n": MANNING_N_DEFAULT,
        "by_n": {},
        "summary": {},
    }

    # R1 and R3 baselines (n-independent)
    baselines = {}
    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        src_coord = Q1_SOURCES[mid]
        src_node, src_dist = find_nearest_node(nodes, src_coord)
        initial_offset = src_dist / BASE_VELOCITY if BASE_VELOCITY > 0 else 0

        t_r1 = run_r1(nodes, edges, src_node)
        r1_max = max(t_r1.values()) + initial_offset
        r1_mean = np.mean(list(t_r1.values())) + initial_offset

        t_r3 = run_r3(nodes, edges, src_node, alpha=1.0)
        r3_max = max(t_r3.values()) + initial_offset
        r3_mean = np.mean(list(t_r3.values())) + initial_offset

        baselines[mid] = {
            "R1_max": round(r1_max, 2),
            "R1_mean": round(r1_mean, 2),
            "R3_max": round(r3_max, 2),
            "R3_mean": round(r3_mean, 2),
        }

    results["baselines"] = baselines

    for n_val in n_values:
        print(f"\n--- n = {n_val:.3f} ---")
        n_entry = {"n": n_val, "mines": {}}

        for mid in [1, 2]:
            nodes, edges = load_mine(mid)
            src_coord = Q1_SOURCES[mid]
            src_node, src_dist = find_nearest_node(nodes, src_coord)
            initial_offset = src_dist / BASE_VELOCITY if BASE_VELOCITY > 0 else 0

            # Manning full model times
            t_man = run_manning_full(nodes, edges, src_node, n=n_val)
            t_man_off = {k: v + initial_offset for k, v in t_man.items()}
            man_max = max(t_man_off.values())
            man_mean = np.mean(list(t_man_off.values()))

            # Compute representative Manning velocity at key slopes
            v_001 = manning_velocity_for_n(0.001, n_val)
            v_01 = manning_velocity_for_n(0.01, n_val)
            v_05 = manning_velocity_for_n(0.05, n_val)
            v_10 = manning_velocity_for_n(0.10, n_val)

            # vs R1 baseline
            r1_max = baselines[mid]["R1_max"]
            r3_max = baselines[mid]["R3_max"]
            vs_r1_ratio = man_max / r1_max if r1_max > 0 else 0

            mine_data = {
                "max_min": round(man_max, 2),
                "mean_min": round(man_mean, 2),
                "nodes_reached": len(t_man),
                "vs_R1_max_ratio": round(vs_r1_ratio, 4),
                "manning_vel_m_min": {
                    "s0.001": round(v_001, 1),
                    "s0.01": round(v_01, 1),
                    "s0.05": round(v_05, 1),
                    "s0.10": round(v_10, 1),
                },
            }

            # Gravity effect: M2 / M1 max ratio (Manning-only)
            mine_data["gravity_effect_vs_R1_pct"] = round((man_max / baselines[1]["R1_max"] - 1) * 100, 1) if mid == 2 else 0

            # Escape check
            exits = find_exits_by_coords(nodes, EXIT_COORDS[mid])
            escape_results = []
            all_safe = True
            for wi, wpos in enumerate(WORKERS[mid], 1):
                safe, esc_time, exit_node = escape_check_for_n(nodes, edges, t_man_off, exits, wpos)
                if not safe:
                    all_safe = False
                escape_results.append({
                    "worker": wi,
                    "safe": safe,
                    "escape_time_min": round(esc_time, 2) if esc_time else None,
                    "exit_node": exit_node,
                })

            mine_data["escape"] = {
                "all_safe": all_safe,
                "workers": escape_results,
            }

            n_entry["mines"][f"mine{mid}"] = mine_data

            print(f"  Mine{mid}: max={man_max:.1f}min, mean={man_mean:.1f}min, "
                  f"vsR1={vs_r1_ratio:.3f}x, all_safe={all_safe}")
            if mid == 2:
                ge = mine_data["gravity_effect_vs_R1_pct"]
                print(f"          gravity_effect={ge:.1f}%")
            print(f"          v@1%={v_01:.0f}, v@5%={v_05:.0f}, v@10%={v_10:.0f} m/min")

        results["by_n"][f"n={n_val:.3f}"] = n_entry

    # === Summary table ===
    print("\n" + "=" * 70)
    print("SUMMARY: Manning n Sensitivity")
    print("=" * 70)
    header = f"{'n':<8} {'M1_max':>10} {'M2_max':>10} {'GravEff%':>10} {'Safe?':>10}"
    print(header)
    print("-" * 50)

    gravity_effects = []
    m1_maxes = []
    m2_maxes = []
    for n_val in n_values:
        n_key = f"n={n_val:.3f}"
        entry = results["by_n"][n_key]
        m1_max = entry["mines"]["mine1"]["max_min"]
        m2_max = entry["mines"]["mine2"]["max_min"]
        ge = entry["mines"]["mine2"]["gravity_effect_vs_R1_pct"]
        all_safe = entry["mines"]["mine1"]["escape"]["all_safe"] and entry["mines"]["mine2"]["escape"]["all_safe"]
        m1_maxes.append(m1_max)
        m2_maxes.append(m2_max)
        gravity_effects.append(ge)
        print(f"{n_val:<8.3f} {m1_max:<10.1f} {m2_max:<10.1f} {ge:<10.1f} {'✓' if all_safe else '✗':<10}")

    # Summary statistics (compute values first to avoid self-reference in dict)
    m1_cv = round(np.std(m1_maxes) / np.mean(m1_maxes) * 100, 1) if np.mean(m1_maxes) > 0 else 0
    m2_cv = round(np.std(m2_maxes) / np.mean(m2_maxes) * 100, 1) if np.mean(m2_maxes) > 0 else 0
    ge_cv = round(np.std(gravity_effects) / np.mean(gravity_effects) * 100, 1) if np.mean(gravity_effects) > 0 else 0
    escape_robust = all(
        results["by_n"][f"n={n_val:.3f}"]["mines"]["mine1"]["escape"]["all_safe"]
        and results["by_n"][f"n={n_val:.3f}"]["mines"]["mine2"]["escape"]["all_safe"]
        for n_val in n_values
    )
    n040 = results["by_n"].get(f"n=0.040", {}).get("mines", {})
    results["summary"] = {
        "n_range": [min(n_values), max(n_values)],
        "m1_max_range": [round(min(m1_maxes), 2), round(max(m1_maxes), 2)],
        "m2_max_range": [round(min(m2_maxes), 2), round(max(m2_maxes), 2)],
        "gravity_effect_range": [round(min(gravity_effects), 1), round(max(gravity_effects), 1)],
        "m1_max_cv_pct": m1_cv,
        "m2_max_cv_pct": m2_cv,
        "gravity_effect_cv_pct": ge_cv,
        "escape_robust_across_n": escape_robust,
        "default_n": MANNING_N_DEFAULT,
        "default_at_n040": {
            "m1_max": n040.get("mine1", {}).get("max_min", None),
            "m2_max": n040.get("mine2", {}).get("max_min", None),
            "gravity_effect_pct": n040.get("mine2", {}).get("gravity_effect_vs_R1_pct", None),
        },
        "key_finding": (
            f"Manning n variation over [{min(n_values):.3f}, {max(n_values):.3f}] changes M1 max time "
            f"from {min(m1_maxes):.1f} to {max(m1_maxes):.1f} min (CV={m1_cv}%), "
            f"M2 max time from {min(m2_maxes):.1f} to {max(m2_maxes):.1f} min (CV={m2_cv}%), "
            f"and gravity effect from {min(gravity_effects):.1f}% to {max(gravity_effects):.1f}%. "
            f"Escape feasibility is {'robust' if escape_robust else 'NOT robust'} "
            f"across all n values tested."
        ),
    }

    print(f"\n--- Summary Statistics ---")
    print(f"M1 max range: [{results['summary']['m1_max_range'][0]:.1f}, {results['summary']['m1_max_range'][1]:.1f}] min")
    print(f"M2 max range: [{results['summary']['m2_max_range'][0]:.1f}, {results['summary']['m2_max_range'][1]:.1f}] min")
    print(f"Gravity effect range: [{results['summary']['gravity_effect_range'][0]:.1f}%, {results['summary']['gravity_effect_range'][1]:.1f}%]")
    print(f"M1 CV: {results['summary']['m1_max_cv_pct']:.1f}%")
    print(f"M2 CV: {results['summary']['m2_max_cv_pct']:.1f}%")
    print(f"Gravity effect CV: {results['summary']['gravity_effect_cv_pct']:.1f}%")
    print(f"Escape robust across all n: {results['summary']['escape_robust_across_n']}")

    # Save
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, 'manning_n_sensitivity.json')
    with open(out_path, 'w') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\nResults saved: {out_path}")

    return results


if __name__ == '__main__':
    run_n_sweep()
