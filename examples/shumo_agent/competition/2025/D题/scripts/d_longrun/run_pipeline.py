"""
D题 Unified Modeling Pipeline (Round 6+)

Model selection:
  - Mine 1 (平面矿井, all Z=10): R1 Dijkstra (no gravity effect)
  - Mine 2 (三维矿井, Z range 0-71.5m): R3 gravity-corrected

Generates all Q1-Q4 result xlsx files for both mines.
"""
import sys, os, heapq, numpy as np, openpyxl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, euclidean_dist_3d, compute_edge_lengths
from q1_water_flow import (
    water_arrival_times,
    volume_based_propagation,
    compute_water_arrival_with_gravity,
    estimate_tunnel_cross_section,
)

# === Constants ===
BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'
CROSS_SECTION = estimate_tunnel_cross_section()
FLOW_RATE = 30.0  # m³/min
# Walking speeds per problem statement (converted to m/min):
#   dry tunnel: 4 m/s = 240 m/min
#  逆水 (against flow, depth<=0.3m): 1 m/s = 60 m/min
#  顺水 (with flow, depth<=0.3m): 2 m/s = 120 m/min
#  depth > 0.3m: not recommended (blocked)
SPEED_DRY = 240.0      # 4 m/s, no water
SPEED_AGAINST = 60.0   # 1 m/s, 逆水
SPEED_WITH = 120.0     # 2 m/s, 顺水
TUNNEL_HEIGHT = 3.0    # m
DEPTH_THRESHOLD = 0.3  # m

# Source coordinates
Q1_SOURCES = {
    1: (5349.03, 4931.90, 10.00),  # A1
    2: (4143.12, 4376.28, 6.33),   # A2
}

Q3_SOURCES = {
    1: (3760.40, 3808.33, 10.00),  # B1
    2: (5883.14, 5643.35, 40.37),  # B2
}

# Dual-source delays (B source relative to A source, minutes)
Q3_B_DELAY = {1: 4.0, 2: 5.0}  # B1 starts 4 min after A1, B2 starts 5 min after A2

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

# Exit coordinates per mine
EXIT_COORDS = {
    1: [(3252.16, 3326.63, 10.00), (3173.10, 2819.97, 10.00)],
    2: [(6336.99, 6073.22, 36.15), (6416.05, 6579.88, 8.69)],
}


def find_nearest_node(nodes, coord):
    """Find the nearest graph node to a given coordinate."""
    nearest = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], coord))
    dist = euclidean_dist_3d(nodes[nearest], coord)
    return nearest, dist


def should_use_gravity(mine_id):
    """Model selection: Mine 2 (3D) uses gravity correction, Mine 1 (flat) uses R1."""
    if mine_id == 2:
        z_vals = [c[2] for c in load_mine(2)[0].values()]
        z_range = max(z_vals) - min(z_vals)
        return z_range > 5.0  # significant elevation difference
    return False


def compute_water_flow(nodes, edges, source_coord, use_gravity=False, gravity_strength=1.0):
    """Compute water flow using appropriate model (R1 or R3)."""
    source_node, source_dist = find_nearest_node(nodes, source_coord)

    if use_gravity:
        node_times, tunnel_times = compute_water_arrival_with_gravity(
            nodes, edges, source_node, flow_rate=FLOW_RATE,
            gravity_strength=gravity_strength,
        )
    else:
        node_times, tunnel_times, _ = water_arrival_times(
            nodes, edges, source_node, flow_rate=FLOW_RATE
        )

    # Add the distance from source coordinate to nearest graph node
    # This is the initial overland flow before entering the tunnel network
    vel = FLOW_RATE / CROSS_SECTION
    initial_time = source_dist / vel if vel > 0 else 0

    offset_node_times = {}
    for nid, t in node_times.items():
        offset_node_times[nid] = round(t + initial_time, 2)

    offset_tunnel_times = {}
    for eid, t in tunnel_times.items():
        offset_tunnel_times[eid] = round(t + initial_time, 2)

    return offset_node_times, offset_tunnel_times, source_node


