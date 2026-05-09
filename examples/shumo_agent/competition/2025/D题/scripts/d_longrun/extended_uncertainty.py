"""
Extended Uncertainty Analysis with Manning n Parameter (Block 18, Round 47).

Purpose:
  The existing uncertainty analysis (Round 17) covers α, A, Q but excludes
  Manning's n — the key parameter of the Manning physical flow model.
  This script extends the LHS framework to include n, quantifies how n
  affects water arrival times and escape feasibility, and compares
  parameter importance rankings with and without n.

Parameters sampled:
  - α (gravity strength): Uniform(0.5, 2.0)
  - A (cross-section area): Uniform(4, 20) m²
  - Q (flow rate): Uniform(20, 40) m³/min
  - n (Manning roughness): Uniform(0.020, 0.070)

Outputs tracked per sample:
  - Manning M1/M2 max/mean arrival times
  - Manning M2 gravity effect (vs R1 M1 flat baseline)
  - Manning escape feasibility (all 6 workers)
  - R1/R3 baseline max/mean times (for comparison)
"""
import sys, os, json, heapq, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, compute_edge_lengths, euclidean_dist_3d
from manning_calibration import (
    run_manning_full, run_r1, run_r3,
    BASE_VELOCITY, CROSS_SECTION, FLOW_RATE, HYDRAULIC_RADIUS, MANNING_N_DEFAULT,
)

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'outputs', 'd_longrun')
OUTPUT_DIR = BASE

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

PARAM_BOUNDS = {
    'n': (0.020, 0.070),
    'alpha': (0.5, 2.0),
    'cross_section': (4.0, 20.0),
    'flow_rate': (20.0, 40.0),
}


def find_nearest_node(nodes, coord):
    nearest = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], coord))
    return nearest, euclidean_dist_3d(nodes[nearest], coord)


def find_exits_by_coords(nodes, exit_coords_list):
    return {min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], c)) for c in exit_coords_list}


def latin_hypercube_sample(n_samples, bounds_dict, seed=42):
    """Generate Latin Hypercube samples for multiple parameters."""
    rng = np.random.RandomState(seed)
    n_params = len(bounds_dict)
    param_names = list(bounds_dict.keys())

    lhs = np.zeros((n_samples, n_params))
    for i in range(n_params):
        perm = rng.permutation(n_samples)
        lhs[:, i] = (perm + rng.uniform(size=n_samples)) / n_samples

    scaled = np.zeros_like(lhs)
    for i, name in enumerate(param_names):
        lo, hi = bounds_dict[name]
        scaled[:, i] = lo + lhs[:, i] * (hi - lo)

    return param_names, scaled


def manning_velocity_for_n(slope, n_val, R=HYDRAULIC_RADIUS):
    """Manning velocity for given n (m/min)."""
    if slope <= 1e-8:
        return BASE_VELOCITY
    v_ms = (1.0 / n_val) * (R ** (2.0 / 3.0)) * (slope ** 0.5)
    return max(v_ms * 60.0, BASE_VELOCITY)


def compute_manning_water_times(nodes, edges, source_node, n_val, flow_rate, cross_section):
    """Run Manning full model with custom n, Q, A parameters."""
    base_vel = flow_rate / cross_section if cross_section > 0 else BASE_VELOCITY
    adj = build_adjacency(nodes, edges)

    dist = {n: float('inf') for n in nodes}
    dist[source_node] = 0.0
    pq = [(0.0, source_node)]

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, info in adj[u].items():
            L = info['length']
            dz = nodes[v][2] - nodes[u][2]

            if L < 0.1 or abs(dz) < 0.01:
                travel = L / base_vel
            elif dz < 0:  # downhill
                s = abs(dz) / L
                v_man = manning_velocity_for_n(s, n_val)
                travel = L / v_man
            else:  # uphill — resisted flow
                s = dz / L
                v_eff = base_vel * max(0.15, 1.0 - s / 0.03)
                travel = L / v_eff

            nd = d + travel
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))

    return {n: d for n, d in dist.items() if d < float('inf')}


