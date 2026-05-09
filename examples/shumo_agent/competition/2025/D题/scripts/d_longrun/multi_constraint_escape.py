"""
Multi-Constraint Evacuation Framework (Block 12, Round 31)

Extends the frozen Q2/Q4 escape model with a modular constraint framework.
Each edge can have multiple time-dependent constraints (water, gas, structural).

Gate test: verify that water-only constraint reproduces existing frozen results exactly.
Then demonstrate extensibility with theoretical secondary hazard constraints.

Model status: challenger (does NOT replace frozen Q2/Q4 champion)
"""
import sys, os, heapq, json, numpy as np, openpyxl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, euclidean_dist_3d, compute_edge_lengths

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'

# Problem constants
TUNNEL_HEIGHT = 3.0      # m
DEPTH_THRESHOLD = 0.3    # m (max safe wading depth)
FLOW_RATE = 30.0         # m³/min
CROSS_SECTION = 12.0     # m² (4m × 3m)
BASE_VELOCITY = FLOW_RATE / CROSS_SECTION  # 2.5 m/min

# Walking speeds (m/min) from problem statement
SPEED_DRY = 240.0        # 4 m/s
SPEED_AGAINST = 60.0     # 1 m/s, upstream
SPEED_WITH = 120.0       # 2 m/s, downstream

# Mine exits from problem statement
EXIT_COORDS = {
    1: [(3252.16, 3326.63, 10.00), (3173.10, 2819.97, 10.00)],
    2: [(6336.99, 6073.22, 36.15), (6416.05, 6579.88, 8.69)],
}

WORKERS = {
    1: [(5808.18, 5367.75, 10.00), (5194.00, 4785.31, 10.00), (6190.81, 3434.29, 10.00)],
    2: [(4395.15, 4614.53, 6.59), (3398.34, 5965.56, 1.31), (3879.44, 4125.47, 6.22)],
}

Q1_SOURCES = {1: (5349.03, 4931.90, 10.00), 2: (4143.12, 4376.28, 6.33)}


# ============================================================
# Constraint Interface
# ============================================================

class EdgeConstraint:
    """Base class for time-dependent edge constraints.

    Each constraint evaluates whether an edge is traversable at a given time
    and what speed multiplier should apply.
    """
    def evaluate(self, edge_id, u, v, time_at_u, edge_length, nodes, water_node_times, water_tunnel_times):
        """Return (blocked: bool, speed_multiplier: float, reason: str)."""
        raise NotImplementedError


class WaterDepthConstraint(EdgeConstraint):
    """Water depth-based constraint matching the frozen Q2/Q4 model.

    - No water → dry speed (240 m/min)
    - Depth <= 0.3m → wading speed (60 or 120 m/min depending on flow direction)
    - Depth > 0.3m → blocked
    """
    def evaluate(self, edge_id, u, v, time_at_u, edge_length, nodes, water_node_times, water_tunnel_times):
        t1 = water_node_times.get(u, float('inf'))
        t2 = water_node_times.get(v, float('inf'))
        fill_time = water_tunnel_times.get(edge_id, float('inf'))
        entry_time = min(t1, t2)

        # Water depth at entry time
        if time_at_u < entry_time:
            depth = 0.0
        elif time_at_u >= fill_time:
            depth = TUNNEL_HEIGHT
        else:
            duration = fill_time - entry_time if fill_time > entry_time else 1.0
            depth = TUNNEL_HEIGHT * (time_at_u - entry_time) / duration

        if depth <= 0.0:
            return False, 1.0, 'dry'
        elif depth <= DEPTH_THRESHOLD:
            # Determine flow direction for speed
            if t1 <= t2:
                with_flow = True   # u->v with flow
            else:
                with_flow = False  # u->v against flow
            speed_mult = (SPEED_WITH if with_flow else SPEED_AGAINST) / SPEED_DRY
            return False, speed_mult, f'wading_{"with" if with_flow else "against"}'
        else:
            return True, 0.0, 'flooded'


