"""
D题 Visualization Module: Mine network topology, water propagation, escape paths.

Generates publication-quality figures for the paper and modeling validation.
Usage: python visualize.py [--round ROUND]
"""
import sys, os, json, argparse
import numpy as np

# Force matplotlib to not use any X server backend
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch
import matplotlib.lines as mlines

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, compute_edge_lengths, euclidean_dist_3d

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'
FIGS_DIR = os.path.join(OUTPUT_DIR, 'figures')
os.makedirs(FIGS_DIR, exist_ok=True)

# Mine colors for consistent styling
# Add SimHei or fallback CJK font if available
try:
    # Try to find CJK font for better rendering
    import matplotlib.font_manager as fm
    cjk_fonts = [f for f in fm.findSystemFonts() if 'simhei' in f.lower() or 'noto' in f.lower() and 'cjk' in f.lower() or 'msyh' in f.lower()]
    if cjk_fonts:
        plt.rcParams['font.family'] = fm.FontProperties(fname=cjk_fonts[0]).get_name()
except:
    pass
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Noto Sans CJK SC', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

MINE_COLORS = {1: '#2196F3', 2: '#FF5722'}
MINE_NAMES = {1: 'Mine 1 (Flat)', 2: 'Mine 2 (3D)'}

# Source, exit, worker styling
SOURCE_STYLE = {'marker': 's', 's': 200, 'c': 'red', 'edgecolors': 'black', 'linewidths': 2, 'zorder': 5}
EXIT_STYLE = {'marker': 'o', 's': 180, 'c': 'green', 'edgecolors': 'black', 'linewidths': 2, 'zorder': 5}
WORKER_STYLE = {'marker': 'X', 's': 200, 'c': 'gold', 'edgecolors': 'black', 'linewidths': 2, 'zorder': 5}

Q1_SOURCES = {
    1: (5349.03, 4931.90, 10.00),  # A1
    2: (4143.12, 4376.28, 6.33),   # A2
}
Q3_SOURCES = {
    1: (3760.40, 3808.33, 10.00),  # B1
    2: (5883.14, 5643.35, 40.37),  # B2
}
EXIT_COORDS = {
    1: [(3252.16, 3326.63, 10.00), (3173.10, 2819.97, 10.00)],
    2: [(6336.99, 6073.22, 36.15), (6416.05, 6579.88, 8.69)],
}
WORKERS = {
    1: [(5808.18, 5367.75, 10.00), (5194.00, 4785.31, 10.00), (6190.81, 3434.29, 10.00)],
    2: [(4395.15, 4614.53, 6.59), (3398.34, 5965.56, 1.31), (3879.44, 4125.47, 6.22)],
}


def plot_network_topology(mine_id=1, save=True):
    """Plot mine tunnel network topology with elevation coloring."""
    nodes, edges = load_mine(mine_id)
    adj = build_adjacency(nodes, edges)

    fig, ax = plt.subplots(1, 1, figsize=(14, 10))

    # Get node coordinates
    xs = np.array([nodes[n][0] for n in nodes])
    ys = np.array([nodes[n][1] for n in nodes])
    zs = np.array([nodes[n][2] for n in nodes])

    # Plot edges
    for eid, n1, n2 in edges:
        if n1 in nodes and n2 in nodes:
            x = [nodes[n1][0], nodes[n2][0]]
            y = [nodes[n1][1], nodes[n2][1]]
            ax.plot(x, y, 'gray', linewidth=0.5, alpha=0.4)

    # Plot nodes colored by elevation
    scatter = ax.scatter(xs, ys, c=zs, cmap='viridis', s=15, alpha=0.8,
                         vmin=min(zs), vmax=max(zs))

    # Mark source
    src = Q1_SOURCES[mine_id]
    ax.scatter([src[0]], [src[1]], **SOURCE_STYLE, label=f'Source A{mine_id}')

    # Mark exits
    for ex in EXIT_COORDS[mine_id]:
        ax.scatter([ex[0]], [ex[1]], **EXIT_STYLE, label='Exit' if ex == EXIT_COORDS[mine_id][0] else '')

    # Mark workers
    for w in WORKERS[mine_id]:
        ax.scatter([w[0]], [w[1]], **WORKER_STYLE, label='Worker' if w == WORKERS[mine_id][0] else '')

    ax.set_title(f'{MINE_NAMES[mine_id]} Tunnel Network', fontsize=14, fontweight='bold')
    ax.set_xlabel('X Coordinate (m)', fontsize=12)
    ax.set_ylabel('Y Coordinate (m)', fontsize=12)
    ax.set_aspect('equal')

    cbar = fig.colorbar(scatter, ax=ax, label='Elevation Z (m)', shrink=0.8)
    ax.legend(loc='upper right', fontsize=10)

    # Add annotation with stats
    z_range = max(zs) - min(zs)
    stats_text = f'Nodes: {len(nodes)}\nEdges: {len(edges)}\nZ range: {min(zs):.1f}~{max(zs):.1f}m\nRange: {z_range:.2f}m'
    ax.text(0.02, 0.98, stats_text, transform=ax.transAxes, fontsize=10,
            verticalalignment='top', bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))

    plt.tight_layout()
    if save:
        path = os.path.join(FIGS_DIR, f'network_topology_M{mine_id}.png')
        fig.savefig(path, dpi=200, bbox_inches='tight')
        print(f"  Saved: {path}")
    plt.close()
    return fig


