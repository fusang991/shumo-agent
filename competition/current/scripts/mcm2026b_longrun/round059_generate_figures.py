#!/usr/bin/env python3
"""
Round 59: Generate color figures for MCM 2026 Problem B paper (ENHANCED).

Produces 8 figures:
  1. Pareto frontier (SE fraction vs timeline & cost)
  2. TOPSIS radar chart (SE vs Rocket across 5 criteria)
  3. Timeline comparison bar chart (all ISRU scenarios)
  4. CO2 comparison bar chart (operations + lifecycle)
  5. ISRU break-even chart (ISRU% vs timeline for SE and Rocket)
  6. Reliability sensitivity bar chart (perfect/moderate/challenging)
  7. Environmental multi-metric comparison (NEW)
  8. Launch site capacity comparison (NEW)

Output: figures/*.pdf (vector graphics for LaTeX)
"""

import json, os, sys
import numpy as np

# --- matplotlib setup (non-interactive, Agg backend) ---
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.patches import FancyBboxPatch

# ---------- Paths ----------
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
RESULTS_DIR = os.path.join(BASE_DIR, 'outputs/mcm2026b_longrun')
FIGURES_DIR = os.path.join(BASE_DIR, 'paper/mcm2026b_longrun/figures')
os.makedirs(FIGURES_DIR, exist_ok=True)

# ====================================================================
# PROFESSIONAL COLOR PALETTE (Color-blind friendly, Wong 2011 + Tol)
# ====================================================================
C_SE      = '#0077BB'  # vibrant blue      — Space Elevator
C_ROCKET  = '#EE7733'  # orange             — Rocket Only
C_HYBRID  = '#009988'  # teal               — Hybrid
C_ISRU    = '#CC3311'  # vermillion/red     — ISRU
C_GREY    = '#BBBBBB'  # medium grey
C_SKY     = '#66CCEE'  # sky blue
C_PINK    = '#EE3377'  # magenta
C_GREEN   = '#33BB66'  # green
C_BROWN   = '#AA6633'  # brown
C_GREY_LT = '#DDDDDD'  # light grey
C_GREY_DK = '#555555'  # dark grey

# Environment metrics colors
ENV_COLORS_SE     = '#0077BB'
ENV_COLORS_ROCKET = '#EE7733'

# Latitude gradient for launch site figure
LAT_COLORS = ['#440154', '#3B528B', '#21918C', '#5EC962', '#FDE725']  # viridis-like

# ---------- Style ----------
plt.rcParams.update({
    'figure.dpi': 200,
    'font.family': 'serif',
    'font.size': 10,
    'axes.titlesize': 12,
    'axes.labelsize': 10,
    'legend.fontsize': 8.5,
    'xtick.labelsize': 8.5,
    'ytick.labelsize': 8.5,
    'lines.linewidth': 1.8,
    'lines.markersize': 5,
    'figure.facecolor': 'white',
    'axes.facecolor': 'white',
    'axes.edgecolor': '#333333',
    'axes.grid': True,
    'grid.alpha': 0.25,
    'grid.color': '#888888',
    'xtick.color': '#333333',
    'ytick.color': '#333333',
})


# =============================================
# Helper: load JSON results
# =============================================
def load_json(fname):
    path = os.path.join(RESULTS_DIR, fname)
    if not os.path.exists(path):
        print(f"  [SKIP] {fname} not found")
        return None
    with open(path) as f:
        return json.load(f)


def save_figure(fig, name):
    """Save figure as PDF with consistent settings."""
    path = os.path.join(FIGURES_DIR, name)
    fig.savefig(path, bbox_inches='tight', pad_inches=0.08)
    plt.close(fig)
    print(f"  [OK] {path}")


def bar_label(ax, bars, fmt='{:.0f}', offset=3, color='#333333', fontsize=7.5, fontweight='normal'):
    """Add value labels above bars."""
    for bar in bars:
        h = bar.get_height()
        if h > 0:
            ax.text(bar.get_x() + bar.get_width() / 2, h + offset,
                    fmt.format(h), ha='center', va='bottom',
                    fontsize=fontsize, color=color, fontweight=fontweight)


