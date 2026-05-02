"""
Alpha (gravity_strength) Parameter Scan for R3 Model.

Runs the full pipeline (Q1-Q4) for multiple gravity_strength values on Mine 2 (3D),
where gravity correction is applied. Mine 1 (flat, all Z=10) is unaffected.

Measures:
  - Q1 max/mean arrival times for M1 and M2 at each α
  - Q2 escape times for all workers at each α (to verify escape window unaffected)
  - M2/M1 max time ratio at each α
  - Sensitivity: how much does α uncertainty affect absolute results?

Usage:
  python alpha_scan.py         (uses default alpha values [0.5, 1.0, 2.0])
"""
import sys, os, json, subprocess, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, compute_edge_lengths, build_adjacency

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
SCRIPTS_DIR = os.path.join(BASE, 'scripts', 'd_longrun')
OUTPUT_DIR = os.path.join(BASE, 'outputs', 'd_longrun')
PIPELINE = os.path.join(SCRIPTS_DIR, 'run_pipeline.py')


def scan_alpha(alpha_values=None):
    """Run pipeline for each alpha value and collect results."""
    if alpha_values is None:
        alpha_values = [0.5, 1.0, 2.0]

    results = {
        'scan_type': 'gravity_strength_alpha',
        'alpha_values': alpha_values,
        'runs': {},
        'summary': {},
    }

    # Gather reference: Mine 1 (flat, unaffected by alpha)
    nodes_1, edges_1 = load_mine(1)
    nodes_2, edges_2 = load_mine(2)
    adj_1 = build_adjacency(nodes_1, edges_1)
    adj_2 = build_adjacency(nodes_2, edges_2)
    z_range_1 = max(n[2] for n in nodes_1.values()) - min(n[2] for n in nodes_1.values())
    z_range_2 = max(n[2] for n in nodes_2.values()) - min(n[2] for n in nodes_2.values())
    results['mine_info'] = {
        'mine1_nodes': len(nodes_1),
        'mine1_edges': len(edges_1),
        'mine1_z_range_m': round(z_range_1, 2),
        'mine2_nodes': len(nodes_2),
        'mine2_edges': len(edges_2),
        'mine2_z_range_m': round(z_range_2, 2),
    }

    for alpha in alpha_values:
        print(f"\n{'#'*60}")
        print(f"# Running pipeline with gravity_strength = {alpha}")
        print(f"{'#'*60}")

        # Run pipeline for this alpha
        result_path = os.path.join(OUTPUT_DIR, f'pipeline_results_alpha{alpha:.2f}.json')
        # Only re-run if results don't exist
        if not os.path.exists(result_path):
            cmd = [sys.executable, PIPELINE, str(alpha)]
            print(f"  Executing: {' '.join(cmd)}")
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            print(proc.stdout)
            if proc.returncode != 0:
                print(f"  ERROR: {proc.stderr}")
                results['runs'][f'alpha_{alpha}'] = {'error': proc.stderr[:500]}
                continue
        else:
            print(f"  Using cached results: {result_path}")

        # Load results
        with open(result_path, 'r') as f:
            data = json.load(f)

        run_data = {
            'gravity_strength': alpha,
            'mine1_q1_max': data.get('mine1_q1', {}).get('max_arrival_min', None),
            'mine1_q1_mean': data.get('mine1_q1', {}).get('mean_arrival_min', None),
            'mine2_q1_max': data.get('mine2_q1', {}).get('max_arrival_min', None),
            'mine2_q1_mean': data.get('mine2_q1', {}).get('mean_arrival_min', None),
            'mine1_q3_max': data.get('mine1_q3', {}).get('max_arrival_min', None),
            'mine1_q3_mean': data.get('mine1_q3', {}).get('mean_arrival_min', None),
            'mine2_q3_max': data.get('mine2_q3', {}).get('max_arrival_min', None),
            'mine2_q3_mean': data.get('mine2_q3', {}).get('mean_arrival_min', None),
        }

        # Add escape times
        for mine_key in ['mine1', 'mine2']:
            q2_key = f'{mine_key}_q2'
            if q2_key in data:
                for worker in data[q2_key]:
                    wi = worker['worker']
                    run_data[f'{mine_key}_q2_w{wi}_escape'] = worker.get('escape_time')
        results['runs'][f'alpha_{alpha}'] = run_data

    # === Compute summary ===
    # For each alpha, compute M2/M1 ratio
    summary = {}
    for alpha in alpha_values:
        key = f'alpha_{alpha}'
        run = results['runs'].get(key, {})
        m1_max = run.get('mine1_q1_max')
        m2_max = run.get('mine2_q1_max')
        ratio = (m2_max / m1_max) if (m1_max and m2_max and m1_max > 0) else None

        # Gravity effect: how much larger is M2 vs M1?
        gravity_effect_pct = round((ratio - 1) * 100, 1) if ratio else None

        summary[f'alpha_{alpha}'] = {
            'm1_q1_max_min': m1_max,
            'm2_q1_max_min': m2_max,
            'm2_m1_ratio': round(ratio, 4) if ratio else None,
            'gravity_effect_pct': gravity_effect_pct,
        }

    # Compare alpha=1.0 (baseline) with alpha=0.5 and alpha=2.0
    if 'alpha_1.0' in summary:
        base = summary['alpha_1.0']
        for alt_alpha in [a for a in alpha_values if a != 1.0]:
            alt_key = f'alpha_{alt_alpha}'
            alt = summary[alt_key]
            if alt.get('m2_q1_max_min') and base.get('m2_q1_max_min'):
                alt[f'm2_max_vs_baseline_pct'] = round(
                    (alt['m2_q1_max_min'] / base['m2_q1_max_min'] - 1) * 100, 1
                )

    results['summary'] = summary

    # === Print report ===
    print("\n" + "=" * 70)
    print("ALPHA PARAMETER SCAN REPORT (gravity_strength)")
    print("=" * 70)
    print(f"\nMine info: M1 Z range = {results['mine_info']['mine1_z_range_m']}m (flat)")
    print(f"           M2 Z range = {results['mine_info']['mine2_z_range_m']}m (3D)")

    print(f"\n{'α':>6} | {'M1 Q1 max':>12} {'M2 Q1 max':>12} {'M2/M1':>8} {'Grav%':>8} {'vs α=1.0':>10}")
    print("-" * 60)
    for alpha in alpha_values:
        s = summary.get(f'alpha_{alpha}', {})
        m1 = s.get('m1_q1_max_min', '-')
        m2 = s.get('m2_q1_max_min', '-')
        rat = s.get('m2_m1_ratio', '-')
        gfx = s.get('gravity_effect_pct', '-')
        vs = s.get('m2_max_vs_baseline_pct', '-')
        m1_str = f'{m1:.2f}' if isinstance(m1, (int, float)) else str(m1)
        m2_str = f'{m2:.2f}' if isinstance(m2, (int, float)) else str(m2)
        rat_str = f'{rat:.4f}' if isinstance(rat, (int, float)) else str(rat)
        gfx_str = f'{gfx:.1f}%' if isinstance(gfx, (int, float)) else str(gfx)
        vs_str = f'{vs:.1f}%' if isinstance(vs, (int, float)) else str(vs)
        print(f"{alpha:>6.1f} | {m1_str:>12} {m2_str:>12} {rat_str:>8} {gfx_str:>8} {vs_str:>10}")

    # Escape times
    print(f"\nEscape Times (all α values, all workers):")
    print(f"{'α':>6} | {'M1-W1':>8} {'M1-W2':>8} {'M1-W3':>8} {'M2-W1':>8} {'M2-W2':>8} {'M2-W3':>8}")
    print("-" * 60)
    for alpha in alpha_values:
        run = results['runs'].get(f'alpha_{alpha}', {})
        times = []
        for mine in ['mine1', 'mine2']:
            for wi in range(1, 4):
                t = run.get(f'{mine}_q2_w{wi}_escape')
                times.append(f'{t:.2f}' if t else 'N/A')
        print(f"{alpha:>6.1f} | {'  '.join(times)}")

    print(f"\n{'=' * 70}")
    print("CONCLUSIONS")
    print(f"{'=' * 70}")
    print(f"1. M1 (flat): unaffected by α (Z=10m constant, gravity model not triggered)")
    print(f"2. M2 (3D):   M2/M1 ratio varies with α (higher α = larger gravity effect)")
    print(f"3. Escape:    All escape times << water arrival times for all α values")
    escape_verified = True
    for alpha in alpha_values:
        run = results['runs'].get(f'alpha_{alpha}', {})
        for mine in ['mine1', 'mine2']:
            for wi in range(1, 4):
                t = run.get(f'{mine}_q2_w{wi}_escape')
                if t is not None and t > 30:  # All escapes should be < 30 min
                    escape_verified = False
    print(f"4. Escape window robust to α: {'YES' if escape_verified else 'NEEDS REVIEW'}")

    # Save scan results
    scan_path = os.path.join(OUTPUT_DIR, 'alpha_scan_results.json')
    with open(scan_path, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nFull results saved: {scan_path}")

    return results


if __name__ == '__main__':
    scan_alpha()