class GasHazardConstraint(EdgeConstraint):
    """Theoretical toxic gas propagation.

    Assumption: toxic gases (CO, H2S, CH4) from water inrush propagate
    through the ventilation network at a rate proportional to water flow
    but with a time delay (gas moves slower than water in rock fractures).

    Gas arrival_time = water_arrival_time * GAS_DELAY_FACTOR
    After gas arrives, the tunnel is blocked (respiratory hazard).
    """
    GAS_DELAY_FACTOR = 1.5  # gas arrives 50% later than water (theoretical)
    GAS_BLOCK_DURATION = float('inf')  # once gas arrives, stays hazardous

    def evaluate(self, edge_id, u, v, time_at_u, edge_length, nodes, water_node_times, water_tunnel_times):
        t1 = water_node_times.get(u, float('inf'))
        t2 = water_node_times.get(v, float('inf'))
        water_entry = min(t1, t2)

        if water_entry >= float('inf') / 2:
            return False, 1.0, 'no_gas_water_unreached'

        gas_arrival = water_entry * self.GAS_DELAY_FACTOR
        if time_at_u >= gas_arrival:
            return True, 0.0, f'gas_hazard_arrived_{gas_arrival:.1f}min'

        return False, 1.0, f'gas_not_yet_arrived_{gas_arrival:.1f}min'


class StructuralHazardConstraint(EdgeConstraint):
    """Theoretical structural collapse/damage zones.

    Assumption: tunnel sections with steep gradients or near the water source
    are at risk of structural failure after water exposure.

    Hazard trigger: water exposure + steep slope → delayed structural failure.
    After failure, the tunnel is blocked.
    """
    MIN_SLOPE_FOR_RISK = 0.05   # 5% slope triggers structural risk
    STRUCTURAL_DELAY_FACTOR = 2.0  # collapse occurs 2x water arrival time
    MAX_STRUCTURAL_RISK_DIST = 500.0  # meters from water source

    def evaluate(self, edge_id, u, v, time_at_u, edge_length, nodes, water_node_times, water_tunnel_times):
        t1 = water_node_times.get(u, float('inf'))
        t2 = water_node_times.get(v, float('inf'))
        water_entry = min(t1, t2)

        if water_entry >= float('inf') / 2:
            return False, 1.0, 'no_water_no_risk'

        # Check slope
        zu, zv = nodes[u][2], nodes[v][2]
        slope = abs(zv - zu) / edge_length if edge_length > 0 else 0

        if slope < self.MIN_SLOPE_FOR_RISK:
            return False, 1.0, 'gentle_slope_no_risk'

        collapse_time = water_entry * self.STRUCTURAL_DELAY_FACTOR
        if time_at_u >= collapse_time:
            return True, 0.0, f'structural_collapse_{collapse_time:.1f}min'

        return False, 1.0, f'structural_risk_{collapse_time:.1f}min'


class CombinedConstraint(EdgeConstraint):
    """Combines multiple constraints: any blocked → blocked; use min speed multiplier."""
    def __init__(self, constraints):
        self.constraints = constraints

    def evaluate(self, edge_id, u, v, time_at_u, edge_length, nodes, water_node_times, water_tunnel_times):
        reasons = []
        speed_mult = 1.0
        for c in self.constraints:
            blocked, mult, reason = c.evaluate(edge_id, u, v, time_at_u, edge_length,
                                                nodes, water_node_times, water_tunnel_times)
            if blocked:
                return True, 0.0, f'blocked_by_{reason}'
            speed_mult = min(speed_mult, mult)
            reasons.append(reason)
        return False, speed_mult, '+'.join(reasons)


# ============================================================
# Multi-Constraint Escape Router
# ============================================================

def find_nearest_node(nodes, coord):
    nearest = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], coord))
    dist = euclidean_dist_3d(nodes[nearest], coord)
    return nearest, dist


def find_exits_by_coords(nodes, exit_coords_list):
    exits = set()
    for coord in exit_coords_list:
        nid, _ = find_nearest_node(nodes, coord)
        exits.add(nid)
    return exits


def multi_constraint_escape(nodes, edges, water_node_times, water_tunnel_times,
                            exits, constraint, start_node, verbose=False):
    """Time-dependent Dijkstra with arbitrary edge constraints.

    Args:
        constraint: EdgeConstraint instance

    Returns:
        (dist, parent, exit_node) or (None, None, None)
    """
    adj = build_adjacency(nodes, edges)
    lengths = compute_edge_lengths(nodes, edges)

    dist = {n: float('inf') for n in nodes}
    parent = {}
    dist[start_node] = 0.0
    pq = [(0.0, start_node)]

    while pq:
        t, u = heapq.heappop(pq)
        if t > dist[u]:
            continue
        if u in exits:
            return dist, parent, u

        for v, info in adj[u].items():
            eid = info['edge_id']
            L = lengths.get(eid, info['length'])

            # Evaluate constraint
            blocked, speed_mult, reason = constraint.evaluate(
                eid, u, v, t, L, nodes, water_node_times, water_tunnel_times
            )
            if blocked:
                if verbose:
                    print(f"    BLOCKED: edge {eid} ({u}->{v}) at t={t:.2f}: {reason}")
                continue

            travel_time = L / (SPEED_DRY * speed_mult)
            arrival = t + travel_time
            total_time = arrival  # includes walk from start

            if total_time < dist[v]:
                dist[v] = total_time
                parent[v] = (u, eid)
                heapq.heappush(pq, (total_time, v))

    return None, None, None