def plot_water_propagation(mine_id=1, load_json=True, save=True):
    """Plot water arrival times as a heatmap on the network."""
    nodes, edges = load_mine(mine_id)
    adj = build_adjacency(nodes, edges)

    # Load node arrival times from pipeline results
    node_times = {}
    if load_json:
        for fname in os.listdir(OUTPUT_DIR):
            if fname.startswith('pipeline_results_') and fname.endswith('.json'):
                fpath = os.path.join(OUTPUT_DIR, fname)
                with open(fpath) as f:
                    data = json.load(f)
                key = f'mine{mine_id}_q1'
                if key in data:
                    # We need per-node times — load from xlsx instead
                    pass

    # Load from xlsx output
    q1_path = os.path.join(OUTPUT_DIR, f'q1_result1-{mine_id}_output.xlsx')
    if os.path.exists(q1_path):
        import openpyxl
        wb = openpyxl.load_workbook(q1_path, data_only=True)
        ws = wb['端点水流到达时刻']
        for row in ws.iter_rows(min_row=3, values_only=True):
            if row[0] and row[1] is not None:
                node_times[row[0]] = float(row[1])
        wb.close()

    if not node_times:
        print(f"  WARNING: No water arrival times found for Mine {mine_id}")
        return None

    fig, ax = plt.subplots(1, 1, figsize=(14, 10))

    xs = np.array([nodes[n][0] for n in nodes])
    ys = np.array([nodes[n][1] for n in nodes])
    times = np.array([node_times.get(n, np.nan) for n in nodes])

    # Plot edges with grayscale baseline
    for eid, n1, n2 in edges:
        if n1 in nodes and n2 in nodes:
            x = [nodes[n1][0], nodes[n2][0]]
            y = [nodes[n1][1], nodes[n2][1]]
            ax.plot(x, y, 'gray', linewidth=0.5, alpha=0.3)

    # Plot nodes colored by arrival time (log scale better for wide range)
    valid = ~np.isnan(times)
    if np.any(valid):
        scatter = ax.scatter(xs[valid], ys[valid], c=times[valid],
                             cmap='YlOrRd', s=20, alpha=0.9,
                             norm=matplotlib.colors.LogNorm(),
                             edgecolors='black', linewidth=0.3)

        cbar = fig.colorbar(scatter, ax=ax, label='Water arrival time (min, log scale)', shrink=0.8)

    # Mark source
    src = Q1_SOURCES[mine_id]
    ax.scatter([src[0]], [src[1]], **SOURCE_STYLE, label=f'Source A{mine_id}')

    # Mark exits
    for ex in EXIT_COORDS[mine_id]:
        ax.scatter([ex[0]], [ex[1]], **EXIT_STYLE)

    ax.set_title(f'{MINE_NAMES[mine_id]} Water Propagation Time', fontsize=14, fontweight='bold')
    ax.set_xlabel('X Coordinate (m)', fontsize=12)
    ax.set_ylabel('Y Coordinate (m)', fontsize=12)
    ax.set_aspect('equal')

    # Stats
    max_node = max(node_times, key=node_times.get)
    stats_text = (f'Max: {max(node_times.values()):.1f} min\n'
                  f'Min: {min(node_times.values()):.1f} min\n'
                  f'Mean: {np.mean(list(node_times.values())):.1f} min\n'
                  f'Reached: {len(node_times)}/{len(nodes)} nodes')
    ax.text(0.02, 0.98, stats_text, transform=ax.transAxes, fontsize=10,
            verticalalignment='top', bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
    ax.legend(loc='upper right', fontsize=10)

    plt.tight_layout()
    if save:
        path = os.path.join(FIGS_DIR, f'water_propagation_M{mine_id}.png')
        fig.savefig(path, dpi=200, bbox_inches='tight')
        print(f"  Saved: {path}")
    plt.close()
    return fig


def plot_dual_source_comparison(mine_id=1, save=True):
    """Compare Q1 vs Q3 water arrival times."""
    nodes, edges = load_mine(mine_id)

    def load_node_times(q_prefix):
        path = os.path.join(OUTPUT_DIR, f'{q_prefix}_output.xlsx')
        if not os.path.exists(path):
            return {}
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=True)
        ws = wb['端点水流到达时刻']
        times = {}
        for row in ws.iter_rows(min_row=3, values_only=True):
            if row[0] and row[1] is not None:
                times[row[0]] = float(row[1])
        wb.close()
        return times

    q1_times = load_node_times(f'q1_result1-{mine_id}')
    q3_times = load_node_times(f'q3_result3-{mine_id}')

    if not q1_times or not q3_times:
        print(f"  WARNING: Missing data for Mine {mine_id} comparison")
        return None

    # Find common nodes
    common = [n for n in q1_times if n in q3_times]
    if not common:
        return None

    t1_vals = [q1_times[n] for n in common]
    t3_vals = [q3_times[n] for n in common]
    diff = [t3_vals[i] - t1_vals[i] for i in range(len(common))]

    fig, axes = plt.subplots(1, 3, figsize=(18, 6))

    # Scatter: Q1 vs Q3
    ax = axes[0]
    ax.scatter(t1_vals, t3_vals, s=5, alpha=0.5, c='steelblue')
    max_val = max(max(t1_vals), max(t3_vals))
    ax.plot([0, max_val], [0, max_val], 'r--', linewidth=1, alpha=0.5, label='y=x')
    ax.set_xlabel('Q1 Single Source Time (min)')
    ax.set_ylabel('Q3 Dual Source Time (min)')
    ax.set_title(f'{MINE_NAMES[mine_id]} Q1 vs Q3')
    ax.legend()
    ax.set_aspect('equal')

    # Histogram of differences
    ax = axes[1]
    ax.hist(diff, bins=50, alpha=0.7, color='steelblue', edgecolor='white')
    ax.set_xlabel('Q3 - Q1 (min)')
    ax.set_ylabel('Node Count')
    ax.set_title(f'Time Difference Distribution (mean={np.mean(diff):.2f} min)')
    ax.axvline(0, color='red', linestyle='--', linewidth=1)

    # Map view: color by difference
    ax = axes[2]
    xs = np.array([nodes[n][0] for n in common])
    ys = np.array([nodes[n][1] for n in common])
    scatter = ax.scatter(xs, ys, c=diff, cmap='RdBu_r', s=15, alpha=0.8,
                         norm=matplotlib.colors.SymLogNorm(linthresh=10, vmin=min(diff), vmax=max(diff)))
    fig.colorbar(scatter, ax=ax, label='Q3 - Q1 (min)', shrink=0.8)
    ax.set_title('Spatial: Dual-Source Time Difference')
    ax.set_aspect('equal')

    plt.tight_layout()
    if save:
        path = os.path.join(FIGS_DIR, f'dual_source_comparison_M{mine_id}.png')
        fig.savefig(path, dpi=200, bbox_inches='tight')
        print(f"  Saved: {path}")
    plt.close()
    return fig