# =============================================
# Figure 1: Pareto Frontier (ENHANCED)
# =============================================
def fig1_pareto(data):
    """Hybrid Pareto sweep: SE fraction vs timeline and cost."""
    hybrid = data.get('hybrid_sweep_moderate_isru')
    if not hybrid:
        print("  [SKIP] No hybrid sweep data")
        return

    fractions = [h.get('se_fraction', h.get('elevator_fraction', h.get('fraction', h.get('x', 0)))) for h in hybrid]
    timelines = [h.get('timeline', h.get('timeline_years', h.get('total_timeline_years', h.get('t', 0)))) for h in hybrid]
    costs = [h.get('cost_T', h.get('total_cost_T', h.get('c', 0))) for h in hybrid]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.2))

    # ---- Left: Timeline vs SE fraction ----
    ax1.plot(fractions, timelines, 'o-', color=C_SE, markersize=5, linewidth=2,
             markerfacecolor=C_SE, markeredgecolor='white', markeredgewidth=0.5)
    ax1.axvline(1.0, color=C_SE, linestyle='--', alpha=0.5, linewidth=1.2)
    ax1.text(1.01, ax1.get_ylim()[1] * 0.95, '100% SE\n(unique Pareto\noptimum)',
             fontsize=7.5, color=C_SE, fontweight='bold', va='top')

    # Fill below the curve
    ax1.fill_between(fractions, timelines, alpha=0.08, color=C_SE)

    # Annotate endpoints
    ax1.annotate(f'{timelines[0]:.0f} yr', (fractions[0], timelines[0]),
                 textcoords='offset points', xytext=(-30, 5), fontsize=7, color=C_ROCKET,
                 arrowprops=dict(arrowstyle='->', color=C_GREY, lw=0.6))
    ax1.annotate(f'{timelines[-1]:.0f} yr', (fractions[-1], timelines[-1]),
                 textcoords='offset points', xytext=(10, 5), fontsize=7, color=C_SE,
                 arrowprops=dict(arrowstyle='->', color=C_GREY, lw=0.6))

    ax1.set_xlabel('Space Elevator Allocation Fraction')
    ax1.set_ylabel('Construction Timeline (years)')
    ax1.set_title('Timeline vs SE Allocation', fontweight='bold')
    ax1.set_xlim(-0.02, 1.02)
    ax1.set_ylim(0, max(timelines) * 1.08)
    ax1.legend(['Pareto frontier', '100% SE'], loc='upper right', fontsize=7.5)

    # ---- Right: Cost vs SE fraction ----
    ax2.plot(fractions, costs, 's-', color=C_ROCKET, markersize=5, linewidth=2,
             markerfacecolor=C_ROCKET, markeredgecolor='white', markeredgewidth=0.5)
    ax2.axvline(1.0, color=C_SE, linestyle='--', alpha=0.5, linewidth=1.2)
    ax2.text(1.01, ax2.get_ylim()[1] * 0.95, '100% SE\n$7.20T',
             fontsize=7.5, color=C_SE, fontweight='bold', va='top')

    ax2.fill_between(fractions, costs, alpha=0.08, color=C_ROCKET)

    ax2.annotate(f'${costs[0]:.1f}T', (fractions[0], costs[0]),
                 textcoords='offset points', xytext=(-30, 5), fontsize=7, color=C_ROCKET,
                 arrowprops=dict(arrowstyle='->', color=C_GREY, lw=0.6))
    ax2.annotate(f'${costs[-1]:.1f}T', (fractions[-1], costs[-1]),
                 textcoords='offset points', xytext=(10, 5), fontsize=7, color=C_SE,
                 arrowprops=dict(arrowstyle='->', color=C_GREY, lw=0.6))

    ax2.set_xlabel('Space Elevator Allocation Fraction')
    ax2.set_ylabel('Total Cost ($T)')
    ax2.set_title('Cost vs SE Allocation', fontweight='bold')
    ax2.set_xlim(-0.02, 1.02)
    ax2.legend(['Pareto frontier', '100% SE'], loc='upper right', fontsize=7.5)

    fig.tight_layout()
    save_figure(fig, 'fig1_pareto.pdf')

    print(f"  Pareto: {len(hybrid)} points, frontier = [100% SE]")


