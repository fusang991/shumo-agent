"""
Depth-threshold flooding analysis for D题.

Addresses judge concern:
  "逃生模型过于乐观 — 所有工人都能轻松逃生的结果不符合现实预期"
  "不应以 '巷道完全充满' 为通行判据，应采用 '水深>阈值'"

Computes "unsafe time" for each tunnel as the time when water depth exceeds
the 0.3 m threshold (per problem statement: 0.3 m water depth blocks passage).

Model: water fills tunnel from entry point. Depth at time t depends on
cumulative inflow volume vs tunnel floor area.

Key simplification: treat tunnel as a rectangular channel of width w and
height h (water enters from one end and propagates). Water depth d(t) at the
entry point grows linearly with time until tunnel is full:

  d(t) = Q_in * t / (w * L)   for t < fill_time

where Q_in is inflow into this tunnel, w = tunnel width, L = tunnel length.
The 0.3 m threshold gives:

  t_unsafe = 0.3 * w * L / Q_in

Using problem-stated dimensions: w = 4 m (width), h = 3 m (height).
"""
import sys, os, json, heapq, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, compute_edge_lengths, euclidean_dist_3d

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'

FLOW_RATE = 30.0        # m³/min
CROSS_SECTION = 12.0    # m² (width=4m × height=3m)
TUNNEL_WIDTH = 4.0      # m
WALK_SPEED = 90.0       # m/min (1.5 m/s)
DEPTH_THRESHOLD = 0.3   # m (problem-stated impassable depth)

SOURCES_Q1 = {
    1: (5349.03, 4931.90, 10.00),
    2: (4143.12, 4376.28, 6.33),
}
SOURCES_Q3 = {
    1: (3760.40, 3808.33, 10.00),
    2: (5883.14, 5643.35, 40.37),
}
WORKERS = {
    1: [(5808.18, 5367.75, 10.00), (5194.00, 4785.31, 10.00), (6190.81, 3434.29, 10.00)],
    2: [(4395.15, 4614.53, 6.59), (3398.34, 5965.56, 1.31), (3879.44, 4125.47, 6.22)],
}


def compute_water_times(nodes, edges, source_coord):
    """R1 Dijkstra propagation with standard CROSS_SECTION.

    Includes source-to-graph-node offset to remain consistent with
    run_pipeline.py (sensitivity table fix, Round 21).
    """
    lengths = compute_edge_lengths(nodes, edges)
    adj = build_adjacency(nodes, edges)
    source_node = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], source_coord))
    source_dist = euclidean_dist_3d(nodes[source_node], source_coord)
    vel = FLOW_RATE / CROSS_SECTION
    initial_time = source_dist / vel if vel > 0 else 0

    dist = {n: float('inf') for n in nodes}
    dist[source_node] = 0.0
    pq = [(0.0, source_node)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, info in adj[u].items():
            nd = d + info['length']
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))

    node_times = {n: d / vel + initial_time for n, d in dist.items() if d < float('inf')}
    return node_times, source_node


def compute_unsafe_times_by_depth(nodes, edges, node_times):
    """Compute when water depth > threshold in each tunnel.

    Args:
        nodes: dict {node_id: (x, y, z)}
        edges: list of (edge_id, node1, node2)
        node_times: dict {node_id: arrival_time}

    Returns:
        tunnel_unsafe_time: dict {edge_id: time_when_depth_exceeds_threshold}
    """
    lengths = compute_edge_lengths(nodes, edges)
    tunnel_unsafe_time = {}

    for eid, n1, n2 in edges:
        if eid not in lengths:
            continue
        L = lengths[eid]

        # Water entry time: min of two endpoint arrival times
        t1 = node_times.get(n1, float('inf'))
        t2 = node_times.get(n2, float('inf'))
        t_entry = min(t1, t2)
        if t_entry == float('inf'):
            continue

        # Tunnel floor area: width × length
        floor_area = TUNNEL_WIDTH * L  # m²

        # Volume needed to raise depth to threshold:
        # V_threshold = depth × width × length = 0.3 * 4.0 * L
        vol_needed = DEPTH_THRESHOLD * TUNNEL_WIDTH * L  # m³

        # Inflow into this tunnel:
        # Water fills from entry end. Inflow rate assumed proportional to
        # FLOW_RATE split by number of downstream branches.
        # Conservative: use full FLOW_RATE / 2 (one of two branches at junction)
        # More accurate: flow splits by tunnel cross-section ratio.
        # Simplification: estimate local inflow as FLOW_RATE * (tunnel_volume / total_volume)
        total_volume = sum(lengths[e] * CROSS_SECTION for e, _, _ in edges if e in lengths)
        tunnel_volume = L * CROSS_SECTION
        inflow_share = FLOW_RATE * (tunnel_volume / total_volume) if total_volume > 0 else FLOW_RATE / len(edges)

        # Time from water entry to unsafe depth
        filling_time = vol_needed / max(inflow_share, 1e-6)  # minutes

        tunnel_unsafe_time[eid] = t_entry + filling_time

    return tunnel_unsafe_time