def plot_escape_paths(mine_id=1, q_num=2, save=True):
    """Plot escape paths overlaid on mine network."""
    nodes = load_mine(mine_id)[0]
    adj = build_adjacency(*load_mine(mine_id))

    # Load escape paths
    prefix = f'q{q_num}_result{q_num}-{mine_id}'
    escape_data = []
    for wi in range(1, 4):
        fpath = os.path.join(OUTPUT_DIR, f'{prefix}_worker{wi}.xlsx')
        if not os.path.exists(fpath):
            continue
        import openpyxl
        wb = openpyxl.load_workbook(fpath, data_only=True)
        sn = f'工人{wi}逃生路径'
        ws = wb[sn]
        path_steps = []
        escape_time = None
        for row in ws.iter_rows(min_row=3, values_only=True):
            if row[4] is not None:
                path_steps.append({
                    'x': row[1], 'y': row[2], 'z': row[3],
                    'time': row[4], 'edge_id': row[5],
                })
            if row[0] == '最后':
                escape_time = row[4]
        wb.close()
        if path_steps:
            escape_data.append({
                'worker': wi,
                'steps': path_steps,
                'escape_time': escape_time,
            })

    if not escape_data:
        print(f"  No escape path data for M{mine_id} Q{q_num}")
        return None

    fig, ax = plt.subplots(1, 1, figsize=(14, 10))

    # Draw full network in light gray
    for eid, n1, n2 in load_mine(mine_id)[1]:
        if n1 in nodes and n2 in nodes:
            x = [nodes[n1][0], nodes[n2][0]]
            y = [nodes[n1][1], nodes[n2][1]]
            ax.plot(x, y, 'gray', linewidth=0.5, alpha=0.2)

    # Draw all nodes
    xs = np.array([nodes[n][0] for n in nodes])
    ys = np.array([nodes[n][1] for n in nodes])
    ax.scatter(xs, ys, c='gray', s=5, alpha=0.3)

    # Mark exits
    for ex in EXIT_COORDS[mine_id]:
        ax.scatter([ex[0]], [ex[1]], **EXIT_STYLE)

    # Mark workers
    for w in WORKERS[mine_id]:
        ax.scatter([w[0]], [w[1]], **WORKER_STYLE)

    # Draw escape paths with distinct colors
    path_colors = ['#E91E63', '#9C27B0', '#3F51B5']
    for ed in escape_data:
        wi = ed['worker']
        color = path_colors[(wi - 1) % len(path_colors)]
        steps = ed['steps']
        if len(steps) >= 2:
            xs_path = [s['x'] for s in steps]
            ys_path = [s['y'] for s in steps]
            ax.plot(xs_path, ys_path, color=color, linewidth=2.5, alpha=0.8,
                    label=f'W{wi} (escape {ed["escape_time"]:.1f} min)')
            # Mark start
            ax.scatter([xs_path[0]], [ys_path[0]], marker='o', s=120,
                       c=color, edgecolors='black', linewidths=2, zorder=5)
        elif len(steps) == 1:
            ax.scatter([steps[0]['x']], [steps[0]['y']], marker='o', s=120,
                       c=color, edgecolors='black', linewidths=2, label=f'W{wi}')
        et = ed['escape_time']
        ax.annotate(f'W{wi}: {et:.1f}min',
                     xy=(steps[-1]['x'], steps[-1]['y']),
                     xytext=(10, 10), textcoords='offset points',
                     fontsize=9, color=color, fontweight='bold')

    ax.set_title(f'{MINE_NAMES[mine_id]} Escape Paths (Q{q_num})', fontsize=14, fontweight='bold')
    ax.set_xlabel('X Coordinate (m)', fontsize=12)
    ax.set_ylabel('Y Coordinate (m)', fontsize=12)
    ax.set_aspect('equal')
    ax.legend(loc='upper right', fontsize=10)

    plt.tight_layout()
    if save:
        path = os.path.join(FIGS_DIR, f'escape_paths_M{mine_id}_Q{q_num}.png')
        fig.savefig(path, dpi=200, bbox_inches='tight')
        print(f"  Saved: {path}")
    plt.close()
    return fig