def compute_dual_source_flow(nodes, edges, source_a_coord, source_b_coord, b_delay, use_gravity=False, gravity_strength=1.0):
    """Compute water flow from two sources (Q3).

    Water propagates from both sources independently. The earlier arrival time
    at each node/tunnel is taken as the effective arrival time.
    """
    # Source A
    nt_a, tt_a, sn_a = compute_water_flow(nodes, edges, source_a_coord, use_gravity, gravity_strength)
    # Source B (with delay)
    nt_b, tt_b, sn_b = compute_water_flow(nodes, edges, source_b_coord, use_gravity, gravity_strength)

    # Merge: take earlier arrival from either source
    node_times = {}
    for nid in nodes:
        t_a = nt_a.get(nid, float('inf'))
        t_b = nt_b.get(nid, float('inf'))
        t_b_offset = t_b + b_delay if t_b < float('inf') else float('inf')
        t_eff = min(t_a, t_b_offset)
        if t_eff < float('inf'):
            node_times[nid] = round(t_eff, 2)

    tunnel_times = {}
    lengths = compute_edge_lengths(nodes, edges)
    for eid, n1, n2 in edges:
        t_a = tt_a.get(eid, float('inf'))
        t_b = tt_b.get(eid, float('inf'))
        t_b_offset = t_b + b_delay if t_b < float('inf') else float('inf')
        t_eff = min(t_a, t_b_offset)
        if t_eff < float('inf'):
            tunnel_times[eid] = round(t_eff, 2)

    return node_times, tunnel_times


def fill_q1_xlsx(mine_id, node_times, tunnel_times):
    """Write Q1 results to result1 template xlsx.

    Returns: (outpath, written_count) where written_count is the number
    of node arrival times actually written to the template. This may differ
    from len(node_times) because the template may contain fewer node rows
    than the full graph (e.g. template excludes P0000).
    """
    tmpl = f'{BASE}\\附件\\附件3\\result1-{mine_id}.xlsx'
    wb = openpyxl.load_workbook(tmpl)

    # Fill node arrival times
    written_values = []
    ws = wb['端点水流到达时刻']
    for row in ws.iter_rows(min_row=3, max_row=ws.max_row):
        nid = row[0].value
        if nid and nid in node_times:
            row[1].value = node_times[nid]
            written_values.append(node_times[nid])

    # Fill tunnel full times
    ws2 = wb['巷道水流充满时刻']
    for row in ws2.iter_rows(min_row=2, max_row=ws2.max_row):
        tid = row[0].value
        if tid and tid in tunnel_times:
            row[1].value = tunnel_times[tid]

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    outpath = os.path.join(OUTPUT_DIR, f'q1_result1-{mine_id}_output.xlsx')
    wb.save(outpath)
    wb.close()
    print(f"  Q1 output: {outpath}")
    return outpath, len(written_values), (sum(written_values) / len(written_values) if written_values else 0)


def fill_q3_xlsx(mine_id, node_times, tunnel_times):
    """Write Q3 results to result3 template xlsx.

    Returns: (outpath, written_count, written_mean) where written_*
    reflect only nodes actually present in the template.
    """
    tmpl = f'{BASE}\\附件\\附件3\\result3-{mine_id}.xlsx'
    wb = openpyxl.load_workbook(tmpl)

    written_values = []
    ws = wb['端点水流到达时刻']
    for row in ws.iter_rows(min_row=3, max_row=ws.max_row):
        nid = row[0].value
        if nid and nid in node_times:
            row[1].value = node_times[nid]
            written_values.append(node_times[nid])

    ws2 = wb['巷道水流充满时刻']
    for row in ws2.iter_rows(min_row=2, max_row=ws2.max_row):
        tid = row[0].value
        if tid and tid in tunnel_times:
            row[1].value = tunnel_times[tid]

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    outpath = os.path.join(OUTPUT_DIR, f'q3_result3-{mine_id}_output.xlsx')
    wb.save(outpath)
    wb.close()
    print(f"  Q3 output: {outpath}")
    return outpath, len(written_values), (sum(written_values) / len(written_values) if written_values else 0)


