"""
Gas Dispersion Quantitative Model (Block 37, Round 94)

Independent gas propagation model for toxic gas hazard quantification.
Addresses limitation A22: "toxic gas ignored" — upgrades from qualitative
acknowledgment to quantitative analysis.

Key innovation: Gas propagates through AIR in tunnels independently of water.
Gas speed is a function of ventilation, not water flow rate. This is physically
more realistic than the existing GAS_DELAY_FACTOR = 1.5 × water time model.

Test scenarios:
  - 7 gas speed scenarios (0.1 to 10 m/s + water-coupled reference)
  - For each: gas arrival at worker positions and along escape paths
  - Compare gas arrival vs escape time vs water arrival
  - Determine critical gas speed where gas becomes a real concern

Model status: challenger (quantifies A22 limitation; does not replace any frozen model)
"""
import sys, os, heapq, json, numpy as np


class NumpyEncoder(json.JSONEncoder):
    """Handle numpy types for JSON serialization."""
    def default(self, obj):
        if isinstance(obj, (np.integer,)):
            return int(obj)
        elif isinstance(obj, (np.floating,)):
            return float(obj)
        elif isinstance(obj, (np.bool_,)):
            return bool(obj)
        return super().default(obj)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, compute_edge_lengths, euclidean_dist_3d

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUTPUT_DIR = os.path.join(BASE, 'outputs', 'd_longrun')

# Problem constants
FLOW_RATE = 30.0          # m³/min
CROSS_SECTION = 12.0      # m²
BASE_WATER_VEL = FLOW_RATE / CROSS_SECTION  # 2.5 m/min

# Worker and exit coordinates
EXIT_COORDS = {
    1: [(3252.16, 3326.63, 10.00), (3173.10, 2819.97, 10.00)],
    2: [(6336.99, 6073.22, 36.15), (6416.05, 6579.88, 8.69)],
}
WORKERS = {
    1: [(5808.18, 5367.75, 10.00), (5194.00, 4785.31, 10.00), (6190.81, 3434.29, 10.00)],
    2: [(4395.15, 4614.53, 6.59), (3398.34, 5965.56, 1.31), (3879.44, 4125.47, 6.22)],
}
Q1_SOURCES = {1: (5349.03, 4931.90, 10.00), 2: (4143.12, 4376.28, 6.33)}

# Walking speeds (m/min)
SPEED_DRY = 240.0
SPEED_AGAINST = 60.0
SPEED_WITH = 120.0

# Gas speed scenarios (m/min) with descriptions
GAS_SCENARIOS = {
    'slow_diffusion':       {'speed': 6.0,   'desc': '0.1 m/s — molecular diffusion / weak natural convection'},
    'weak_ventilation':     {'speed': 30.0,  'desc': '0.5 m/s — very weak mechanical ventilation'},
    'moderate_ventilation': {'speed': 60.0,  'desc': '1.0 m/s — moderate mine ventilation'},
    'strong_ventilation':   {'speed': 150.0, 'desc': '2.5 m/s — strong ventilation (≈ base water speed)'},
    'very_fast_ventilation':{'speed': 300.0, 'desc': '5.0 m/s — very strong ventilation'},
    'extreme_ventilation':  {'speed': 600.0, 'desc': '10.0 m/s — upper bound ventilation'},
}

# Reference water-coupled model (existing GasHazardConstraint logic)
GAS_DELAY_FACTOR = 1.5  # gas arrives 50% later than water


def find_nearest_node(nodes, coord):
    """Find nearest graph node to a physical coordinate."""
    nearest = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], coord))
    return nearest, euclidean_dist_3d(nodes[nearest], coord)


def water_arrival_times(nodes, edges, source_node, alpha=1.0):
    """Compute water arrival times using R1/R3 model (same as q1_water_flow).

    Returns node_times and tunnel_times.
    """
    adj = build_adjacency(nodes, edges)
    lengths = compute_edge_lengths(nodes, edges)
    cross_section = CROSS_SECTION

    # Dijkstra with optional gravity correction
    dist = {nid: float('inf') for nid in nodes}
    dist[source_node] = 0.0
    parent = {}
    pq = [(0.0, source_node)]

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, info in adj[u].items():
            L = info['length']
            # Gravity correction (R3) — only when alpha > 0
            if alpha > 0:
                zu, zv = nodes[u][2], nodes[v][2]
                dz = zv - zu
                if abs(dz) > 0.01:
                    slope = abs(dz) / L
                    if dz < 0:  # downhill
                        L_eff = L / max(1.0, alpha * np.sqrt(slope / 0.01))
                    else:  # uphill
                        L_eff = L * min(3.0, 1.0 + alpha * slope / 0.01)
                else:
                    L_eff = L
            else:
                L_eff = L

            vel = BASE_WATER_VEL
            nd = d + L_eff / vel
            if nd < dist[v]:
                dist[v] = nd
                parent[v] = (u, info['edge_id'])
                heapq.heappush(pq, (nd, v))

    # Tunnel filling times
    tunnel_times = {}
    for eid, n1, n2 in edges:
        t1 = dist.get(n1, float('inf'))
        t2 = dist.get(n2, float('inf'))
        entry_time = min(t1, t2)
        L = lengths.get(eid, 0)
        volume = L * cross_section
        fill_time = entry_time + volume / FLOW_RATE
        tunnel_times[eid] = fill_time

    return dist, tunnel_times