def plot_cross_model_comparison(save=True):
    """Plot R1 vs R2 vs R3 comparison bar chart across both mines."""
    # Load cross-validation data
    cv_path = os.path.join(OUTPUT_DIR, 'r2_cross_validation.json')
    if not os.path.exists(cv_path):
        print("  No cross-validation data found")
        return None

    with open(cv_path) as f:
        cv_data = json.load(f)

    fig, axes = plt.subplots(1, 2, figsize=(16, 7))

    for idx, mid in enumerate([1, 2]):
        ax = axes[idx]
        mine_key = f'mine{mid}'
        if mine_key not in cv_data.get('mines', {}):
            continue
        md = cv_data['mines'][mine_key]

        models = ['R1 (Dijkstra)', 'R2 (Volume BFS)', 'R3 (Gravity)']
        max_times = [md['r1_max_min'], md['r2_max_min'], md['r3_max_min']]
        mean_times = [md['r1_mean_min'], md['r2_mean_min'], md['r3_mean_min']]

        x = np.arange(len(models))
        width = 0.35

        bars1 = ax.bar(x - width/2, max_times, width, label='Max time',
                       color='#E74C3C', alpha=0.85, edgecolor='black', linewidth=0.5)
        bars2 = ax.bar(x + width/2, mean_times, width, label='Mean time',
                       color='#3498DB', alpha=0.85, edgecolor='black', linewidth=0.5)

        # Add value labels
        for bar in bars1:
            height = bar.get_height()
            ax.annotate(f'{height:.0f}', xy=(bar.get_x() + bar.get_width()/2, height),
                        xytext=(0, 3), textcoords='offset points', ha='center', fontsize=9)
        for bar in bars2:
            height = bar.get_height()
            ax.annotate(f'{height:.0f}', xy=(bar.get_x() + bar.get_width()/2, height),
                        xytext=(0, 3), textcoords='offset points', ha='center', fontsize=9)

        ax.set_xticks(x)
        ax.set_xticklabels(models, fontsize=11)
        ax.set_ylabel('Time (min)', fontsize=12)
        ax.set_title(f'{MINE_NAMES[mid]}', fontsize=14, fontweight='bold')
        ax.legend(fontsize=10)
        ax.grid(axis='y', alpha=0.3)

        # R2/R1 ratio annotation
        r2_ratio = md['r2_max_min'] / md['r1_max_min'] if md['r1_max_min'] > 0 else 0
        r3_ratio = md['r3_max_min'] / md['r1_max_min'] if md['r1_max_min'] > 0 else 0
        if mid == 2:
            ratio_text = f'R2/R1 = {r2_ratio:.2f}x\nR3/R1 = {r3_ratio:.2f}x'
        else:
            ratio_text = f'R2/R1 = {r2_ratio:.2f}x'
        ax.text(0.97, 0.95, ratio_text, transform=ax.transAxes, fontsize=11,
                verticalalignment='top', horizontalalignment='right',
                bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8))

    fig.suptitle('Cross-Model Comparison: Water Arrival Time', fontsize=16, fontweight='bold', y=1.02)
    plt.tight_layout()
    if save:
        path = os.path.join(FIGS_DIR, 'cross_model_comparison.png')
        fig.savefig(path, dpi=200, bbox_inches='tight')
        print(f"  Saved: {path}")
    plt.close()
    return fig