def find_exits_by_coords(nodes, exit_coords_list):
    """Find graph nodes nearest to exit coordinates."""
    exits = set()
    for coord in exit_coords_list:
        nid, _ = find_nearest_node(nodes, coord)
        exits.add(nid)
    return exits


def get_water_depth(t, entry_time, fill_time):
    """Compute water depth (m) in tunnel at time t.

    Linear interpolation between entry_time (depth=0) and fill_time (depth=3.0m).
    """
    if t < entry_time:
        return 0.0
    if t >= fill_time:
        return TUNNEL_HEIGHT
    fraction = (t - entry_time) / (fill_time - entry_time) if fill_time > entry_time else 1.0
    return TUNNEL_HEIGHT * fraction


def get_edge_water_entry_time(eid, n1, n2, water_node_times):
    """Compute when water first enters a tunnel edge.

    Water enters when it reaches either endpoint.
    Returns entry_time and flow direction (from node A to node B).
    """
    t1 = water_node_times.get(n1, float('inf'))
    t2 = water_node_times.get(n2, float('inf'))
    entry_time = min(t1, t2)
    # Direction: water flows from earlier-arrival node to later-arrival node
    flow_dir = 'n1_to_n2' if t1 <= t2 else 'n2_to_n1'
    return entry_time, flow_dir, t1, t2


def compute_escape_routes(nodes, edges, water_node_times, water_tunnel_times, exits):
    """Time-dependent Dijkstra: find safe paths with dynamic water level.

    Implements problem-stated walking rules:
    - 4 m/s in dry tunnels
    - 1 m/s 逆水 (against flow) if depth <= 0.3m
    - 2 m/s 顺水 (with flow) if depth <= 0.3m
    - depth > 0.3m: blocked
    """
    adj = build_adjacency(nodes, edges)
    lengths = compute_edge_lengths(nodes, edges)

    def shortest_safe_path(start_node):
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

                # Get water entry time and flow direction for this edge
                entry_time, flow_dir, t1, t2 = get_edge_water_entry_time(
                    eid, u, v, water_node_times
                )
                fill_time = water_tunnel_times.get(eid, float('inf'))

                # Water depth at the time we would enter this edge
                depth = get_water_depth(t, entry_time, fill_time)

                # Determine walking speed
                if depth <= 0.0:
                    # No water — full speed
                    speed = SPEED_DRY
                elif depth <= DEPTH_THRESHOLD:
                    # Shallow water — speed depends on direction relative to flow
                    # Water flows from earlier-arrival node to later-arrival node
                    # t1 = arrival at u, t2 = arrival at v
                    if t1 <= t2:
                        with_flow = True  # water flows u->v, walking same direction
                    else:
                        with_flow = False  # water flows v->u, walking against flow
                    speed = SPEED_WITH if with_flow else SPEED_AGAINST
                else:
                    # Depth > 0.3m — blocked
                    continue

                travel_time = L / speed
                arrival = t + travel_time

                # Additional safety: if water would reach dangerous depth
                # while traversing, block the edge
                mid_time = t + travel_time / 2
                mid_depth = get_water_depth(mid_time, entry_time, fill_time)
                if mid_depth > DEPTH_THRESHOLD:
                    continue

                if arrival < dist[v]:
                    dist[v] = arrival
                    parent[v] = (u, eid)
                    heapq.heappush(pq, (arrival, v))

        return None, None, None

    return shortest_safe_path