def escape_check_fast(nodes, edges, water_nt, exits, worker_pos):
    """Fast escape check using Manning water times."""
    adj = build_adjacency(nodes, edges)
    lengths = compute_edge_lengths(nodes, edges)
    start_node, _ = find_nearest_node(nodes, worker_pos)

    dist = {n: float('inf') for n in nodes}
    dist[start_node] = 0.0
    pq = [(0.0, start_node)]

    while pq:
        t, u = heapq.heappop(pq)
        if t > dist[u]:
            continue
        if u in exits:
            return True, dist[u]

        for v, info in adj[u].items():
            eid = info['edge_id']
            L = lengths.get(eid, info['length'])
            t1 = water_nt.get(u, float('inf'))
            t2 = water_nt.get(v, float('inf'))
            entry_time = min(t1, t2)
            fill_time = max(t1, t2)

            if t < entry_time:
                speed = SPEED_DRY
            elif t >= fill_time:
                continue  # flooded
            else:
                depth = TUNNEL_HEIGHT * (t - entry_time) / (fill_time - entry_time) if fill_time > entry_time else TUNNEL_HEIGHT
                if depth <= 0.0:
                    speed = SPEED_DRY
                elif depth <= DEPTH_THRESHOLD:
                    speed = SPEED_WITH if t1 <= t2 else SPEED_AGAINST
                else:
                    continue

            arrival = t + L / speed
            if arrival < dist[v]:
                dist[v] = arrival
                heapq.heappush(pq, (arrival, v))

    return False, None


def run_single_sample(params, param_names):
    """Run a single MC sample and return results."""
    param_dict = dict(zip(param_names, params))
    n_val = param_dict['n']
    alpha = param_dict['alpha']
    cross_section = param_dict['cross_section']
    flow_rate = param_dict['flow_rate']

    result = {
        'n': round(n_val, 4),
        'alpha': round(alpha, 4),
        'cross_section': round(cross_section, 2),
        'flow_rate': round(flow_rate, 2),
    }

    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        src_coord = Q1_SOURCES[mid]
        src_node, src_dist = find_nearest_node(nodes, src_coord)
        base_vel = flow_rate / cross_section if cross_section > 0 else BASE_VELOCITY
        initial_offset = src_dist / base_vel if base_vel > 0 else 0

        # R1 baseline (no gravity)
        t_r1 = run_r1(nodes, edges, src_node)
        r1_scale = CROSS_SECTION / cross_section * (FLOW_RATE / flow_rate)  # time scaling for diff Q/A
        # Actually run_r1 uses BASE_VELOCITY internally which is hardcoded.
        # Let's approximate: R1 time scales as distance/velocity = distance/(Q/A) = distance*A/Q
        # Since internal uses constant BASE_VELOCITY = FLOW_RATE/CROSS_SECTION,
        # scale by (cross_section/FLOW_RATE) / (CROSS_SECTION/FLOW_RATE) = cross_section/CROSS_SECTION
        # Wait, need to think more carefully.
        # run_r1 returns time = distance / BASE_VELOCITY where BASE_VELOCITY = 30/12 = 2.5 m/min
        # For a different Q or A, the correct time = distance / (flow_rate/cross_section)
        # So scaling factor = BASE_VELOCITY / (flow_rate/cross_section) = (30/12) / (Q/A) = 30*A/(12*Q) = 2.5*A/Q
        scale = BASE_VELOCITY / (flow_rate / cross_section) if flow_rate > 0 else 1
        t_r1_scaled = {k: v * scale + initial_offset for k, v in t_r1.items()}

        # R3 with gravity
        t_r3 = run_r3(nodes, edges, src_node, alpha=alpha)
        t_r3_scaled = {k: v * scale + initial_offset for k, v in t_r3.items()}

        # Manning model
        t_man = compute_manning_water_times(nodes, edges, src_node, n_val, flow_rate, cross_section)
        t_man_off = {k: v + initial_offset for k, v in t_man.items()}

        man_max = max(t_man_off.values()) if t_man_off else 0
        man_mean = np.mean(list(t_man_off.values())) if t_man_off else 0
        r1_max = max(t_r1_scaled.values()) if t_r1_scaled else 0
        r3_max = max(t_r3_scaled.values()) if t_r3_scaled else 0

        result[f'm{mid}_manning_max'] = round(man_max, 2)
        result[f'm{mid}_manning_mean'] = round(man_mean, 2)
        result[f'm{mid}_r1_max'] = round(r1_max, 2)
        result[f'm{mid}_r3_max'] = round(r3_max, 2)

        if mid == 2:
            m1_r1_max = result.get('m1_r1_max', 0)
            ge_vs_r1 = (man_max / m1_r1_max - 1) * 100 if m1_r1_max > 0 else 0
            result[f'm2_manning_gravity_effect_pct'] = round(ge_vs_r1, 2)
            r3_ge = (r3_max / m1_r1_max - 1) * 100 if m1_r1_max > 0 else 0
            result[f'm2_r3_gravity_effect_pct'] = round(r3_ge, 2)

        # Escape check
        exits = find_exits_by_coords(nodes, EXIT_COORDS[mid])
        all_safe = True
        for wi, wpos in enumerate(WORKERS[mid], 1):
            safe, esc_time = escape_check_fast(nodes, edges, t_man_off, exits, wpos)
            if not safe:
                all_safe = False
            result[f'm{mid}_w{wi}_safe'] = safe
            result[f'm{mid}_w{wi}_escape'] = round(esc_time, 2) if esc_time else None

        result[f'm{mid}_all_safe'] = all_safe

    return result