def plot_alpha_sensitivity(save=True):
    """Plot α parameter sensitivity for Mine 2."""
    alpha_path = os.path.join(OUTPUT_DIR, 'alpha_scan_results.json')
    if not os.path.exists(alpha_path):
        print("  No alpha scan data found")
        return None

    with open(alpha_path) as f:
        data = json.load(f)

    fig, ax = plt.subplots(1, 1, figsize=(10, 7))

    alphas = []
    m1_max = []
    m2_max = []
    for run_key, run_data in data.get('runs', {}).items():
        alphas.append(run_data['gravity_strength'])
        m1_max.append(run_data.get('mine1_q1_max', 0))
        m2_max.append(run_data.get('mine2_q1_max', 0))

    alphas = np.array(alphas)
    m1_max = np.array(m1_max)
    m2_max = np.array(m2_max)

    ax.plot(alphas, m1_max, 'o-', color=MINE_COLORS[1], linewidth=2.5, markersize=10,
            label='M1 (Flat, gravity-independent)', markerfacecolor='white')
    ax.plot(alphas, m2_max, 's-', color=MINE_COLORS[2], linewidth=2.5, markersize=10,
            label='M2 (3D, gravity-affected)', markerfacecolor='white')

    # Annotate gravity effect percentage
    base_m1 = m1_max[alphas == 1.0][0] if 1.0 in alphas else m1_max[0]
    for a, m2 in zip(alphas, m2_max):
        grav_pct = (m2 / base_m1 - 1) * 100
        ax.annotate(f'+{grav_pct:.1f}%', xy=(a, m2), xytext=(10, -15),
                    textcoords='offset points', fontsize=10, color=MINE_COLORS[2],
                    fontweight='bold', ha='center')

    ax.axvline(x=1.0, color='gray', linestyle='--', alpha=0.5, linewidth=1)
    ax.text(1.02, ax.get_ylim()[0], 'α=1.0 (default)', fontsize=9, color='gray', alpha=0.7)

    ax.set_xlabel('Gravity Correction Strength α', fontsize=13)
    ax.set_ylabel('Max Water Arrival Time (min)', fontsize=13)
    ax.set_title('α Parameter Sensitivity Analysis', fontsize=14, fontweight='bold')
    ax.legend(fontsize=12, loc='lower right')
    ax.grid(True, alpha=0.3)
    ax.set_xlim(min(alphas) - 0.2, max(alphas) + 0.2)

    # Add annotation box
    grav_range = (m2_max[0] / base_m1 - 1) * 100, (m2_max[-1] / base_m1 - 1) * 100
    note = (f'Gravity effect range: +{grav_range[0]:.1f}% to +{grav_range[1]:.1f}%\n'
            f'α = 0.5~2.0\n'
            f'Escape time unaffected by α')
    ax.text(0.97, 0.05, note, transform=ax.transAxes, fontsize=10,
            verticalalignment='bottom', horizontalalignment='right',
            bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.9))

    plt.tight_layout()
    if save:
        path = os.path.join(FIGS_DIR, 'alpha_sensitivity.png')
        fig.savefig(path, dpi=200, bbox_inches='tight')
        print(f"  Saved: {path}")
    plt.close()
    return fig