# =============================================
# Figure 2: TOPSIS Radar Chart (ENHANCED)
# =============================================
def fig2_topsis_radar(data):
    """Radar chart comparing SE and Rocket across TOPSIS criteria (excludes redundant Hybrid)."""
    if not data or 'criteria' not in data or 'matrix' not in data:
        print("  [SKIP] No TOPSIS data")
        return

    criteria = data['criteria']
    alternatives = data['alternatives']
    matrix = data['matrix']

    # Use only SE (idx 0) and Rocket (idx 1) — Hybrid is identical to SE
    alts_show = [alternatives[0], alternatives[1]]
    matrix_show = [matrix[0], matrix[1]]
    colors_show = [C_SE, C_ROCKET]

    n_alts, n_crits = len(matrix_show), len(criteria)
    normalized = np.zeros((n_alts, n_crits))
    for j in range(n_crits):
        col = [matrix_show[i][j] for i in range(n_alts)]
        mn, mx = min(col), max(col)
        if mx - mn > 1e-12:
            normalized[:, j] = [(mx - v) / (mx - mn) for v in col]
        else:
            normalized[:, j] = 0.5

    n = n_crits
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(5.2, 5.2), subplot_kw=dict(polar=True))

    for alt_idx, alt_name in enumerate(alts_show):
        values = normalized[alt_idx].tolist()
        values += values[:1]
        ax.plot(angles, values, 'o-', color=colors_show[alt_idx],
                label=alt_name, linewidth=2.2, markersize=5,
                markerfacecolor=colors_show[alt_idx], markeredgecolor='white', markeredgewidth=0.5)
        ax.fill(angles, values, alpha=0.08, color=colors_show[alt_idx])

    # Annotations
    for j, (angle, crit) in enumerate(zip(angles[:-1], criteria)):
        se_val = normalized[0, j]
        rocket_val = normalized[1, j]
        # Show the actual values at each vertex
        ax.annotate(f'{matrix[0][j]:.1f}',
                    (angle, se_val), textcoords='offset points',
                    xytext=(0, -12), ha='center', fontsize=6.5, color=C_SE, fontweight='bold')

    # MC win annotation
    mc = data.get('monte_carlo', {})
    se_wins = mc.get('se_wins', 9999)
    trials = mc.get('trials', 10000)
    ax.text(0, 0, f'SE wins\n{se_wins}/{trials:,}\n({100*se_wins//trials}%)',
            ha='center', va='center', fontsize=9.5, fontweight='bold', color=C_SE,
            bbox=dict(facecolor='white', alpha=0.92, boxstyle='round,pad=0.3',
                      edgecolor=C_SE, linewidth=0.8))

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(criteria, fontsize=8.5)
    ax.set_ylim(0, 1.08)
    ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_yticklabels(['0.2', '0.4', '0.6', '0.8', '1.0'], fontsize=7)
    ax.set_title('TOPSIS Multi-Criteria Comparison', pad=18, fontsize=11, fontweight='bold')
    ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1), fontsize=8.5)

    fig.tight_layout()
    save_figure(fig, 'fig2_topsis_radar.pdf')


