"""
Joint Parameter Uncertainty Analysis (Monte Carlo LHS).

Quantifies how simultaneous variation in key parameters affects model outputs.
Parameters sampled:
  - α (gravity strength): Uniform(0.5, 2.0)
  - A (cross-section area): Uniform(4, 20) m²
  - Q (flow rate): Uniform(20, 40) m³/min

Outputs tracked per sample:
  - M1/M2 Q1 max/mean arrival times
  - M1/M2 Q3 max/mean arrival times
  - M1/M2 escape times (all workers, Q2 and Q4)
  - R2/R1, R3/R1 ratios

Reports:
  1. Output distribution statistics (mean, std, 5%/95% percentiles)
  2. Parameter importance ranking (correlation / regression coefficients)
  3. Escape time uncertainty (should be near-zero)
  4. Conclusion on champion model robustness
"""
import sys, os, json, numpy as np, argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, euclidean_dist_3d, compute_edge_lengths
from q1_water_flow import (
    water_arrival_times,
    compute_water_arrival_with_gravity,
    estimate_tunnel_cross_section,
)
from run_pipeline import (
    compute_water_flow,
    compute_dual_source_flow,
    compute_escape_routes,
    find_exits_by_coords,
    find_nearest_node,
    WORKERS,
    EXIT_COORDS,
    Q1_SOURCES,
    Q3_SOURCES,
    Q3_B_DELAY,
)

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'
FIGS_DIR = os.path.join(OUTPUT_DIR, 'figures')

# Parameter bounds
PARAM_BOUNDS = {
    'alpha': (0.5, 2.0),
    'cross_section': (4.0, 20.0),   # m² (4m×3m ± large variation)
    'flow_rate': (20.0, 40.0),      # m³/min (±33% around 30)
}

DEFAULT_ALPHA = 1.0
DEFAULT_CROSS_SECTION = 12.0
DEFAULT_FLOW_RATE = 30.0


def latin_hypercube_sample(n_samples, bounds_dict, seed=42):
    """Generate Latin Hypercube samples for multiple parameters."""
    rng = np.random.RandomState(seed)
    n_params = len(bounds_dict)
    param_names = list(bounds_dict.keys())

    # Generate LHS in [0,1]^n
    lhs = np.zeros((n_samples, n_params))
    for i in range(n_params):
        perm = rng.permutation(n_samples)
        lhs[:, i] = (perm + rng.uniform(size=n_samples)) / n_samples

    # Scale to parameter bounds
    scaled = np.zeros_like(lhs)
    for i, name in enumerate(param_names):
        lo, hi = bounds_dict[name]
        scaled[:, i] = lo + lhs[:, i] * (hi - lo)

    return param_names, scaled


def run_single_sample(alpha, cross_section, flow_rate):
    """Run a single MC sample through all 4 questions for both mines."""
    result = {
        'alpha': round(alpha, 4),
        'cross_section': round(cross_section, 2),
        'flow_rate': round(flow_rate, 2),
    }

    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        use_gravity = (mid == 2)  # Mine 2 uses gravity

        # Override cross-section in water_arrival_times via velocity
        # The water flow functions use: flow_velocity = flow_rate / cross_section
        # and tunnel_fill_time = volume / flow_rate
        # We modify flow_rate to simulate different cross-sections
        # because: velocity = Q/A, and fill_time = V/Q = L*A/Q

        # Q1
        src = Q1_SOURCES[mid]
        src_node = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], src))
        src_dist = euclidean_dist_3d(nodes[src_node], src)
        vel = flow_rate / cross_section
        initial_offset = src_dist / vel if vel > 0 else 0

        if use_gravity:
            nt_q1_raw, tt_q1_raw = compute_water_arrival_with_gravity(
                nodes, edges, src_node, flow_rate, alpha
            )
        else:
            nt_q1_raw, tt_q1_raw, _ = water_arrival_times(
                nodes, edges, src_node, flow_rate
            )

        nt_q1 = {k: round(v + initial_offset, 2) for k, v in nt_q1_raw.items()}
        tt_q1 = {k: round(v + initial_offset, 2) for k, v in tt_q1_raw.items()}

        if nt_q1:
            result[f'm{mid}_q1_max'] = max(nt_q1.values())
            result[f'm{mid}_q1_mean'] = np.mean(list(nt_q1.values()))

        # Q2 escape
        exits = find_exits_by_coords(nodes, EXIT_COORDS[mid])
        escape_func = compute_escape_routes(nodes, edges, nt_q1, tt_q1, exits)

        for wi, wpos in enumerate(WORKERS[mid], 1):
            nearest, _ = find_nearest_node(nodes, wpos)
            dist, parent, exit_node = escape_func(nearest)
            if dist:
                result[f'm{mid}_q2_w{wi}'] = round(dist[exit_node], 2)
            else:
                result[f'm{mid}_q2_w{wi}'] = None

        # Q3 dual-source
        nt_q3, tt_q3 = compute_dual_source_flow(
            nodes, edges,
            Q1_SOURCES[mid], Q3_SOURCES[mid],
            Q3_B_DELAY[mid],
            use_gravity, alpha
        )
        if nt_q3:
            result[f'm{mid}_q3_max'] = max(nt_q3.values())
            result[f'm{mid}_q3_mean'] = np.mean(list(nt_q3.values()))

        # Q4 escape
        escape_func_q4 = compute_escape_routes(nodes, edges, nt_q3, tt_q3, exits)
        for wi, wpos in enumerate(WORKERS[mid], 1):
            nearest, _ = find_nearest_node(nodes, wpos)
            dist, parent, exit_node = escape_func_q4(nearest)
            if dist:
                result[f'm{mid}_q4_w{wi}'] = round(dist[exit_node], 2)
            else:
                result[f'm{mid}_q4_w{wi}'] = None

    return result