def reconstruct_path(dist, parent, exit_node, start_node):
    """Reconstruct path from Dijkstra result."""
    if dist is None:
        return None
    path = []
    curr = exit_node
    best_time = dist[exit_node]
    while curr in parent:
        prev, eid = parent[curr]
        path.append((curr, best_time, eid))
        best_time = dist[prev]
        curr = prev
    path.append((curr, dist[curr], None))
    path.reverse()
    return path


# ============================================================
# Run and Compare
# ============================================================

def load_water_times(mine_id):
    """Load water node/tunnel times from pipeline-output xlsx."""
    node_path = os.path.join(OUTPUT_DIR, f'q1_result1-{mine_id}_output.xlsx')
    if not os.path.exists(node_path):
        return None, None

    wb = openpyxl.load_workbook(node_path, data_only=True)
    ws = wb['端点水流到达时刻']
    node_times = {}
    for row in ws.iter_rows(min_row=3, values_only=True):
        if row[0] and row[1] is not None:
            node_times[row[0]] = float(row[1])

    ws2 = wb['巷道水流充满时刻']
    tunnel_times = {}
    for row in ws2.iter_rows(min_row=2, values_only=True):
        if row[0] and row[1] is not None:
            tunnel_times[row[0]] = float(row[1])
    wb.close()
    return node_times, tunnel_times


def load_expected_escape_results(mine_id, question='q2'):
    """Load baseline escape results from pipeline JSON."""
    json_path = os.path.join(OUTPUT_DIR, 'pipeline_results_alpha1.00.json')
    if not os.path.exists(json_path):
        return None
    with open(json_path) as f:
        data = json.load(f)
    key = f'mine{mine_id}_{question}'
    return data.get(key, None)


def run_constraint_comparison(mine_id, constraint, constraint_name, question='q2'):
    """Run escape routing with given constraint and compare to baseline."""
    nodes, edges = load_mine(mine_id)
    water_nt, water_tt = load_water_times(mine_id)
    if water_nt is None:
        print(f"  SKIP: No water time data for Mine {mine_id}")
        return None

    exits = find_exits_by_coords(nodes, EXIT_COORDS[mine_id])
    expected = load_expected_escape_results(mine_id, question)

    results = []
    for wi, wpos in enumerate(WORKERS[mine_id], 1):
        nearest, dist_to_graph = find_nearest_node(nodes, wpos)

        dist, parent, exit_node = multi_constraint_escape(
            nodes, edges, water_nt, water_tt, exits, constraint, nearest
        )

        if dist:
            path = reconstruct_path(dist, parent, exit_node, nearest)
            escape_time = dist[exit_node]
            results.append({
                'worker': wi,
                'position': wpos,
                'nearest_node': nearest,
                'exit_node': exit_node,
                'escape_time': round(escape_time, 2),
                'path_length': len(path),
                'safe': True,
            })
        else:
            results.append({
                'worker': wi,
                'position': wpos,
                'nearest_node': nearest,
                'exit_node': None,
                'escape_time': None,
                'path_length': 0,
                'safe': False,
            })

        # Compare with expected
        if expected and wi <= len(expected):
            exp = expected[wi - 1]
            match = (
                exp['safe'] == results[-1]['safe'] and
                abs(exp['escape_time'] - (results[-1]['escape_time'] or 0)) < 0.02 and
                exp['exit_node'] == results[-1]['exit_node']
            )
            results[-1]['matches_baseline'] = match
            results[-1]['expected_time'] = exp['escape_time']
            results[-1]['expected_exit'] = exp['exit_node']
        else:
            results[-1]['matches_baseline'] = None

    return results


def print_comparison(mine_id, constraint_name, results):
    """Print comparison results."""
    print(f"\n  --- {constraint_name} | Mine {mine_id} ---")
    if results is None:
        print("  No results (data missing)")
        return

    all_match = True
    for r in results:
        status = '✅' if r['safe'] else '❌'
        match_str = ''
        if r['matches_baseline'] is True:
            match_str = ' ✓ matches baseline'
        elif r['matches_baseline'] is False:
            match_str = f' ✗ MISMATCH (expected {r.get("expected_time")}min, exit {r.get("expected_exit")})'
            all_match = False
        elif r['matches_baseline'] is None:
            match_str = ' ? no baseline'
        print(f"  {status} Worker {r['worker']}: exit={r['exit_node']}, "
              f"time={r['escape_time']:.2f}min, path_len={r['path_length']}{match_str}")

    if all_match and results and results[0]['matches_baseline'] is not None:
        print(f"  ✅ ALL WORKERS MATCH BASELINE — constraint passed gate test")
    elif not all_match:
        print(f"  ⚠️  SOME WORKERS DIFFER FROM BASELINE")