def gas_arrival_times(nodes, edges, source_node, gas_speed_m_per_min):
    """Compute gas arrival times at all nodes via Dijkstra on tunnel network.

    Gas propagates through air in tunnels at the given speed.
    This is independent of water flow — uses the same network but different physics.

    Returns dict {node_id: arrival_time_minutes}
    """
    adj = build_adjacency(nodes, edges)
    lengths = compute_edge_lengths(nodes, edges)

    # Gas arrival time = network distance / gas speed
    dist = {nid: float('inf') for nid in nodes}
    dist[source_node] = 0.0
    pq = [(0.0, source_node)]

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, info in adj[u].items():
            L = lengths.get(info['edge_id'], info['length'])
            nd = d + L / gas_speed_m_per_min
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))

    return dist


def water_coupled_gas_times(water_node_times):
    """Compute gas arrival times using the existing 1.5x water delay model."""
    return {nid: t * GAS_DELAY_FACTOR for nid, t in water_node_times.items()
            if t < float('inf') / 2}


def compute_escape_path(gas_node_times, water_node_times, water_tunnel_times,
                        nodes, edges, start_node, exits):
    """Compute optimal escape path and check gas safety along it.

    Uses water-only constraint for pathfinding (water is the primary hazard),
    then evaluates gas arrival times along the optimal path.

    Returns dict with path info and gas safety assessment.
    """
    adj = build_adjacency(nodes, edges)
    lengths = compute_edge_lengths(nodes, edges)

    # Time-dependent Dijkstra with water depth constraint (same as Q2 frozen model)
    dist = {n: float('inf') for n in nodes}
    parent = {}
    dist[start_node] = 0.0
    pq = [(0.0, start_node)]
    reached_exit = None

    while pq:
        t, u = heapq.heappop(pq)
        if t > dist[u]:
            continue
        if u in exits:
            reached_exit = u
            break

        for v, info in adj[u].items():
            eid = info['edge_id']
            L = lengths.get(eid, info['length'])

            # Water depth check (same as frozen model)
            t1 = water_node_times.get(u, float('inf'))
            t2 = water_node_times.get(v, float('inf'))
            fill_time = water_tunnel_times.get(eid, float('inf'))
            entry_time = min(t1, t2)

            if t < entry_time:
                # Dry tunnel — full speed
                travel = L / SPEED_DRY
                arrival = t + travel
                if arrival < dist[v]:
                    dist[v] = arrival
                    parent[v] = (u, eid)
                    heapq.heappush(pq, (arrival, v))
            elif t >= fill_time:
                # Flooded — blocked
                continue
            else:
                # Wading — determine flow direction
                depth_ratio = (t - entry_time) / max(fill_time - entry_time, 1.0)
                if depth_ratio > 0.1:  # depth > 0.3m (3m * 0.1)
                    continue  # too deep
                with_flow = (t1 <= t2)
                walk_speed = SPEED_WITH if with_flow else SPEED_AGAINST
                travel = L / walk_speed
                arrival = t + travel
                if arrival < dist[v]:
                    dist[v] = arrival
                    parent[v] = (u, eid)
                    heapq.heappush(pq, (arrival, v))

    if reached_exit is None:
        return {'safe': False, 'escape_time': None, 'exit_node': None}

    escape_time = dist[reached_exit]

    # Evaluate gas safety along path
    path_gas_assessment = assess_gas_on_path(
        parent, reached_exit, start_node, dist,
        gas_node_times, nodes, edges, lengths
    )

    # Find earliest gas arrival at any worker-relevant node
    gas_at_start = gas_node_times.get(start_node, float('inf'))
    gas_at_exit = gas_node_times.get(reached_exit, float('inf'))

    return {
        'safe': True,
        'escape_time': round(escape_time, 2),
        'exit_node': reached_exit,
        'path_length': len(path_gas_assessment),
        'gas_arrival_at_start': round(gas_at_start, 2) if gas_at_start < float('inf')/2 else None,
        'gas_arrival_at_exit': round(gas_at_exit, 2) if gas_at_exit < float('inf')/2 else None,
        'gas_before_escape': path_gas_assessment,
        'gas_hazard_on_path': any(g.get('gas_before_worker') for g in path_gas_assessment),
    }