def analyze_results(results, param_names):
    """Analyze MC results with correlation-based sensitivity."""
    n = len(results)
    param_data = {p: np.array([r[p] for r in results]) for p in param_names}

    output_keys = [k for k in results[0].keys() if k not in param_names]
    output_data = {}
    for k in output_keys:
        vals = [r.get(k) for r in results]
        if vals and None not in vals:
            output_data[k] = np.array(vals, dtype=float)

    analysis = {
        'n_samples': n,
        'parameters': {},
        'output_statistics': {},
        'parameter_importance': {},
        'comparison_with_previous': {},
        'conclusions': [],
    }

    for p in param_names:
        analysis['parameters'][p] = {
            'bounds': list(PARAM_BOUNDS[p]),
            'mean': float(np.mean(param_data[p])),
            'std': float(np.std(param_data[p])),
        }

    for k, vals in sorted(output_data.items()):
        stats = {
            'mean': float(np.mean(vals)),
            'std': float(np.std(vals)),
            'min': float(np.min(vals)),
            'max': float(np.max(vals)),
            'p5': float(np.percentile(vals, 5)),
            'p95': float(np.percentile(vals, 95)),
            'cv_pct': float(np.std(vals) / np.mean(vals) * 100) if np.mean(vals) > 0 else 0,
        }
        analysis['output_statistics'][k] = stats

        # Parameter importance: Pearson correlation
        importance = {}
        for p in param_names:
            x = param_data[p]
            y = vals
            corr = np.corrcoef(x, y)[0, 1]
            importance[p] = round(float(corr), 4)
        analysis['parameter_importance'][k] = importance

    # Manning gravity effect statistics
    ge_key = 'm2_manning_gravity_effect_pct'
    if ge_key in output_data:
        ge = output_data[ge_key]
        analysis['gravity_effect_manning'] = {
            'mean': float(np.mean(ge)),
            'std': float(np.std(ge)),
            'p5': float(np.percentile(ge, 5)),
            'p95': float(np.percentile(ge, 95)),
            'range': [float(np.min(ge)), float(np.max(ge))],
        }
        # Parameter importance for gravity effect
        ge_importance = {}
        for p in param_names:
            corr = np.corrcoef(param_data[p], ge)[0, 1]
            ge_importance[p] = round(float(corr), 4)
        analysis['gravity_effect_parameter_importance'] = ge_importance

        analysis['conclusions'].append(
            f"Manning gravity effect (M2/M1-1) under joint uncertainty "
            f"(n, α, A, Q): mean={np.mean(ge):.1f}%, "
            f"90% CI=[{np.percentile(ge, 5):.1f}%, {np.percentile(ge, 95):.1f}%], "
            f"range=[{np.min(ge):.1f}%, {np.max(ge):.1f}%]"
        )

    # Escape robustness
    safe_keys = [k for k in output_data if k.endswith('_all_safe')]
    if safe_keys:
        all_safe_across_samples = True
        for k in safe_keys:
            if not np.all(output_data[k]):
                all_safe_across_samples = False
                break
        analysis['escape_robustness'] = {
            'all_safe_across_all_samples': all_safe_across_samples,
        }
        analysis['conclusions'].append(
            f"Escape feasibility across all {n} samples (varying n, α, A, Q): "
            f"{'ALL SAFE' if all_safe_across_samples else 'SOME FAILURES'}"
        )

    # Parameter importance ranking
    ge_imp = analysis.get('gravity_effect_parameter_importance', {})
    if ge_imp:
        ranked = sorted(ge_imp.items(), key=lambda x: abs(x[1]), reverse=True)
        analysis['conclusions'].append(
            f"Parameter importance for Manning gravity effect: "
            + ", ".join(f"{p}={r:.3f}" for p, r in ranked)
        )

    return analysis