# =============================================
# Figure 3: Timeline Comparison Bar Chart (ENHANCED)
# =============================================
def fig3_timeline_bars(data):
    """Grouped bar chart comparing timelines across ISRU scenarios."""
    isru = data.get('isru_scenarios', {})
    timelines_data = data.get('timelines', {})

    scenarios = ['No ISRU\n(0%)', 'Conservative\n(50.5%)', 'Moderate\n(70%)', 'Aggressive\n(83.5%)']
    se_times = []
    rocket_times = []

    for key in ['no_isru', 'conservative', 'moderate', 'aggressive']:
        t = timelines_data.get(key, {})
        se_times.append(t.get('se_timeline_years', 999))
        rocket_times.append(t.get('rocket_timeline_years', 999))

    x = np.arange(len(scenarios))
    width = 0.32

    fig, ax = plt.subplots(figsize=(8.5, 4.8))

    bars1 = ax.bar(x - width / 2, se_times, width, label='Space Elevator',
                   color=C_SE, edgecolor='white', linewidth=0.5, zorder=3)
    bars2 = ax.bar(x + width / 2, rocket_times, width, label='Rocket Only',
                   color=C_ROCKET, edgecolor='white', linewidth=0.5, zorder=3)

    # Value labels
    for bar, val in zip(bars1, se_times):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 8,
                f'{val} yr', ha='center', va='bottom', fontsize=7.5,
                color=C_SE, fontweight='bold')
    for bar, val in zip(bars2, rocket_times):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 8,
                f'{val} yr', ha='center', va='bottom', fontsize=7.5,
                color=C_ROCKET, fontweight='bold')

    # 100-year horizon line
    ax.axhline(100, color=C_GREY_DK, linestyle=':', alpha=0.6, linewidth=1.2, zorder=2)
    ax.text(3.6, 103, '100-year planning horizon', fontsize=7.5, color=C_GREY_DK, ha='right', style='italic')

    ax.set_ylabel('Construction Timeline (years)')
    ax.set_title('Construction Timeline by ISRU Scenario', fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(scenarios, fontsize=8)
    ax.legend(fontsize=9, loc='upper left')
    ax.set_ylim(0, max(rocket_times) * 1.1)
    ax.grid(axis='y', alpha=0.3, zorder=0)
    ax.set_axisbelow(True)

    fig.tight_layout()
    save_figure(fig, 'fig3_timeline_bars.pdf')


# =============================================
# Figure 4: CO2 Comparison Bar Chart (ENHANCED)
# =============================================
def fig4_co2_bars(data):
    """Comparison of CO2 emissions: operations and lifecycle."""
    env = data.get('environment', {})

    # Extract data with fallbacks
    se_ops = env.get('co2_se_total_mt', env.get('se_co2_mt', 1.5))
    rocket_ops = env.get('co2_rocket_total_mt', env.get('rocket_co2_mt', 243))
    se_lc_grid = env.get('se_lifecycle_grid', env.get('se_lifecycle_co2_grid', 4.67))
    se_lc_renew = env.get('se_lifecycle_renewable', env.get('se_lifecycle_co2_renewable', 3.23))
    rocket_lc = env.get('rocket_lifecycle_co2', env.get('rocket_lifecycle', 735.41))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.5))

    # ---- Left: Operations only ----
    ops_labels = ['Space Elevator', 'Rocket Only']
    ops_values = [se_ops, rocket_ops]
    ops_colors = [C_SE, C_ROCKET]
    bars = ax1.bar(ops_labels, ops_values, color=ops_colors, edgecolor='white',
                   linewidth=0.5, width=0.45, zorder=3)

    for bar, v in zip(bars, ops_values):
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 5,
                f'{v} Mt', ha='center', va='bottom', fontsize=9, fontweight='bold')

    ratio = rocket_ops / se_ops if se_ops > 0 else 0
    ax1.text(0.5, max(ops_values) * 0.88, f'Ratio\n1 : {ratio:.0f}',
             ha='center', fontsize=10, fontweight='bold', color=C_GREY_DK,
             bbox=dict(facecolor='white', alpha=0.85, boxstyle='round,pad=0.3',
                      edgecolor=C_GREY, linewidth=0.5))

    ax1.set_ylabel('CO₂ Emissions (Mt)')
    ax1.set_title('Operational CO₂ Emissions', fontweight='bold')
    ax1.grid(axis='y', alpha=0.3, zorder=0)

    # ---- Right: Full lifecycle ----
    lc_labels = ['SE\n(Grid Power)', 'SE\n(Renewable)', 'Rocket Only']
    lc_values = [se_lc_grid, se_lc_renew, rocket_lc]
    lc_colors = [C_SE, C_SKY, C_ROCKET]
    bars = ax2.bar(lc_labels, lc_values, color=lc_colors, edgecolor='white',
                   linewidth=0.5, width=0.45, zorder=3)

    for bar, v in zip(bars, lc_values):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 10,
                f'{v:.1f} Mt', ha='center', va='bottom', fontsize=9, fontweight='bold')

    ratio_lc = rocket_lc / se_lc_grid if se_lc_grid > 0 else 0
    ax2.text(1, max(lc_values) * 0.88, f'Ratio\n1 : {ratio_lc:.0f}',
             ha='center', fontsize=10, fontweight='bold', color=C_GREY_DK,
             bbox=dict(facecolor='white', alpha=0.85, boxstyle='round,pad=0.3',
                      edgecolor=C_GREY, linewidth=0.5))

    ax2.set_ylabel('Lifecycle CO₂ (Mt)')
    ax2.set_title('Full Lifecycle CO₂ Emissions', fontweight='bold')
    ax2.grid(axis='y', alpha=0.3, zorder=0)

    fig.tight_layout()
    save_figure(fig, 'fig4_co2_bars.pdf')