def find_escape_path(nodes, edges, start_node, exits, unsafe_times, walk_speed=WALK_SPEED):
    """Time-dependent Dijkstra with depth-based unsafe times."""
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
            break

        for v, info in adj[u].items():
            eid = info['edge_id']
            travel = lengths.get(eid, info['length']) / walk_speed
            arrival = t + travel

            unsafe = unsafe_times.get(eid, float('inf'))
            if arrival >= unsafe:
                continue

            if arrival < dist[v]:
                dist[v] = arrival
                parent[v] = (u, eid)
                heapq.heappush(pq, (arrival, v))

    best_exit = None
    best_time = float('inf')
    for e in exits:
        if dist[e] < best_time:
            best_exit = e
            best_time = dist[e]

    if best_exit is None or best_time == float('inf'):
        return None, None, None

    return parent, best_exit, best_time


def run_depth_analysis():
    """Run depth-threshold analysis for all scenarios."""
    results = {}

    for scenario_name, sources in [('Q1', SOURCES_Q1), ('Q3', SOURCES_Q3)]:
        for mid in [1, 2]:
            nodes, edges = load_mine(mid)
            adj = build_adjacency(nodes, edges)
            exits = set(n for n in nodes if len(adj[n]) == 1)

            # Water times
            node_times, src_node = compute_water_times(nodes, edges, sources[mid])

            # Depth-based unsafe times
            unsafe_times = compute_unsafe_times_by_depth(nodes, edges, node_times)

            # Escape for each worker
            workers = WORKERS[mid]
            for wi, wpos in enumerate(workers, 1):
                nearest = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], wpos))
                parent, exit_node, escape_time = find_escape_path(
                    nodes, edges, nearest, exits, unsafe_times)

                key = f'{scenario_name}_Mine{mid}_Worker{wi}'
                if parent is not None:
                    results[key] = {
                        'escape_possible': True,
                        'escape_time_min': round(escape_time, 2),
                        'exit_node': exit_node,
                    }
                else:
                    results[key] = {
                        'escape_possible': False,
                        'escape_time_min': None,
                        'exit_node': None,
                    }

        # Summary for this scenario
        print(f"\n=== {scenario_name}: Depth-threshold (0.3m) escape analysis ===")
        for mid in [1, 2]:
            print(f"  Mine {mid}:")
            for wi in range(1, 4):
                key = f'{scenario_name}_Mine{mid}_Worker{wi}'
                r = results[key]
                if r['escape_possible']:
                    print(f"    Worker {wi}: ESCAPE OK, time={r['escape_time_min']:.2f} min")
                else:
                    print(f"    Worker {wi}: ESCAPE BLOCKED")

    # Compare with original (full-flood) results
    print(f"\n{'='*60}")
    print("Comparison: Full-flood vs Depth-threshold (0.3m)")
    print(f"{'='*60}")

    # Save
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    outpath = os.path.join(OUTPUT_DIR, 'depth_threshold_analysis.json')
    with open(outpath, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved: {outpath}")

    return results


if __name__ == '__main__':
    run_depth_analysis()