def print_report(analysis):
    """Print formatted analysis report."""
    print("\n" + "=" * 70)
    print("EXTENDED UNCERTAINTY ANALYSIS (with Manning n)")
    print("=" * 70)

    print(f"\nSamples: {analysis['n_samples']}")
    print(f"Parameters:")
    for p, info in analysis['parameters'].items():
        print(f"  {p}: [{info['bounds'][0]:.3f}, {info['bounds'][1]:.3f}]")

    # Gravity effect
    ge = analysis.get('gravity_effect_manning', {})
    if ge:
        print(f"\n--- Manning Gravity Effect ---")
        print(f"  Mean: {ge['mean']:.2f}%")
        print(f"  90% CI: [{ge['p5']:.2f}%, {ge['p95']:.2f}%]")
        print(f"  Range: [{ge['range'][0]:.2f}%, {ge['range'][1]:.2f}%]")

        print(f"\n  --- Parameter Importance for Gravity Effect ---")
        for p, r in sorted(analysis.get('gravity_effect_parameter_importance', {}).items(),
                            key=lambda x: abs(x[1]), reverse=True):
            print(f"    {p}: |r|={abs(r):.4f} ({r:+.4f})")

    print(f"\n--- Conclusions ---")
    for c in analysis['conclusions']:
        print(f"  • {c}")

    # Save
    out_path = os.path.join(OUTPUT_DIR, 'extended_uncertainty.json')
    with open(out_path, 'w') as f:
        json.dump(analysis, f, indent=2, default=str)
    print(f"\nResults saved: {out_path}")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--n-samples', type=int, default=500,
                        help='Number of LHS samples')
    parser.add_argument('--quick', action='store_true',
                        help='Quick test with 10 samples')
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()

    n_samples = 10 if args.quick else args.n_samples
    param_names, samples = latin_hypercube_sample(n_samples, PARAM_BOUNDS, args.seed)

    print(f"Extended uncertainty analysis: {n_samples} samples")
    print(f"Parameters: n∈[0.020,0.070], α∈[0.5,2.0], A∈[4,20]m², Q∈[20,40]m³/min")

    results = []
    for i in range(n_samples):
        r = run_single_sample(samples[i], param_names)
        results.append(r)
        if (i + 1) % 50 == 0:
            print(f"  Completed {i+1}/{n_samples}")

    analysis = analyze_results(results, param_names)
    analysis['n_samples'] = n_samples
    print_report(analysis)