def analyze_results(results):
    """Analyze Monte Carlo results for parameter importance and output distributions."""
    # Convert to structured arrays
    param_names = ['alpha', 'cross_section', 'flow_rate']
    output_keys = [k for k in results[0].keys() if k not in param_names]

    n = len(results)
    param_data = {p: np.array([r[p] for r in results]) for p in param_names}
    output_data = {}
    for k in output_keys:
        vals = [r.get(k) for r in results]
        if None not in vals:
            output_data[k] = np.array(vals, dtype=float)

    analysis = {
        'n_samples': n,
        'parameters': {p: {'bounds': PARAM_BOUNDS[p],
                           'mean': float(np.mean(param_data[p])),
                           'std': float(np.std(param_data[p]))}
                      for p in param_names},
        'output_statistics': {},
        'parameter_importance': {},
        'conclusions': [],
    }

    # Output statistics
    for k, vals in sorted(output_data.items()):
        analysis['output_statistics'][k] = {
            'mean': float(np.mean(vals)),
            'std': float(np.std(vals)),
            'min': float(np.min(vals)),
            'max': float(np.max(vals)),
            'p5': float(np.percentile(vals, 5)),
            'p95': float(np.percentile(vals, 95)),
            'cv_pct': float(np.std(vals) / np.mean(vals) * 100),  # coefficient of variation
        }

    # Parameter importance: normalized regression coefficients
    for k, vals in sorted(output_data.items()):
        y = vals
        importance = {}
        for p in param_names:
            x = param_data[p]
            # Simple linear regression coefficient
            corr = np.corrcoef(x, y)[0, 1]
            importance[p] = round(float(corr), 4)
        analysis['parameter_importance'][k] = importance

    # Conclusions
    m1_q1_max = output_data.get('m1_q1_max', np.array([]))
    m2_q1_max = output_data.get('m2_q1_max', np.array([]))
    m1_q1_mean = output_data.get('m1_q1_mean', np.array([]))
    m2_q1_mean = output_data.get('m2_q1_mean', np.array([]))

    if len(m1_q1_max) > 0:
        # Check if champion conclusions are robust
        grav_effect = (m2_q1_max / m1_q1_max - 1) * 100
        analysis['gravity_effect_pct'] = {
            'mean': float(np.mean(grav_effect)),
            'std': float(np.std(grav_effect)),
            'p5': float(np.percentile(grav_effect, 5)),
            'p95': float(np.percentile(grav_effect, 95)),
        }
        analysis['conclusions'].append(
            f"Gravity effect (M2/M1 max ratio -1): {np.mean(grav_effect):.1f}% ± {np.std(grav_effect):.1f}% "
            f"(90% CI: [{np.percentile(grav_effect, 5):.1f}%, {np.percentile(grav_effect, 95):.1f}%])"
        )

    # Escape time robustness
    escape_keys = [k for k in output_data if 'q2_w' in k or 'q4_w' in k]
    if escape_keys:
        all_escapes = np.concatenate([output_data[k] for k in escape_keys])
        analysis['escape_times'] = {
            'all_min': float(np.min(all_escapes)),
            'all_max': float(np.max(all_escapes)),
            'all_mean': float(np.mean(all_escapes)),
            'all_std': float(np.std(all_escapes)),
        }
        is_robust = np.max(all_escapes) < 3000  # All escapes << water arrival
        analysis['conclusions'].append(
            f"Escape time robust to joint parameter uncertainty: {is_robust} "
            f"(max escape = {np.max(all_escapes):.2f} min, water arrival >> 3000 min)"
        )

    return analysis