def run_round31():
    """Main entry for Round 31 modeling block."""
    print("=" * 60)
    print("Round 31: Multi-Constraint Evacuation Framework")
    print("=" * 60)

    summary = {'round': 31, 'constraint_comparisons': {}}

    # Define constraint scenarios
    water_only = WaterDepthConstraint()
    gas_hazard = GasHazardConstraint()
    structural_hazard = StructuralHazardConstraint()
    full_constraint = CombinedConstraint([water_only, gas_hazard, structural_hazard])

    scenarios = [
        ('water_only', water_only),
        ('water_gas', CombinedConstraint([water_only, gas_hazard])),
        ('water_structural', CombinedConstraint([water_only, structural_hazard])),
        ('full_constraint', full_constraint),
    ]

    # Run each scenario for both mines (Q2 = single source)
    for name, constraint in scenarios:
        summary['constraint_comparisons'][name] = {'mine1': None, 'mine2': None}

    for name, constraint in scenarios:
        print(f"\n{'#'*50}")
        print(f"# Scenario: {name}")
        print(f"{'#'*50}")
        for mid in [1, 2]:
            results = run_constraint_comparison(mid, constraint, name, 'q2')
            summary['constraint_comparisons'][name][f'mine{mid}'] = results
            print_comparison(mid, name, results)

    # Gate test: water-only must match baseline for all workers
    print(f"\n{'='*60}")
    print("GATE TEST: Water-only constraint reproduces frozen Q2/Q4 results?")
    print(f"{'='*60}")
    gate_passed = True
    for mid in [1, 2]:
        wo = summary['constraint_comparisons']['water_only'][f'mine{mid}']
        if wo is None:
            print(f"  Mine {mid}: SKIP (no data)")
            continue
        for r in wo:
            if r['matches_baseline'] is False:
                gate_passed = False
                print(f"  ❌ Mine {mid} Worker {r['worker']}: MISMATCH")
            elif r['matches_baseline'] is True:
                print(f"  ✅ Mine {mid} Worker {r['worker']}: matches baseline")

    summary['gate_test_passed'] = gate_passed
    if gate_passed:
        print(f"\n✅ GATE TEST PASSED: Multi-constraint framework reproduces frozen results")
    else:
        print(f"\n❌ GATE TEST FAILED: Framework does not match frozen results")

    # Print extensibility summary
    print(f"\n{'='*60}")
    print("EXTENSIBILITY: Effect of additional constraints on escape")
    print(f"{'='*60}")

    for name in ['water_gas', 'water_structural', 'full_constraint']:
        print(f"\n  Scenario: {name}")
        for mid in [1, 2]:
            results = summary['constraint_comparisons'][name][f'mine{mid}']
            if not results:
                continue
            baseline_wo = summary['constraint_comparisons']['water_only'][f'mine{mid}']
            changed = 0
            for r, wo in zip(results, baseline_wo):
                if r['safe'] != wo['safe'] or abs((r['escape_time'] or 0) - (wo['escape_time'] or 0)) > 0.1:
                    changed += 1
                    print(f"  💥 M{mid} W{r['worker']}: {wo['escape_time']:.2f}min → {r['escape_time']}min"
                          f"{' (BLOCKED!)' if not r['safe'] else ''}")
            if changed == 0:
                print(f"  Mine {mid}: All workers unaffected — hazard constraints arrive after escape")

    # Save summary
    # Remove constraint objects before serialization
    summary_serializable = {
        'round': 31,
        'gate_test_passed': gate_passed,
        'scenarios_tested': [s[0] for s in scenarios],
        'results_by_scenario': {},
    }
    for name, _ in scenarios:
        summary_serializable['results_by_scenario'][name] = {}
        for mid in [1, 2]:
            results = summary['constraint_comparisons'][name][f'mine{mid}']
            if results:
                summary_serializable['results_by_scenario'][name][f'mine{mid}'] = results

    json_path = os.path.join(OUTPUT_DIR, 'multi_constraint_results_round31.json')
    with open(json_path, 'w') as f:
        json.dump(summary_serializable, f, indent=2)
    print(f"\nResults saved: {json_path}")

    return summary


if __name__ == '__main__':
    run_round31()
