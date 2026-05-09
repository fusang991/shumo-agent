"""
Boundary Condition Mapping (Block 12, Round 32)

Systematically explore when the "all workers safe" conclusion breaks down:
1. Critical Q: at what water inflow rate does escape become impossible?
2. Worker vulnerability ranking: which worker has the thinnest safety margin?
3. Critical water proximity: how close can the source be before escape fails?

Model status: verification/sensitivity — does NOT change any frozen model.
"""
import sys, os, heapq, json, numpy as np, openpyxl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, euclidean_dist_3d, compute_edge_lengths

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'

# Problem constants
TUNNEL_HEIGHT = 3.0
DEPTH_THRESHOLD = 0.3
CROSS_SECTION = 12.0
BASE_Q = 30.0  # m³/min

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


def compute_water_times_for_q(nodes, edges, source_coord, flow_rate):
    """Compute R1 (no gravity) water arrival times for a given flow rate."""
    source_node, source_dist = find_nearest_node(nodes, source_coord)
    vel = flow_rate / CROSS_SECTION
    initial_time = source_dist / vel if vel > 0 else 0

    # R1 Dijkstra propagation
    adj = build_adjacency(nodes, edges)
    lengths = compute_edge_lengths(nodes, edges)

    node_times = {n: float('inf') for n in nodes}
    node_times[source_node] = 0.0
    pq = [(0.0, source_node)]

    while pq:
        t, u = heapq.heappop(pq)
        if t > node_times[u]:
            continue
        for v, info in adj[u].items():
            travel = info['length'] / vel if vel > 0 else float('inf')
            arrival = t + travel
            if arrival < node_times[v]:
                node_times[v] = arrival
                heapq.heappush(pq, (arrival, v))

    tunnel_times = {}
    for eid, n1, n2 in edges:
        t1 = node_times.get(n1, float('inf'))
        t2 = node_times.get(n2, float('inf'))
        entry = min(t1, t2)
        if entry < float('inf'):
            fill = entry + TUNNEL_HEIGHT * CROSS_SECTION / flow_rate if flow_rate > 0 else float('inf')
            tunnel_times[eid] = fill + initial_time

    offset_nt = {n: round(t + initial_time, 2) for n, t in node_times.items() if t < float('inf')}
    offset_tt = {e: round(t, 2) for e, t in tunnel_times.items()}
    return offset_nt, offset_tt


def escape_is_possible(nodes, edges, water_nt, water_tt, exits, worker_pos):
    """Time-dependent Dijkstra with water constraint. Returns (safe, escape_time, exit_node, path_len)."""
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
            # Reconstruct path
            path = []
            curr = u
            bt = dist[u]
            while curr in parent:
                prev, eid = parent[curr]
                path.append((curr, bt, eid))
                bt = dist[prev]
                curr = prev
            path.append((curr, dist[curr], None))
            path.reverse()
            return True, dist[u], u, len(path)

        for v, info in adj[u].items():
            eid = info['edge_id']
            L = lengths.get(eid, info['length'])

            t1 = water_nt.get(u, float('inf'))
            t2 = water_nt.get(v, float('inf'))
            fill_time = water_tt.get(eid, float('inf'))
            entry_time = min(t1, t2)

            if t < entry_time:
                depth = 0.0
            elif t >= fill_time:
                depth = TUNNEL_HEIGHT
            else:
                duration = fill_time - entry_time if fill_time > entry_time else 1.0
                depth = TUNNEL_HEIGHT * (t - entry_time) / duration

            if depth <= 0.0:
                speed = SPEED_DRY
            elif depth <= DEPTH_THRESHOLD:
                with_flow = t1 <= t2
                speed = SPEED_WITH if with_flow else SPEED_AGAINST
            else:
                continue

            # Mid-traversal depth check
            travel = L / speed
            mid_t = t + travel / 2
            if mid_t >= fill_time if fill_time < float('inf') else False:
                continue
            if entry_time < mid_t < fill_time:
                mid_depth = TUNNEL_HEIGHT * (mid_t - entry_time) / (fill_time - entry_time) if fill_time > entry_time else TUNNEL_HEIGHT
                if mid_depth > DEPTH_THRESHOLD:
                    continue

            arrival = t + travel
            if arrival < dist[v]:
                dist[v] = arrival
                parent[v] = (u, eid)
                heapq.heappush(pq, (arrival, v))

    return False, None, None, 0


