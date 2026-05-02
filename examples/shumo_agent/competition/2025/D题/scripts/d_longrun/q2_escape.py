"""
[DEPRECATED] Q2 Escape Route Planning — Use run_pipeline.py instead.

This script uses outdated models: fixed 1.5 m/s walking speed and degree-1
node exits. The authoritative pipeline (run_pipeline.py) uses:
- Problem-stated walking speeds: 4 m/s (dry), 1/2 m/s (≤0.3m depth)
- Dynamic flooding model with 0.3m threshold
- Exit coordinates from the problem statement

Kept for reference only. All new results must use run_pipeline.py.
"""

Two candidate approaches:
  Route A (champion): Time-dependent Dijkstra — edge weight = traversal time,
    edge blocked if water arrival time at edge < worker arrival time.
  Route B (challenger): A* with water-aware heuristic — prefers exits
    opposite to water source direction.
"""
import sys, heapq, numpy as np, openpyxl, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, euclidean_dist_3d, compute_edge_lengths

# Worker walking speed (m/min)
WALK_SPEED = 90.0  # 1.5 m/s × 60 s/min

# Q1 source points
SOURCES = {
    1: (5349.03, 4931.90, 10.00),
    2: (4143.12, 4376.28, 6.33),
}

# Workers per mine
WORKERS = {
    1: [
        (5808.18, 5367.75, 10.00),
        (5194.00, 4785.31, 10.00),
        (6190.81, 3434.29, 10.00),
    ],
    2: [
        (4395.15, 4614.53, 6.59),
        (3398.34, 5965.56, 1.31),
        (3879.44, 4125.47, 6.22),
    ],
}


def load_water_times(mine_id):
    """Load water arrival times from Q1 results."""
    output_dir = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题\outputs\d_longrun'
    fname = f'q1_result1-{mine_id}_output.xlsx'
    fpath = os.path.join(output_dir, fname)

    wb = openpyxl.load_workbook(fpath, data_only=True)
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


def escape_route_time_dijkstra(nodes, edges, water_tunnel_times, worker_node, exits, walk_speed=WALK_SPEED):
    """Route A: Time-dependent Dijkstra for escape route.

    Each edge traversal takes length/walk_speed minutes.
    Edge is blocked if water fills the tunnel before the worker would traverse it.
    """
    adj = build_adjacency(nodes, edges)
    lengths = compute_edge_lengths(nodes, edges)

    # Dijkstra for shortest *safe* path
    dist = {n: float('inf') for n in nodes}
    parent = {}
    dist[worker_node] = 0.0
    pq = [(0.0, worker_node)]

    while pq:
        t, u = heapq.heappop(pq)
        if t > dist[u]:
            continue
        if u in exits:
            break  # reached an exit

        for v, info in adj[u].items():
            eid = info['edge_id']
            edge_len = lengths.get(eid, info['length'])
            traversal_time = edge_len / walk_speed  # minutes
            arrival_time = t + traversal_time

            # Check if tunnel will be flooded before we traverse it
            # Water fills at water_tunnel_times[eid]; worker starts at t
            # Safe if worker reaches far end before tunnel is fully flooded
            # Conservative: tunnel safe if water_fill_time > worker_arrival_time
            water_fill = water_tunnel_times.get(eid, float('inf'))
            if arrival_time >= water_fill:
                continue  # tunnel is/is becoming flooded — skip

            if arrival_time < dist[v]:
                dist[v] = arrival_time
                parent[v] = (u, eid)
                heapq.heappush(pq, (arrival_time, v))

    # Reconstruct path to the best exit
    best_exit = None
    best_time = float('inf')
    for e in exits:
        if dist[e] < best_time:
            best_exit = e
            best_time = dist[e]

    if best_exit is None or best_time == float('inf'):
        return None, None, None  # no safe path

    # Reconstruct
    path = []
    curr = best_exit
    while curr in parent:
        prev, eid = parent[curr]
        path.append((curr, best_time, eid))
        best_time = dist[prev]
        curr = prev
    path.append((curr, dist[curr], None))
    path.reverse()
    # path = [(node, arrival_time, edge_id_taken_to_get_here)]

    return path, best_exit, dist[best_exit]


def escape_route_astar(nodes, edges, water_tunnel_times, worker_node, exits, walk_speed=WALK_SPEED):
    """Route B: A* with heuristic = Euclidean distance to nearest exit."""
    adj = build_adjacency(nodes, edges)
    lengths = compute_edge_lengths(nodes, edges)

    # Heuristic: min Euclidean distance to any exit / walk_speed
    exit_coords = {e: nodes[e] for e in exits if e in nodes}

    def heuristic(n):
        if not exit_coords:
            return 0
        return min(euclidean_dist_3d(nodes[n], ec) for ec in exit_coords.values()) / walk_speed

    dist = {n: float('inf') for n in nodes}
    parent = {}
    dist[worker_node] = 0.0
    pq = [(heuristic(worker_node), 0.0, worker_node)]

    while pq:
        _, t, u = heapq.heappop(pq)
        if t > dist[u]:
            continue
        if u in exits:
            # Reached exit
            exit_node = u
            break

        for v, info in adj[u].items():
            eid = info['edge_id']
            traversal = lengths.get(eid, info['length']) / walk_speed
            arrival = t + traversal

            water_fill = water_tunnel_times.get(eid, float('inf'))
            if arrival >= water_fill:
                continue

            if arrival < dist[v]:
                dist[v] = arrival
                parent[v] = (u, eid)
                heapq.heappush(pq, (arrival + heuristic(v), arrival, v))
    else:
        return None, None, None  # no path

    best_exit = exit_node
    best_time = dist[best_exit]

    path = []
    curr = best_exit
    while curr in parent:
        prev, eid = parent[curr]
        path.append((curr, best_time, eid))
        best_time = dist[prev]
        curr = prev
    path.append((curr, dist[curr], None))
    path.reverse()
    return path, best_exit, dist[best_exit]


def fill_escape_result_xlsx(mine_id, worker_id, path, exit_node, nodes):
    """Format escape path into the result file structure.

    Result file format:
      Row 3: step 0 (initial position), time=1
      Row 4-7: steps 1-4 (intermediate waypoints)
      Row 9: "最后", exit coordinates
    """
    base = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
    tmpl = f'{base}\\附件\\附件3\\result2-{mine_id}.xlsx'
    wb = openpyxl.load_workbook(tmpl)
    sn = f'工人{worker_id}逃生路径'
    ws = wb[sn]

    if not path:
        wb.close()
        return None

    # Write intermediate waypoints (step 1 to step 4)
    for step in range(1, min(5, len(path))):
        node_id = path[step][0]
        arrival = path[step][1]
        edge_id = path[step][2] if step < len(path) else None
        coord = nodes.get(node_id, (None, None, None))
        row_idx = 3 + step
        ws.cell(row=row_idx, column=1).value = step
        ws.cell(row=row_idx, column=2).value = coord[0]
        ws.cell(row=row_idx, column=3).value = coord[1]
        ws.cell(row=row_idx, column=4).value = coord[2]
        ws.cell(row=row_idx, column=5).value = round(arrival, 2)
        ws.cell(row=row_idx, column=6).value = edge_id

    # Fill in remaining steps if path shorter than 4 steps
    for step in range(min(5, len(path)), 5):
        row_idx = 3 + step
        ws.cell(row=row_idx, column=1).value = step
        ws.cell(row=row_idx, column=5).value = None

    # Final exit row (row 9)
    exit_coord = nodes.get(exit_node, (None, None, None))
    ws.cell(row=9, column=1).value = '最后'
    ws.cell(row=9, column=2).value = exit_coord[0]
    ws.cell(row=9, column=3).value = exit_coord[1]
    ws.cell(row=9, column=4).value = exit_coord[2]
    ws.cell(row=9, column=5).value = None
    ws.cell(row=9, column=6).value = exit_node

    output_dir = f'{base}\\outputs\\d_longrun'
    os.makedirs(output_dir, exist_ok=True)
    outpath = os.path.join(output_dir, f'q2_result2-{mine_id}_worker{worker_id}.xlsx')
    wb.save(outpath)
    wb.close()
    return outpath


if __name__ == '__main__':
    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        water_node_times, water_tunnel_times = load_water_times(mid)
        adj = build_adjacency(nodes, edges)

        # Identify exits: degree-1 nodes (surface connection)
        exits = set(n for n in nodes if len(adj[n]) == 1)
        print(f"\n{'='*50}")
        print(f"Mine {mid}: {len(exits)} exit candidates")

        # For each worker
        workers = WORKERS[mid]
        for wi, wpos in enumerate(workers, 1):
            # Find nearest graph node
            nearest = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], wpos))
            walk_to_graph = euclidean_dist_3d(nodes[nearest], wpos) / WALK_SPEED
            print(f"\nWorker {wi}: pos={wpos}, nearest_node={nearest}, walk_to_graph={walk_to_graph:.2f}min")

            # Route A: Time-dependent Dijkstra
            path_a, exit_a, time_a = escape_route_time_dijkstra(
                nodes, edges, water_tunnel_times, nearest, exits)

            if path_a:
                print(f"  Route A: exit={exit_a}, time={time_a:.2f}min, path_len={len(path_a)}")
                out = fill_escape_result_xlsx(mid, wi, path_a, exit_a, nodes)
                print(f"  Saved: {out}")
            else:
                print(f"  Route A: NO SAFE PATH FOUND")

            # Route B: A*
            path_b, exit_b, time_b = escape_route_astar(
                nodes, edges, water_tunnel_times, nearest, exits)

            if path_b:
                print(f"  Route B: exit={exit_b}, time={time_b:.2f}min, path_len={len(path_b)}")
            else:
                print(f"  Route B: NO SAFE PATH FOUND")

            # Compare
            if path_a and path_b:
                ratio = time_b / time_a if time_a > 0 else 1
                print(f"  Route B/Route A time ratio: {ratio:.2f}")