def fill_escape_sheet(ws, path, exit_node, nodes):
    """Fill one worker's escape path into a worksheet. Modifies ws in place."""
    if not path or len(path) < 2:
        return

    for step in range(1, min(5, len(path))):
        node_id = path[step][0]
        arrival = path[step][1]
        edge_id = path[step][2] if step < len(path) else None
        coord = nodes.get(node_id, (None, None, None))
        row_idx = 3 + step
        ws.cell(row=row_idx, column=1).value = step
        ws.cell(row=row_idx, column=2).value = round(coord[0], 2) if coord[0] else None
        ws.cell(row=row_idx, column=3).value = round(coord[1], 2) if coord[1] else None
        ws.cell(row=row_idx, column=4).value = round(coord[2], 2) if coord[2] else None
        ws.cell(row=row_idx, column=5).value = round(arrival, 2)
        ws.cell(row=row_idx, column=6).value = edge_id

    for step in range(min(5, len(path)), 5):
        row_idx = 3 + step
        ws.cell(row=row_idx, column=1).value = step
        ws.cell(row=row_idx, column=5).value = None

    exit_coord = nodes.get(exit_node, (None, None, None))
    ws.cell(row=9, column=1).value = '最后'
    ws.cell(row=9, column=2).value = round(exit_coord[0], 2) if exit_coord[0] else None
    ws.cell(row=9, column=3).value = round(exit_coord[1], 2) if exit_coord[1] else None
    ws.cell(row=9, column=4).value = round(exit_coord[2], 2) if exit_coord[2] else None
    total_escape_time = path[-1][1] if path and len(path) > 0 else None
    ws.cell(row=9, column=5).value = round(total_escape_time, 2) if total_escape_time else None
    ws.cell(row=9, column=6).value = exit_node if exit_node else None


def write_escape_xlsx(template_prefix, mine_id, worker_results, nodes, output_suffix='_output'):
    """Write ALL workers' escape paths to a single xlsx file (template-compliant).

    Opens the template (with 3 worker sheets), fills each from worker_results,
    saves a single file. worker_results is a list of (worker_id, path, exit_node).
    """
    tmpl = f'{BASE}\\附件\\附件3\\{template_prefix}{mine_id}.xlsx'
    wb = openpyxl.load_workbook(tmpl)

    for worker_id, path, exit_node in worker_results:
        sn = f'工人{worker_id}逃生路径'
        ws = wb[sn]
        fill_escape_sheet(ws, path, exit_node, nodes)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    outpath = os.path.join(OUTPUT_DIR,
        f'q{template_prefix[5]}_{template_prefix}{mine_id}{output_suffix}.xlsx')
    # e.g. template_prefix='result2-' -> 'q2_result2-1_output.xlsx'
    if 'result2' in template_prefix:
        outpath = os.path.join(OUTPUT_DIR, f'q2_result2-{mine_id}{output_suffix}.xlsx')
    elif 'result4' in template_prefix:
        outpath = os.path.join(OUTPUT_DIR, f'q4_result4-{mine_id}{output_suffix}.xlsx')
    wb.save(outpath)
    wb.close()
    print(f"  Escape xlsx saved (all workers): {outpath}")
    return outpath