def generate_all_figures():
    """Generate all figures for the D problem."""
    print("=" * 60)
    print("Generating all D problem figures")
    print("=" * 60)

    # 1. Network topology
    print("\n--- Network Topology ---")
    for mid in [1, 2]:
        plot_network_topology(mid)

    # 2. Water propagation (Q1)
    print("\n--- Water Propagation (Q1) ---")
    for mid in [1, 2]:
        plot_water_propagation(mid)

    # 3. Dual-source comparison (Q1 vs Q3)
    print("\n--- Dual-Source Comparison (Q1 vs Q3) ---")
    for mid in [1, 2]:
        plot_dual_source_comparison(mid)

    # 4. Escape paths (Q2)
    print("\n--- Escape Paths (Q2) ---")
    for mid in [1, 2]:
        plot_escape_paths(mid, q_num=2)

    # 5. Escape paths (Q4)
    print("\n--- Escape Paths (Q4) ---")
    for mid in [1, 2]:
        plot_escape_paths(mid, q_num=4)

    # 6. Cross-model comparison
    print("\n--- Cross-Model Comparison ---")
    plot_cross_model_comparison()

    # 7. Alpha sensitivity
    print("\n--- Alpha Sensitivity ---")
    plot_alpha_sensitivity()

    print(f"\n{'='*60}")
    print(f"All figures saved to: {FIGS_DIR}")
    print(f"{'='*60}")

    # Count generated files
    files = [f for f in os.listdir(FIGS_DIR) if f.endswith('.png')]
    print(f"Total figures generated: {len(files)}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Generate D problem visualizations')
    parser.add_argument('--type', choices=['all', 'network', 'water', 'escape', 'comparison', 'alpha'],
                        default='all', help='Figure type to generate')
    parser.add_argument('--mine', type=int, choices=[1, 2], default=None,
                        help='Mine ID (default: both for applicable types)')
    args = parser.parse_args()

    if args.type == 'network':
        for mid in ([args.mine] if args.mine else [1, 2]):
            plot_network_topology(mid)
    elif args.type == 'water':
        for mid in ([args.mine] if args.mine else [1, 2]):
            plot_water_propagation(mid)
    elif args.type == 'escape':
        for mid in ([args.mine] if args.mine else [1, 2]):
            plot_escape_paths(mid, q_num=2)
            plot_escape_paths(mid, q_num=4)
    elif args.type == 'comparison':
        for mid in ([args.mine] if args.mine else [1, 2]):
            plot_dual_source_comparison(mid)
        plot_cross_model_comparison()
    elif args.type == 'alpha':
        plot_alpha_sensitivity()
    else:
        generate_all_figures()