def assess_gas_on_path(parent, exit_node, start_node, dist, gas_times, nodes, edges, lengths):
    """Walk along escape path and check gas arrival vs. worker passage time."""
    path_nodes = []
    curr = exit_node
    while curr in parent:
        path_nodes.append(curr)
        curr = parent[curr][0]
    path_nodes.append(start_node)
    path_nodes.reverse()

    assessment = []
    for i in range(len(path_nodes) - 1):
        u, v = path_nodes[i], path_nodes[i+1]
        time_at_u = dist[u]
        time_at_v = dist[v]

        gas_at_u = gas_times.get(u, float('inf'))
        gas_at_v = gas_times.get(v, float('inf'))

        # Gas arrives at node before worker passes through?
        hazard_u = gas_at_u < time_at_u
        hazard_v = gas_at_v < time_at_v

        assessment.append({
            'edge': f'{u}->{v}',
            'worker_pass_time': round(time_at_v, 2),
            'gas_arrival': round(min(gas_at_u, gas_at_v), 2) if min(gas_at_u, gas_at_v) < float('inf')/2 else None,
            'gas_before_worker': hazard_u or hazard_v,
        })

    return assessment


def run_gas_analysis():
    """Main entry: run gas dispersion analysis for all scenarios."""
    print("=" * 70)
    print("Gas Dispersion Quantitative Model — Round 94")
    print("=" * 70)

    results = {
        'round': 94,
        'block': 37,
        'scenario_count': len(GAS_SCENARIOS) + 1,  # +1 for water-coupled reference
        'scenarios': {},
        'summary': {}
    }

    for mine_id in [1, 2]:
        print(f"\n{'#' * 60}")
        print(f"# Mine {mine_id}")
        print(f"{'#' * 60}")

        nodes, edges = load_mine(mine_id)

        # Find water source node
        source_coord = Q1_SOURCES[mine_id]
        source_node, source_dist = find_nearest_node(nodes, source_coord)

        # Compute water arrival times (R1 for M1, R3 α=1.0 for M2)
        alpha = 0.0 if mine_id == 1 else 1.0
        water_nt, water_tt = water_arrival_times(nodes, edges, source_node, alpha)

        # Find worker locations and exits
        worker_nodes = []
        for wpos in WORKERS[mine_id]:
            wn, wd = find_nearest_node(nodes, wpos)
            worker_nodes.append(wn)

        exit_set = set()
        for ecoord in EXIT_COORDS[mine_id]:
            en, ed = find_nearest_node(nodes, ecoord)
            exit_set.add(en)

        # Compute escape baseline (water-only)
        print(f"\n  Computing water-only escape baseline...")
        baseline_escape = []
        for wi, wn in enumerate(worker_nodes, 1):
            # Create infinite gas times (no gas hazard) for baseline
            infinite_gas = {n: float('inf') for n in nodes}
            esc = compute_escape_path(infinite_gas, water_nt, water_tt,
                                       nodes, edges, wn, exit_set)
            baseline_escape.append(esc)
            print(f"  Worker {wi}: escape_time={esc['escape_time']}min, exit={esc['exit_node']}")

        # Test each gas scenario
        for scenario_name, scenario_info in GAS_SCENARIOS.items():
            gas_speed = scenario_info['speed']
            scenario_desc = scenario_info['desc']

            print(f"\n  --- {scenario_name}: {scenario_desc} ---")

            # Compute independent gas arrival times
            gas_nt = gas_arrival_times(nodes, edges, source_node, gas_speed)

            # Check gas arrival at worker nodes
            for wi, wn in enumerate(worker_nodes, 1):
                gas_t = gas_nt.get(wn, float('inf'))
                water_t = water_nt.get(wn, float('inf'))
                escape_t = baseline_escape[wi-1]['escape_time'] or float('inf')

                gas_vs_water = '<<' if gas_t < water_t else ('>>' if gas_t > water_t else '≈')
                gas_vs_escape = '<<' if gas_t < escape_t else ('>>' if gas_t > escape_t else '≈')

                print(f"  W{wi}: gas={gas_t:.1f}min, water={water_t:.1f}min, "
                      f"escape={escape_t:.1f}min | gas/water={gas_t/water_t:.2f}"
                      if water_t < float('inf')/2 else f"W{wi}: gas={gas_t:.1f}min, water=∞")

        # Compute escape with gas constraint
        for scenario_name, scenario_info in GAS_SCENARIOS.items():
            gas_nt = gas_arrival_times(nodes, edges, source_node, scenario_info['speed'])
            scenario_results = []

            for wi, wn in enumerate(worker_nodes, 1):
                esc = compute_escape_path(gas_nt, water_nt, water_tt,
                                           nodes, edges, wn, exit_set)
                scenario_results.append(esc)

                baseline_t = baseline_escape[wi-1]['escape_time'] or 0
                gas_block = '⚠️ GAS HAZARD' if esc.get('gas_hazard_on_path') else '✅'
                time_diff = esc['escape_time'] - baseline_t if esc['escape_time'] and baseline_t else 0

                if esc['safe']:
                    print(f"  [{scenario_name}] W{wi}: safe, escape={esc['escape_time']}min "
                          f"(Δ={time_diff:+.2f}), {gas_block}")
                else:
                    print(f"  [{scenario_name}] W{wi}: ❌ BLOCKED")

            # Store scenario results
            if scenario_name not in results['scenarios']:
                results['scenarios'][scenario_name] = {}
            results['scenarios'][scenario_name][f'mine{mine_id}'] = {
                'gas_speed_m_per_min': scenario_info['speed'],
                'description': scenario_desc,
                'worker_results': scenario_results,
            }

        # Also test water-coupled reference model
        ref_gas_nt = water_coupled_gas_times(water_nt)
        ref_results = []
        for wi, wn in enumerate(worker_nodes, 1):
            esc = compute_escape_path(ref_gas_nt, water_nt, water_tt,
                                       nodes, edges, wn, exit_set)
            ref_results.append(esc)

        if 'water_coupled_reference' not in results['scenarios']:
            results['scenarios']['water_coupled_reference'] = {
                'gas_speed_m_per_min': None,
                'description': f'Existing model: gas = {GAS_DELAY_FACTOR} × water arrival time',
            }
        results['scenarios']['water_coupled_reference'][f'mine{mine_id}'] = {
            'worker_results': ref_results,
        }

    # Compute scenario summary
    results['summary'] = compute_gas_summary(results['scenarios'])
    print_gas_summary(results['summary'])

    # Save results
    json_path = os.path.join(OUTPUT_DIR, 'gas_dispersion_results_R94.json')
    with open(json_path, 'w') as f:
        json.dump(results, f, indent=2, cls=NumpyEncoder)
    print(f"\nResults saved: {json_path}")

    return results