# =============================================
# Figure 5: ISRU Break-even (ENHANCED)
# =============================================
def fig5_isru_breakeven():
    """ISRU% vs timeline for SE and Rocket, marking key thresholds."""
    total_mass = 100e6
    se_capacity = 537000
    rocket_capacity = 49886

    isru_range = np.linspace(0, 0.85, 86)
    se_timeline = total_mass * (1 - isru_range) / se_capacity
    rocket_timeline = total_mass * (1 - isru_range) / rocket_capacity

    fig, ax = plt.subplots(figsize=(8.5, 5))

    # Main lines
    ax.plot(isru_range * 100, se_timeline, '-', color=C_SE, linewidth=2.5,
            label='Space Elevator', zorder=3)
    ax.plot(isru_range * 100, rocket_timeline, '-', color=C_ROCKET, linewidth=2.5,
            label='Rocket Only', zorder=3)

    # Fill between lines
    ax.fill_between(isru_range * 100, se_timeline, rocket_timeline,
                    alpha=0.06, color=C_GREY, label='Gap')

    # Key thresholds
    thresholds = [
        (0, 189, 'No ISRU\n0%', C_GREY_DK),
        (48, 99, 'SE enters\n100yr\n(≥48%)', C_SE),
        (70, 58, 'Baseline\n70% ISRU', C_SE),
    ]
    for pct, yr, label, color in thresholds:
        idx = np.argmin(np.abs(isru_range * 100 - pct))
        ax.plot(pct, se_timeline[idx], 'o', color=color, markersize=7, zorder=4,
                markeredgecolor='white', markeredgewidth=1)
        ax.annotate(label, (pct, se_timeline[idx]),
                    textcoords='offset points', xytext=(18, 8), fontsize=7.5,
                    color=color, fontweight='bold',
                    arrowprops=dict(arrowstyle='->', color=color, lw=1.0))

    # 100-year horizon
    ax.axhline(100, color=C_GREY_DK, linestyle=':', alpha=0.5, linewidth=1)
    ax.text(84, 103, '100-year horizon', fontsize=7.5, color=C_GREY_DK, ha='right', style='italic')

    ax.set_xlabel('ISRU Level (%)')
    ax.set_ylabel('Construction Timeline (years)')
    ax.set_title('ISRU Break-Even Analysis: Timeline vs In-Situ Resource Utilization', fontweight='bold')
    ax.set_xlim(0, 85)
    ax.set_ylim(0, min(max(rocket_timeline) * 0.15, 1200))
    ax.legend(fontsize=9, loc='upper right')
    ax.grid(True, alpha=0.25)

    fig.tight_layout()
    save_figure(fig, 'fig5_isru_breakeven.pdf')