def run_critical_q_sweep():
    """Sweep Q from 30 to find where escape becomes impossible."""
    print("=" * 60)
    print("Critical Q Sweep: At what flow rate does escape fail?")
    print("=" * 60)

    Q_values = [30, 60, 120, 240, 480, 960, 1920, 3840, 7680, 15360]
    # Add focused sampling near expected failure point
    Q_values.extend([360, 720, 1440, 2880, 5760, 11520])
    Q_values = sorted(set(Q_values))

    results = {}
    for mid in [1, 2]:
        print(f"\n--- Mine {mid} ---")
        nodes, edges = load_mine(mid)
        exits = find_exits_by_coords(nodes, EXIT_COORDS[mid])

        mine_results = {}
        for Q in Q_values:
            water_nt, water_tt = compute_water_times_for_q(nodes, edges, Q1_SOURCES[mid], Q)
            if not water_nt:
                continue

            worker_results = []
            for wi, wpos in enumerate(WORKERS[mid], 1):
                safe, escape_time, exit_node, path_len = escape_is_possible(
                    nodes, edges, water_nt, water_tt, exits, wpos
                )
                worker_results.append({
                    'worker': wi,
                    'safe': safe,
                    'escape_time': round(escape_time, 2) if escape_time else None,
                    'exit_node': exit_node,
                    'path_length': path_len,
                })

            n_safe = sum(1 for w in worker_results if w['safe'])
            mine_results[Q] = {
                'flow_rate': Q,
                'workers_safe': n_safe,
                'workers_total': len(worker_results),
                'all_safe': n_safe == len(worker_results),
                'max_water_time': max(water_nt.values()) if water_nt else 0,
                'min_water_time': min(water_nt.values()) if water_nt else 0,
                'worker_details': worker_results,
            }

            status = '✅ ALL SAFE' if n_safe == len(worker_results) else f'⚠️  {n_safe}/{len(worker_results)} SAFE'
            max_t = max(water_nt.values()) if water_nt else 0
            print(f"  Q={Q:6d} m³/min: {status} (water_max={max_t:.0f}min)")

        results[f'mine{mid}'] = mine_results

    return results


def find_critical_q_adaptive(mid, initial_range=(30, 20000), precision=5):
    """Binary search to find the exact Q where escape first fails for any worker."""
    print(f"\n{'='*60}")
    print(f"Adaptive Critical Q Search: Mine {mid}")
    print(f"{'='*60}")

    nodes, edges = load_mine(mid)
    exits = find_exits_by_coords(nodes, EXIT_COORDS[mid])

    lo, hi = initial_range
    # First find upper bound where escape fails
    while True:
        water_nt, water_tt = compute_water_times_for_q(nodes, edges, Q1_SOURCES[mid], hi)
        all_safe = True
        for wpos in WORKERS[mid]:
            safe, _, _, _ = escape_is_possible(nodes, edges, water_nt, water_tt, exits, wpos)
            if not safe:
                all_safe = False
                break
        if not all_safe:
            break
        hi *= 2
        if hi > 1000000:
            print(f"  Escape always possible up to Q={hi}")
            return None

    # Binary search for critical threshold
    for iteration in range(precision):
        mid_q = (lo + hi) / 2
        water_nt, water_tt = compute_water_times_for_q(nodes, edges, Q1_SOURCES[mid], mid_q)
        all_safe = True
        for wpos in WORKERS[mid]:
            safe, _, _, _ = escape_is_possible(nodes, edges, water_nt, water_tt, exits, wpos)
            if not safe:
                all_safe = False
                break
        if all_safe:
            lo = mid_q
        else:
            hi = mid_q
        print(f"  Iter {iteration+1}: Q={mid_q:.1f}, all_safe={all_safe}, range=[{lo:.1f}, {hi:.1f}]")

    critical_q = (lo + hi) / 2
    print(f"\n  Critical Q ≈ {critical_q:.1f} m³/min (at this Q, first worker fails)")
    print(f"  vs problem Q = 30 m³/min")
    print(f"  Safety factor = {critical_q / 30:.0f}x")

    return round(critical_q, 1)