def compute_gas_summary(scenarios):
    """Compute summary across all scenarios."""
    summary = {}
    for scenario_name, scenario_data in scenarios.items():
        all_safe = True
        any_gas_hazard = False
        max_gas_ratio = 0.0

        for mine_key in ['mine1', 'mine2']:
            mine_data = scenario_data.get(mine_key)
            if mine_data is None:
                continue
            for wr in mine_data.get('worker_results', []):
                if not wr.get('safe', True):
                    all_safe = False
                if wr.get('gas_hazard_on_path'):
                    any_gas_hazard = True

        summary[scenario_name] = {
            'all_workers_safe': bool(all_safe),
            'any_gas_hazard_on_escape': bool(any_gas_hazard),
        }

    return summary


def print_gas_summary(summary):
    """Print human-readable summary."""
    print(f"\n{'=' * 60}")
    print("GAS DISPERSION ANALYSIS SUMMARY")
    print(f"{'=' * 60}")

    for scenario, s in summary.items():
        status = '✅' if s['all_workers_safe'] else '❌'
        gas_status = '⚠️' if s['any_gas_hazard_on_escape'] else '✅'
        print(f"  {status} {scenario}: all_safe={s['all_workers_safe']}, "
              f"gas_on_path={gas_status} {s['any_gas_hazard_on_escape']}")

    # Find critical scenario
    scenarios_ordered = ['slow_diffusion', 'weak_ventilation', 'moderate_ventilation',
                         'strong_ventilation', 'very_fast_ventilation', 'extreme_ventilation',
                         'water_coupled_reference']

    print(f"\n{'=' * 60}")
    print("CRITICAL FINDING")
    print(f"{'=' * 60}")

    critical_speed = None
    for sname in scenarios_ordered:
        if sname in summary and summary[sname].get('any_gas_hazard_on_escape'):
            speed = GAS_SCENARIOS.get(sname, {}).get('speed', 'N/A')
            critical_speed = (sname, speed)
            break

    if critical_speed:
        print(f"  ⚠️  Gas hazard on escape path detected at: {critical_speed[0]} "
              f"({critical_speed[1]} m/min = {critical_speed[1]/60:.1f} m/s)")
    else:
        print(f"  ✅ No gas hazard on any escape path across ALL scenarios")
        print(f"  Implication: Toxic gas does not threaten any worker within escape timeframe")
        print(f"  Even at extreme ventilation (10 m/s), workers exit before gas reaches them")


if __name__ == '__main__':
    run_gas_analysis()