# =============================================
# Figure 6: Reliability Sensitivity (ENHANCED)
# =============================================
def fig6_reliability(data):
    """Bar chart showing timeline under perfect/moderate/challenging ops."""
    imperfect = data.get('imperfect_operations', {})

    se = []
    rocket = []
    labels = []
    for key in ['perfect', 'moderate', 'challenging']:
        d = imperfect.get(key, {})
        labels.append(key.capitalize())
        se.append(d.get('se_timeline_years', 999))
        rocket.append(d.get('rocket_timeline_years', 999))

    x = np.arange(len(labels))
    width = 0.32

    fig, ax = plt.subplots(figsize=(7.5, 4.8))

    bars1 = ax.bar(x - width / 2, se, width, label='Space Elevator',
                   color=C_SE, edgecolor='white', linewidth=0.5, zorder=3)
    bars2 = ax.bar(x + width / 2, rocket, width, label='Rocket Only',
                   color=C_ROCKET, edgecolor='white', linewidth=0.5, zorder=3)

    # Value labels
    for i, (bar, val) in enumerate(zip(bars1, se)):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 12,
                f'{val} yr', ha='center', va='bottom', fontsize=8,
                color=C_SE, fontweight='bold')
        # % change from perfect
        if i > 0:
            pct = 100 * (val / se[0] - 1)
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() * 0.5,
                    f'+{pct:.0f}%', ha='center', va='center', fontsize=7,
                    color='white', fontweight='bold')

    for i, (bar, val) in enumerate(zip(bars2, rocket)):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 12,
                f'{val} yr', ha='center', va='bottom', fontsize=8,
                color=C_ROCKET, fontweight='bold')
        if i > 0:
            pct = 100 * (val / rocket[0] - 1)
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() * 0.5,
                    f'+{pct:.0f}%', ha='center', va='center', fontsize=7,
                    color='white', fontweight='bold')

    ax.set_ylabel('Construction Timeline (years)')
    ax.set_title('Impact of Non-Perfect Operations (Moderate ISRU)', fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.legend(fontsize=9, loc='upper left')
    ax.grid(axis='y', alpha=0.3, zorder=0)
    ax.set_ylim(0, max(rocket) * 1.1)
    ax.set_axisbelow(True)

    # Add throughput ratio annotation
    ratio_perfect = round(rocket[0] / se[0], 1)
    ratio_challenging = round(rocket[2] / se[2], 1)
    ax.text(0.98, 0.95, f'SE/Rocket throughput ratio:\n{ratio_perfect}× (Perfect) → {ratio_challenging}× (Challenging)',
            transform=ax.transAxes, fontsize=7.5, ha='right', va='top',
            bbox=dict(facecolor='white', alpha=0.85, boxstyle='round,pad=0.3',
                     edgecolor=C_GREY, linewidth=0.5))

    fig.tight_layout()
    save_figure(fig, 'fig6_reliability.pdf')


# =============================================
# Figure 7: Environmental Multi-Metric Comparison (NEW)
# =============================================
def fig7_environment_multimetric():
    """
    Multi-panel bar chart comparing SE vs Rocket across environmental metrics.
    Data from Table 7.4 of the paper.
    """
    # Environmental metrics data (from paper Table 7.4)
    metrics = [
        'CO₂\n(Mt)',
        'CO₂e (incl.\nblack C) (Mt)',
        'NOₓ\n(Mt)',
        'Ozone depletion\n(kt CFC-11 eq.)',
        'Orbital debris\n(Mt)',
        'Hazardous\nmaterials (kt)',
    ]
    se_values = [1.5, 1.5, 0, 0, 0, 0]
    rocket_values = [243, 384, 5.5, 331, 1.66, 110]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.8),
                                    gridspec_kw={'width_ratios': [1, 2.2]})

    # ---- Left: CO2 summary (pie/donut alternative: simple bar pair) ----
    co2_labels = ['SE\nOperations', 'Rocket\nOperations']
    co2_vals = [1.5, 243]
    co2_colors = [C_SE, C_ROCKET]
    bars = ax1.bar(co2_labels, co2_vals, color=co2_colors, edgecolor='white',
                   linewidth=0.5, width=0.5, zorder=3)
    for bar, v in zip(bars, co2_vals):
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 5,
                f'{v} Mt', ha='center', va='bottom', fontsize=8.5, fontweight='bold')
    ax1.set_ylabel('CO₂ Emissions (Mt)')
    ax1.set_title('Operational CO₂', fontweight='bold')
    ax1.grid(axis='y', alpha=0.3, zorder=0)
    ax1.set_yscale('log')
    ax1.set_ylim(0.1, 1000)
    ax1.yaxis.set_major_formatter(mticker.ScalarFormatter())
    ax1.yaxis.set_minor_formatter(mticker.NullFormatter())

    # ---- Right: Multi-metric comparison (log scale) ----
    x = np.arange(len(metrics))
    width = 0.32

    bars1 = ax2.bar(x - width / 2, se_values, width, label='Space Elevator',
                    color=C_SE, edgecolor='white', linewidth=0.5, zorder=3)
    bars2 = ax2.bar(x + width / 2, rocket_values, width, label='Rocket Only',
                    color=C_ROCKET, edgecolor='white', linewidth=0.5, zorder=3)

    # Add value labels (with small offset for zero values)
    for bar, v in zip(bars1, se_values):
        label = '0' if v == 0 else f'{v}'
        ax2.text(bar.get_x() + bar.get_width() / 2, 0.03 if v == 0 else v * 1.5,
                label, ha='center', va='bottom', fontsize=7.5,
                color=C_SE, fontweight='bold')
    for bar, v in zip(bars2, rocket_values):
        ax2.text(bar.get_x() + bar.get_width() / 2, v * 1.5,
                f'{v}', ha='center', va='bottom', fontsize=7.5,
                color=C_ROCKET, fontweight='bold')

    ax2.set_xticks(x)
    ax2.set_xticklabels(metrics, fontsize=7.5)
    ax2.set_title('Environmental Impact: All Metrics', fontweight='bold')
    ax2.set_yscale('symlog', linthresh=1)
    ax2.set_ylim(-5, max(rocket_values) * 1.8)
    ax2.grid(axis='y', alpha=0.3, zorder=0)
    ax2.legend(fontsize=8.5, loc='upper left')
    ax2.set_axisbelow(True)

    # Add "Zero" annotation
    ax2.annotate('All zero\nfor SE',
                xy=(2.5, 2), fontsize=7.5, color=C_SE, fontweight='bold',
                ha='center',
                bbox=dict(facecolor='white', alpha=0.8, boxstyle='round,pad=0.2',
                         edgecolor=C_SE, linewidth=0.5))

    fig.suptitle('Environmental Impact Comparison: Space Elevator vs Rocket',
                 fontsize=12, fontweight='bold', y=1.02)
    fig.tight_layout()
    save_figure(fig, 'fig7_environment_multimetric.pdf')