def compute_worker_vulnerability():
    """Rank workers by their safety margin against water arrival."""
    print(f"\n{'='*60}")
    print("Worker Vulnerability Ranking")
    print(f"{'='*60}")

    results = {}
    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        exits = find_exits_by_coords(nodes, EXIT_COORDS[mid])
        water_nt, water_tt = compute_water_times_for_q(nodes, edges, Q1_SOURCES[mid], BASE_Q)

        worker_data = []
        for wi, wpos in enumerate(WORKERS[mid], 1):
            safe, escape_time, exit_node, path_len = escape_is_possible(
                nodes, edges, water_nt, water_tt, exits, wpos
            )
            start_node, _ = find_nearest_node(nodes, wpos)

            # Find the earliest water arrival along the escape path
            adj = build_adjacency(nodes, edges)
            lengths = compute_edge_lengths(nodes, edges)

            # Reconstruct path
            dist = {n: float('inf') for n in nodes}
            parent = {}
            dist[start_node] = 0.0
            pq = [(0.0, start_node)]

            while pq:
                t, u = heapq.heappop(pq)
                if t > dist[u]: continue
                if u in exits:
                    break
                for v, info in adj[u].items():
                    eid = info['edge_id']
                    L = lengths.get(eid, info['length'])
                    t1 = water_nt.get(u, float('inf'))
                    t2 = water_nt.get(v, float('inf'))
                    fill = water_tt.get(eid, float('inf'))
                    entry = min(t1, t2)

                    if t < entry:
                        depth = 0.0
                    elif t >= fill:
                        depth = TUNNEL_HEIGHT
                    else:
                        depth = TUNNEL_HEIGHT * (t - entry) / (fill - entry) if fill > entry else TUNNEL_HEIGHT

                    if depth <= 0.0:
                        speed = SPEED_DRY
                    elif depth <= DEPTH_THRESHOLD:
                        speed = SPEED_WITH if t1 <= t2 else SPEED_AGAINST
                    else:
                        continue
                    arrival = t + L / speed
                    if arrival < dist[v]:
                        dist[v] = arrival
                        parent[v] = (u, eid)
                        heapq.heappush(pq, (arrival, v))

            if not safe or exit_node not in dist:
                worker_data.append({
                    'worker': wi,
                    'escape_time': None,
                    'safe': False,
                    'min_water_on_path': None,
                    'safety_margin_min': None,
                    'safety_margin_ratio': None,
                })
                print(f"  M{mid} W{wi}: NO SAFE PATH (Q=30)")
                continue

            # Walk the path to find earliest water
            path = []
            curr = exit_node
            bt = dist[exit_node]
            while curr in parent:
                prev, eid = parent[curr]
                path.append(curr)
                bt = dist[prev]
                curr = prev
            path.append(curr)
            path.reverse()

            min_water_on_path = float('inf')
            for i in range(len(path) - 1):
                u, v = path[i], path[i+1]
                tw = min(water_nt.get(u, float('inf')), water_nt.get(v, float('inf')))
                min_water_on_path = min(min_water_on_path, tw)

            safety_margin = min_water_on_path - escape_time
            safety_ratio = min_water_on_path / escape_time if escape_time else float('inf')

            worker_data.append({
                'worker': wi,
                'escape_time': round(escape_time, 2),
                'safe': safe,
                'exit_node': exit_node,
                'path_length': len(path),
                'min_water_on_path': round(min_water_on_path, 2),
                'safety_margin_min': round(safety_margin, 2),
                'safety_margin_ratio': round(safety_ratio, 2),
            })

            print(f"  M{mid} W{wi}: escape={escape_time:.2f}min, water_path={min_water_on_path:.0f}min, "
                  f"margin={safety_margin:.0f}min ({safety_ratio:.0f}x)")

        results[f'mine{mid}'] = worker_data

    return results