def run_q1(mine_id, use_gravity, gravity_strength=1.0):
    """Run Q1 water flow and generate result xlsx."""
    print(f"\n{'='*50}")
    print(f"Q1: Mine {mine_id} (gravity={'yes' if use_gravity else 'no'})")
    print(f"{'='*50}")

    nodes, edges = load_mine(mine_id)
    node_times, tunnel_times, source_node = compute_water_flow(
        nodes, edges, Q1_SOURCES[mine_id], use_gravity, gravity_strength
    )

    max_node = max(node_times, key=node_times.get)
    n_reached = sum(1 for v in node_times.values() if v < float('inf'))
    max_time = max(node_times.values())
    mean_time = np.mean(list(node_times.values()))
    print(f"  Source node: {source_node}")
    print(f"  Nodes reached: {n_reached}/{len(nodes)}")
    print(f"  Max node arrival: {max_time:.2f} min at {max_node}")
    print(f"  Mean node arrival: {mean_time:.2f} min (full graph, {len(node_times)} nodes)")

    _, written_count, written_mean = fill_q1_xlsx(mine_id, node_times, tunnel_times)

    print(f"  Mean node arrival: {written_mean:.2f} min (xlsx, {written_count} nodes)")

    # Also save as JSON for verification
    # Note: stats use written_count/written_mean reflecting only nodes in the
    # xlsx template (template has 662 nodes P0001-P0662, graph has 663 including P0000).
    # This ensures JSON summary matches xlsx output exactly.
    json_path = os.path.join(OUTPUT_DIR, f'q1_result1-{mine_id}_data.json')
    import json
    summary = {
        'mine_id': mine_id,
        'use_gravity': use_gravity,
        'gravity_strength': gravity_strength,
        'source_node': source_node,
        'source_coord': Q1_SOURCES[mine_id],
        'nodes_count': written_count,
        'max_arrival_time': round(max_time, 2),
        'mean_arrival_time': round(written_mean, 2),
        'min_arrival_time': round(min(node_times.values()), 2),
        'xlsx_template_node_count': written_count,
        'graph_total_node_count': len(node_times),
    }
    with open(json_path, 'w') as f:
        json.dump(summary, f, indent=2)

    return node_times, tunnel_times, max_time, written_mean  # written_mean reflects xlsx template nodes

def run_q2(mine_id, water_node_times, water_tunnel_times):
    """Run Q2 escape routing based on Q1 water times."""
    print(f"\n{'='*50}")
    print(f"Q2: Escape routing Mine {mine_id}")
    print(f"{'='*50}")

    nodes, edges = load_mine(mine_id)
    exits = find_exits_by_coords(nodes, EXIT_COORDS[mine_id])
    escape_func = compute_escape_routes(nodes, edges, water_node_times, water_tunnel_times, exits)

    results = []
    worker_results = []  # for single-file xlsx output

    for wi, wpos in enumerate(WORKERS[mine_id], 1):
        nearest, dist_to_graph = find_nearest_node(nodes, wpos)

        dist, parent, exit_node = escape_func(nearest)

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
            worker_results.append((wi, path, exit_node))
            results.append({
                'worker': wi,
                'position': wpos,
                'exit_node': exit_node,
                'escape_time': round(dist[exit_node], 2),
                'path_length': len(path),
                'safe': True,
            })
        else:
            print(f"  Worker {wi}: NO SAFE PATH")
            worker_results.append((wi, [], None))
            results.append({
                'worker': wi,
                'position': wpos,
                'exit_node': None,
                'escape_time': None,
                'path_length': 0,
                'safe': False,
            })

    # Write single xlsx with all workers
    write_escape_xlsx('result2-', mine_id, worker_results, nodes)
    return results


def run_q3(mine_id, use_gravity, gravity_strength=1.0):
    """Run Q3 dual-source water flow."""
    print(f"\n{'='*50}")
    print(f"Q3: Dual-source Mine {mine_id} (gravity={'yes' if use_gravity else 'no'})")
    print(f"{'='*50}")

    nodes, edges = load_mine(mine_id)
    node_times, tunnel_times = compute_dual_source_flow(
        nodes, edges,
        Q1_SOURCES[mine_id], Q3_SOURCES[mine_id],
        Q3_B_DELAY[mine_id],
        use_gravity,
        gravity_strength,
    )

    n_reached = sum(1 for v in node_times.values() if v < float('inf'))
    max_time = max(node_times.values()) if node_times else 0
    mean_time = np.mean(list(node_times.values())) if node_times else 0
    if node_times:
        max_node = max(node_times, key=node_times.get)
        print(f"  Nodes reached: {n_reached}/{len(nodes)}")
        print(f"  Max node arrival: {max_time:.2f} min at {max_node}")
        print(f"  Mean node arrival: {mean_time:.2f} min")

    _, written_count, written_mean = fill_q3_xlsx(mine_id, node_times, tunnel_times)

    return node_times, tunnel_times, max_time, mean_time, written_count, written_mean