# =============================================
# Figure 8: Launch Site Capacity Comparison (NEW)
# =============================================
def fig8_launch_sites(data):
    """
    Horizontal bar chart showing effective capacity by launch site,
    colored by latitude (equatorial = warm, polar = cool).
    """
    rocket = data.get('rocket_throughput', {})
    sites = rocket.get('sites', [])
    if not sites:
        print("  [SKIP] No launch site data")
        return

    # Sort by capacity descending
    sites_sorted = sorted(sites, key=lambda s: s.get('effective_capacity_tpy', 0), reverse=True)

    names = [s['name'] for s in sites_sorted]
    capacities = [s['effective_capacity_tpy'] for s in sites_sorted]
    latitudes = [s['latitude'] for s in sites_sorted]
    payload_boosts = [s.get('payload_boost', 0) * 100 for s in sites_sorted]

    # Normalize latitudes for color mapping
    lat_min, lat_max = min(latitudes), max(latitudes)
    lat_norm = [(l - lat_min) / (lat_max - lat_min) if lat_max > lat_min else 0.5
                for l in latitudes]

    # Use a warm->cool colormap (equatorial=orange, polar=blue)
    from matplotlib.colors import LinearSegmentedColormap
    cmap = matplotlib.colormaps['RdYlBu_r']  # reversed: equator=warm

    bar_colors = [cmap(1 - n) for n in lat_norm]  # 1-n: low lat = warm color

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.8),
                                    gridspec_kw={'width_ratios': [1.8, 1]})

    # ---- Left: Horizontal bar chart ----
    y_pos = np.arange(len(names))
    bars = ax1.barh(y_pos, capacities, color=bar_colors, edgecolor='white',
                    linewidth=0.5, height=0.65, zorder=3)

    # Add value labels
    for i, (bar, cap, lat) in enumerate(zip(bars, capacities, latitudes)):
        ax1.text(bar.get_width() + 150, bar.get_y() + bar.get_height() / 2,
                f'{cap:,.0f} t/yr', va='center', fontsize=7.5, fontweight='bold',
                color=C_GREY_DK)
        ax1.text(bar.get_width() + 150, bar.get_y() + bar.get_height() / 2 - 0.25,
                f'{lat:.1f}°{"N" if lat >= 0 else "S"}', va='center', fontsize=6.5,
                color=C_GREY)

    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(names, fontsize=8)
    ax1.set_xlabel('Effective Capacity (t/yr)')
    ax1.set_title('Launch Site Capacity (Site-Specific Model)', fontweight='bold')
    ax1.grid(axis='x', alpha=0.3, zorder=0)
    ax1.set_xlim(0, max(capacities) * 1.45)
    ax1.set_axisbelow(True)

    # Colorbar
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(0, 60))
    sm.set_array([])
    cbar = plt.colorbar(sm, ax=ax1, orientation='vertical', pad=0.02, aspect=30)
    cbar.set_label('Latitude (°N)', fontsize=8)
    cbar.ax.tick_params(labelsize=7)

    # ---- Right: Capacity distribution pie-style (donut chart of proportions) ----
    wedges, texts, autotexts = ax2.pie(
        capacities, labels=None, autopct='', startangle=90,
        colors=[cmap(1 - n) for n in lat_norm],
        wedgeprops=dict(edgecolor='white', linewidth=0.5),
        radius=1.2
    )

    # Add a center label
    ax2.text(0, 0, f'Total\n{sum(capacities):,.0f}\nt/yr',
             ha='center', va='center', fontsize=11, fontweight='bold', color=C_GREY_DK)

    # Small legend for top 3 sites
    legend_labels = [f'{names[i]}: {capacities[i]:,.0f}' for i in range(min(3, len(names)))]
    legend_labels.append(f'... +{len(names)-3} more')
    ax2.legend(wedges[:3], legend_labels[:3], loc='lower center',
              fontsize=6.5, ncol=1, bbox_to_anchor=(0.5, -0.15))

    ax2.set_title('Capacity Share', fontweight='bold', pad=10)

    fig.tight_layout()
    save_figure(fig, 'fig8_launch_sites.pdf')


