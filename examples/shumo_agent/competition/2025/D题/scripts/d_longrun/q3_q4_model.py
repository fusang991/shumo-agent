"""
[DEPRECATED] Q3 + Q4 Models — Use run_pipeline.py instead.

This script uses outdated models: fixed 1.5 m/s walking speed, no dynamic
flooding, and no gravity model. The authoritative pipeline (run_pipeline.py)
handles all Q1-Q4 with proper model selection and problem-stated parameters.

Kept for reference only. All new results must use run_pipeline.py.
"""
import sys, os, heapq, numpy as np, openpyxl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, euclidean_dist_3d, compute_edge_lengths

# Constants
CROSS_SECTION = 12.0  # m²
FLOW_RATE = 30.0  # m³/min
WALK_SPEED = 90.0  # m/min (1.5 m/s)

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'

# Q3 sources (B1 for mine 1, B2 for mine 2)
Q3_SOURCES = {
    1: (3760.40, 3808.33, 10.00),  # B1
    2: (5883.14, 5643.35, 40.37),  # B2
}

# Workers per mine (same as Q2)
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


def compute_water_flow(nodes, edges, source_coord):
    """Compute water arrival times using Dijkstra propagation (R1 model)."""
    source_node = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], source_coord))
    source_dist = euclidean_dist_3d(nodes[source_node], source_coord)
    lengths = compute_edge_lengths(nodes, edges)
    adj = build_adjacency(nodes, edges)

    # Shortest path distances
    dist = {n: float('inf') for n in nodes}
    dist[source_node] = source_dist  # include distance from source to graph
    pq = [(dist[source_node], source_node)]

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, info in adj[u].items():
            nd = d + info['length']
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))

    # Convert to arrival times
    vel = FLOW_RATE / CROSS_SECTION  # m/min
    node_times = {}
    for n, d in dist.items():
        if d < float('inf'):
            node_times[n] = round(d / vel, 2)

    tunnel_times = {}
    for eid, n1, n2 in edges:
        if eid in lengths:
            L = lengths[eid]
            volume = L * CROSS_SECTION
            t1 = node_times.get(n1, float('inf'))
            t2 = node_times.get(n2, float('inf'))
            t_entry = min(t1, t2)
            if t_entry < float('inf'):
                fill_duration = volume / FLOW_RATE
                tunnel_times[eid] = round(t_entry + fill_duration, 2)

    return node_times, tunnel_times


def escape_routes(nodes, edges, water_tunnel_times, exits, walk_speed=WALK_SPEED):
    """Compute time-dependent Dijkstra for escape routes from all nodes."""
    adj = build_adjacency(nodes, edges)
    lengths = compute_edge_lengths(nodes, edges)

    # For each exit, compute the arrival time (reverse Dijkstra would be better
    # but here we just check each start-exit pair)
    def shortest_safe_path_to_exit(start_node):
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
                travel = lengths.get(eid, info['length']) / walk_speed
                arrival = t + travel

                water_fill = water_tunnel_times.get(eid, float('inf'))
                if arrival >= water_fill:
                    continue

                if arrival < dist[v]:
                    dist[v] = arrival
                    parent[v] = (u, eid)
                    heapq.heappush(pq, (arrival, v))

        return None, None, None

    return shortest_safe_path_to_exit


def format_q4_result_xlsx(mine_id, worker_id, path, exit_node, nodes):
    """Write escape path to result4 file format."""
    tmpl = f'{BASE}\\附件\\附件3\\result4-{mine_id}.xlsx'
    wb = openpyxl.load_workbook(tmpl)
    sn = f'工人{worker_id}逃生路径'
    ws = wb[sn]

    if not path:
        wb.close()
        return None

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

    for step in range(min(5, len(path)), 5):
        row_idx = 3 + step
        ws.cell(row=row_idx, column=1).value = step
        ws.cell(row=row_idx, column=5).value = None

    ws.cell(row=9, column=1).value = '最后'
    exit_coord = nodes.get(exit_node, (None, None, None))
    ws.cell(row=9, column=2).value = exit_coord[0]
    ws.cell(row=9, column=3).value = exit_coord[1]
    ws.cell(row=9, column=4).value = exit_coord[2]
    ws.cell(row=9, column=5).value = None
    ws.cell(row=9, column=6).value = exit_node

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    outpath = os.path.join(OUTPUT_DIR, f'q4_result4-{mine_id}_worker{worker_id}.xlsx')
    wb.save(outpath)
    wb.close()
    return outpath


def format_q3_result_xlsx(mine_id, node_times, tunnel_times):
    """Write Q3 water flow data to result3 file."""
    tmpl = f'{BASE}\\附件\\附件3\\result3-{mine_id}.xlsx'
    wb = openpyxl.load_workbook(tmpl)

    ws = wb['端点水流到达时刻']
    for row in ws.iter_rows(min_row=3, max_row=ws.max_row):
        nid = row[0].value
        if nid and nid in node_times:
            row[1].value = node_times[nid]

    ws2 = wb['巷道水流充满时刻']
    for row in ws2.iter_rows(min_row=2, max_row=ws2.max_row):
        tid = row[0].value
        if tid and tid in tunnel_times:
            row[1].value = tunnel_times[tid]

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    outpath = os.path.join(OUTPUT_DIR, f'q3_result3-{mine_id}_output.xlsx')
    wb.save(outpath)
    wb.close()
    return outpath


if __name__ == '__main__':
    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        adj = build_adjacency(nodes, edges)
        exits = set(n for n in nodes if len(adj[n]) == 1)

        # === Q3: Water flow from B1/B2 ===
        q3_src = Q3_SOURCES[mid]
        q3_node_times, q3_tunnel_times = compute_water_flow(nodes, edges, q3_src)
        out_q3 = format_q3_result_xlsx(mid, q3_node_times, q3_tunnel_times)

        max_time = max(q3_node_times.values())
        n_reached = sum(1 for v in q3_node_times.values() if v < float('inf'))
        print(f"\n=== Q3 Mine {mid} (source={q3_src}) ===")
        print(f"  Nodes reached: {n_reached}/{len(nodes)}, max_time={max_time:.2f}min")
        print(f"  Output: {out_q3}")

        # === Q4: Escape under Q3 water ===
        print(f"\n=== Q4 Mine {mid} ===")
        workers = WORKERS[mid]
        for wi, wpos in enumerate(workers, 1):
            nearest = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], wpos))
            walk_to_graph = euclidean_dist_3d(nodes[nearest], wpos) / WALK_SPEED

            func = escape_routes(nodes, edges, q3_tunnel_times, exits)
            dist, parent, exit_node = func(nearest)

            if dist:
                # Reconstruct path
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

                print(f"  Worker {wi}: exit={exit_node}, time={dist[exit_node]:.2f}min, path_len={len(path)}")
                out_q4 = format_q4_result_xlsx(mid, wi, path, exit_node, nodes)
                print(f"    Output: {out_q4}")
            else:
                print(f"  Worker {wi}: NO SAFE PATH")