def run_q4(mine_id, water_node_times, water_tunnel_times):
    """Run Q4 escape routing based on Q3 water times."""
    print(f"\n{'='*50}")
    print(f"Q4: Escape routing (dual-source) Mine {mine_id}")
    print(f"{'='*50}")

    nodes, edges = load_mine(mine_id)
    exits = find_exits_by_coords(nodes, EXIT_COORDS[mine_id])
    escape_func = compute_escape_routes(nodes, edges, water_node_times, water_tunnel_times, exits)

    results = []
    worker_results = []

    for wi, wpos in enumerate(WORKERS[mine_id], 1):
        nearest, dist_to_graph = find_nearest_node(nodes, wpos)

        dist, parent, exit_node = escape_func(nearest)

        if dist:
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
            worker_results.append((wi, path, exit_node))
            results.append({
                'worker': wi,
                'position': wpos,
                'exit_node': exit_node,
                'escape_time': round(dist[exit_node], 2),
                'path_length': len(path),
                'safe': True,
            })
        else:
            print(f"  Worker {wi}: NO SAFE PATH")
            worker_results.append((wi, [], None))
            results.append({
                'worker': wi,
                'position': wpos,
                'exit_node': None,
                'escape_time': None,
                'path_length': 0,
                'safe': False,
            })

    # Write single xlsx with all workers
    write_escape_xlsx('result4-', mine_id, worker_results, nodes)
    return results


if __name__ == '__main__':
    import json, sys

    # Accept optional gravity_strength from command line
    gravity_strength = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
    pipeline_results = {'gravity_strength': gravity_strength}

    for mid in [1, 2]:
        use_gravity = should_use_gravity(mid)
        print(f"\n{'#'*60}")
        print(f"# Mine {mid}: {'3D (gravity ON, α=' + str(gravity_strength) + ')' if use_gravity else 'Flat (gravity OFF)'}")
        print(f"{'#'*60}")

        # Q1
        nt_q1, tt_q1, max_time_q1, mean_time_q1 = run_q1(mid, use_gravity, gravity_strength)
        pipeline_results[f'mine{mid}_q1'] = {
            'use_gravity': use_gravity,
            'gravity_strength': gravity_strength,
            'nodes_reached': len(nt_q1),
            'max_arrival_min': round(max_time_q1, 2),
            'mean_arrival_min': round(mean_time_q1, 2),
        }

        # Q2 (escape based on Q1 water)
        q2_results = run_q2(mid, nt_q1, tt_q1)
        pipeline_results[f'mine{mid}_q2'] = q2_results

        # Q3
        nt_q3, tt_q3, max_time_q3, mean_time_q3, q3_written_count, q3_written_mean = \
            run_q3(mid, use_gravity, gravity_strength)
        pipeline_results[f'mine{mid}_q3'] = {
            'use_gravity': use_gravity,
            'gravity_strength': gravity_strength,
            'nodes_reached': q3_written_count,
            'max_arrival_min': round(max_time_q3, 2),
            'mean_arrival_min': round(q3_written_mean, 2),
        }

        # Q4 (escape based on Q3 water)
        q4_results = run_q4(mid, nt_q3, tt_q3)
        pipeline_results[f'mine{mid}_q4'] = q4_results

    # Save pipeline results
    result_path = os.path.join(OUTPUT_DIR, f'pipeline_results_alpha{gravity_strength:.2f}.json')
    with open(result_path, 'w') as f:
        json.dump(pipeline_results, f, indent=2)
    print(f"\nPipeline results saved: {result_path}")