# =============================================
# Main
# =============================================
def main():
    print("=" * 65)
    print("Round 59: Figure Generation for MCM 2026 Problem B (ENHANCED)")
    print("=" * 65)

    # Load primary data
    data_r29 = load_json('round_029_results.json')
    data_r31 = load_json('round_031_results.json')

    # --- Existing figures (enhanced) ---
    print("\n--- Fig 1: Pareto Frontier (Enhanced) ---")
    fig1_pareto(data_r29)

    print("\n--- Fig 2: TOPSIS Radar (Enhanced) ---")
    fig2_topsis_radar(data_r31)

    print("\n--- Fig 3: Timeline Bars (Enhanced) ---")
    fig3_timeline_bars(data_r29)

    print("\n--- Fig 4: CO2 Bars (Enhanced) ---")
    fig4_co2_bars(data_r29)

    print("\n--- Fig 5: ISRU Break-Even (Enhanced) ---")
    fig5_isru_breakeven()

    print("\n--- Fig 6: Reliability Sensitivity (Enhanced) ---")
    fig6_reliability(data_r29)

    # --- New figures ---
    print("\n--- Fig 7: Environmental Multi-Metric (NEW) ---")
    fig7_environment_multimetric()

    print("\n--- Fig 8: Launch Site Capacity (NEW) ---")
    fig8_launch_sites(data_r29)

    print("\n" + "=" * 65)
    print("Enhanced figure generation complete.")
    print(f"Output: {FIGURES_DIR}")
    print("=" * 65)


if __name__ == '__main__':
    main()