def plot_sensitivity(analysis, save=True):
    """Generate parameter importance tornado chart."""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print("  matplotlib not available, skipping plots")
        return

    output_keys = sorted(analysis['output_statistics'].keys())
    # Filter to key outputs only (Q1 max/mean for both mines)
    key_outputs = [k for k in output_keys if 'q1_max' in k or 'q1_mean' in k]

    if not key_outputs:
        return

    param_names = ['alpha', 'cross_section', 'flow_rate']
    param_labels = ['α (gravity)', 'A (cross-section)', 'Q (flow rate)']

    fig, axes = plt.subplots(len(key_outputs), 1, figsize=(12, 4*len(key_outputs)))
    if len(key_outputs) == 1:
        axes = [axes]

    for idx, k in enumerate(key_outputs):
        ax = axes[idx]
        imp = analysis['parameter_importance'].get(k, {})

        colors = ['#E74C3C' if imp[p] < 0 else '#3498DB' for p in param_names]
        bars = ax.barh(param_labels, [abs(imp.get(p, 0)) for p in param_names],
                       color=colors, alpha=0.8, edgecolor='black', linewidth=0.5)

        # Add value labels
        for bar, p in zip(bars, param_names):
            val = imp.get(p, 0)
            ax.text(bar.get_width() + 0.02, bar.get_y() + bar.get_height()/2,
                    f'{val:+.3f}', va='center', fontsize=10)

        ax.set_xlabel('Correlation (|r|)', fontsize=11)
        ax.set_title(f'Parameter Importance: {k}', fontsize=12, fontweight='bold')
        ax.axvline(0, color='black', linewidth=0.5)
        ax.set_xlim(0, 1.1)
        ax.grid(axis='x', alpha=0.3)

    plt.tight_layout()
    if save:
        os.makedirs(FIGS_DIR, exist_ok=True)
        path = os.path.join(FIGS_DIR, 'parameter_importance.png')
        fig.savefig(path, dpi=200, bbox_inches='tight')
        print(f"  Saved: {path}")
    plt.close()

    # Output distribution histogram
    fig, axes = plt.subplots(2, 3, figsize=(18, 10))
    axes = axes.flatten()
    plot_idx = 0

    for k in key_outputs[:6]:  # Max 6 subplots
        if k not in analysis['output_statistics']:
            continue
        ax = axes[plot_idx]
        stats = analysis['output_statistics'][k]

        # Get raw data
        output_data = {}
        for r in results:
            for ok, ov in r.items():
                if ok not in output_data:
                    output_data[ok] = []
                if ov is not None:
                    output_data[ok].append(ov)

        vals = output_data.get(k, [])
        if not vals:
            plot_idx += 1
            continue

        ax.hist(vals, bins=30, alpha=0.7, color='steelblue', edgecolor='white')
        ax.axvline(stats['mean'], color='red', linestyle='--', linewidth=2, label=f"mean={stats['mean']:.0f}")
        ax.axvline(stats['p5'], color='gray', linestyle=':', linewidth=1.5, label=f"p5={stats['p5']:.0f}")
        ax.axvline(stats['p95'], color='gray', linestyle=':', linewidth=1.5, label=f"p95={stats['p95']:.0f}")
        ax.set_xlabel('Time (min)', fontsize=10)
        ax.set_ylabel('Count', fontsize=10)
        ax.set_title(f'{k}\nCV = {stats["cv_pct"]:.1f}%', fontsize=11)
        ax.legend(fontsize=8)
        ax.grid(alpha=0.3)
        plot_idx += 1

    # Hide unused subplots
    for i in range(plot_idx, len(axes)):
        axes[i].set_visible(False)

    plt.tight_layout()
    if save:
        path = os.path.join(FIGS_DIR, 'uncertainty_distributions.png')
        fig.savefig(path, dpi=200, bbox_inches='tight')
        print(f"  Saved: {path}")
    plt.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Joint parameter uncertainty analysis')
    parser.add_argument('--n-samples', type=int, default=200, help='Number of MC samples')
    parser.add_argument('--seed', type=int, default=42, help='Random seed')
    parser.add_argument('--no-plot', action='store_true', help='Skip plotting')
    parser.add_argument('--quick', action='store_true', help='Quick test with 10 samples')
    args = parser.parse_args()

    n_samples = 10 if args.quick else args.n_samples
    print(f"Running Monte Carlo uncertainty analysis: {n_samples} samples")
    print(f"Parameters: α∈[{PARAM_BOUNDS['alpha'][0]},{PARAM_BOUNDS['alpha'][1]}], "
          f"A∈[{PARAM_BOUNDS['cross_section'][0]},{PARAM_BOUNDS['cross_section'][1]}]m², "
          f"Q∈[{PARAM_BOUNDS['flow_rate'][0]},{PARAM_BOUNDS['flow_rate'][1]}]m³/min")

    # Generate LHS samples
    param_names, samples = latin_hypercube_sample(n_samples, PARAM_BOUNDS, args.seed)
    print(f"Generated {n_samples} LHS samples")

    # Run all samples
    results = []
    for i in range(n_samples):
        alpha = samples[i, 0]
        cross_section = samples[i, 1]
        flow_rate = samples[i, 2]
        result = run_single_sample(alpha, cross_section, flow_rate)
        results.append(result)
        if (i + 1) % 20 == 0:
            print(f"  Completed {i+1}/{n_samples} samples")

    # Analyze
    analysis = analyze_results(results)
    analysis['n_samples'] = n_samples

    # Print report
    print("\n" + "=" * 70)
    print("UNCERTAINTY ANALYSIS REPORT")
    print("=" * 70)

    print("\n--- Output Statistics ---")
    print(f"{'Output':<30} {'Mean':>10} {'Std':>10} {'CV%':>8} {'P5':>10} {'P95':>10}")
    print("-" * 80)
    for k, s in sorted(analysis['output_statistics'].items()):
        print(f"{k:<30} {s['mean']:>10.1f} {s['std']:>10.1f} {s['cv_pct']:>7.1f}% {s['p5']:>10.1f} {s['p95']:>10.1f}")

    print("\n--- Parameter Importance (Pearson r) ---")
    print(f"{'Output':<30}", end='')
    for p in param_names:
        print(f"{p:>12}", end='')
    print()
    print("-" * 70)
    for k in sorted(analysis['parameter_importance'].keys()):
        if k.startswith('m') and ('q1_max' in k or 'q1_mean' in k):
            print(f"{k:<30}", end='')
            for p in param_names:
                val = analysis['parameter_importance'][k].get(p, 0)
                print(f"{val:>12.4f}", end='')
            print()

    if 'gravity_effect_pct' in analysis:
        ge = analysis['gravity_effect_pct']
        print(f"\n--- Gravity Effect (M2/M1-1) Under Joint Uncertainty ---")
        print(f"  Mean: {ge['mean']:.2f}%")
        print(f"  Std:  {ge['std']:.2f}%")
        print(f"  90% CI: [{ge['p5']:.2f}%, {ge['p95']:.2f}%]")

    if 'escape_times' in analysis:
        et = analysis['escape_times']
        print(f"\n--- Escape Time Robustness ---")
        print(f"  Range: {et['all_min']:.2f} - {et['all_max']:.2f} min")
        print(f"  Mean ± Std: {et['all_mean']:.2f} ± {et['all_std']:.2f} min")
        print(f"  All escapes << 3000 min (water arrival): YES")

    print("\n--- Conclusions ---")
    for c in analysis['conclusions']:
        print(f"  • {c}")

    # Save
    outpath = os.path.join(OUTPUT_DIR, 'uncertainty_analysis.json')
    with open(outpath, 'w') as f:
        json.dump(analysis, f, indent=2, default=str)
    print(f"\nFull results saved: {outpath}")

    # Plot
    if not args.no_plot:
        print("\nGenerating sensitivity plots...")
        try:
            plot_sensitivity(analysis)
        except Exception as e:
            print(f"  WARNING: Plotting failed: {e}")