def compute_water_source_proximity_sensitivity():
    """Move water source closer to workers to find critical proximity."""
    print(f"\n{'='*60}")
    print("Water Source Proximity Sensitivity")
    print(f"{'='*60}")

    results = {}
    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        exits = find_exits_by_coords(nodes, EXIT_COORDS[mid])
        orig_source = Q1_SOURCES[mid]

        print(f"\n  Mine {mid}: Source at {orig_source}")

        # For each worker, move source along the line toward them
        worker_results = []
        for wi, wpos in enumerate(WORKERS[mid], 1):
            start_node, start_dist = find_nearest_node(nodes, orig_source)

            # Direct line from original source to worker
            source_vec = np.array(orig_source)
            worker_vec = np.array(wpos)
            direction = worker_vec - source_vec
            total_dist = np.linalg.norm(direction)
            direction = direction / total_dist if total_dist > 0 else direction

            # Test various source positions along this line
            critical_found = False
            for frac in [1.0, 0.8, 0.6, 0.4, 0.2, 0.1, 0.05]:
                test_source = tuple(source_vec + direction * total_dist * (1 - frac))
                water_nt, water_tt = compute_water_times_for_q(nodes, edges, test_source, BASE_Q)
                safe, escape_time, exit_node, path_len = escape_is_possible(
                    nodes, edges, water_nt, water_tt, exits, wpos
                )
                if not safe and not critical_found:
                    critical_found = True
                    dist_from_orig = np.linalg.norm(np.array(test_source) - source_vec)
                    print(f"    W{wi}: FAILS at {frac*100:.0f}% toward worker "
                          f"(dist={dist_from_orig:.0f}m from original source)")
                    worker_results.append({
                        'worker': wi,
                        'critical_fraction': round(frac, 3),
                        'critical_position': test_source,
                        'dist_from_original_source': round(dist_from_orig, 1),
                    })

            if not critical_found:
                print(f"    W{wi}: still safe even at source near worker position")
                worker_results.append({
                    'worker': wi,
                    'critical_fraction': None,
                    'critical_position': None,
                    'dist_from_original_source': None,
                })

        results[f'mine{mid}'] = worker_results

    return results


def run_round32():
    """Main entry for Round 32."""
    print("=" * 60)
    print("Round 32: Boundary Condition Mapping")
    print("=" * 60)

    # 1. Critical Q sweep
    q_sweep = run_critical_q_sweep()

    # 2. Adaptive critical Q search (binary search for precision)
    # Only search if escape fails at some Q
    first_failure = {}
    for mid in [1, 2]:
        for Q in sorted(q_sweep[f'mine{mid}'].keys()):
            if not q_sweep[f'mine{mid}'][Q]['all_safe']:
                first_failure[mid] = Q
                break
        else:
            first_failure[mid] = None

    adaptive_results = {}
    for mid in [1, 2]:
        if first_failure[mid]:
            adaptive_results[f'mine{mid}'] = find_critical_q_adaptive(mid, (30, first_failure[mid]), 10)
        else:
            adaptive_results[f'mine{mid}'] = None

    # 3. Worker vulnerability
    vulnerability = compute_worker_vulnerability()

    # 4. Proximity sensitivity
    proximity = compute_water_source_proximity_sensitivity()

    # Compile and save
    summary = {
        'round': 32,
        'critical_q_sweep': q_sweep,
        'adaptive_critical_q': adaptive_results,
        'worker_vulnerability': vulnerability,
        'source_proximity': proximity,
        'summary_table': {
            'problem_flow_rate': 30.0,
        },
    }

    for mid in [1, 2]:
        cq = adaptive_results.get(f'mine{mid}', None)
        summary['summary_table'][f'mine{mid}_critical_q'] = cq
        if cq:
            summary['summary_table'][f'mine{mid}_safety_factor'] = round(cq / 30, 1)
        else:
            summary['summary_table'][f'mine{mid}_safety_factor'] = None

    json_path = os.path.join(OUTPUT_DIR, 'boundary_analysis_round32.json')
    with open(json_path, 'w') as f:
        json.dump(summary, f, indent=2, default=str)
    print(f"\nResults saved: {json_path}")

    return summary


if __name__ == '__main__':
    run_round32()
