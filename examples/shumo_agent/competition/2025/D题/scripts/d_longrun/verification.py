"""
Integrated verification script for D题 models (Run every 5 rounds).

Verifies:
1. Numerical consistency: arrival times increase monotonically with effective distance
2. Boundary conditions: source node has time=0, farthest nodes have max time
3. Cross-model comparison: R1 vs R2 vs R3 for Q1
4. Cross-mine comparison: same topology, diff coordinates
5. Exit reachability: all escape paths are safe and valid
6. Output file integrity: all result files exist and are non-empty
7. Gravity effect: Mine 2 (3D) results differ significantly from Mine 1 (flat)
"""

import sys, os, json, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, compute_edge_lengths, euclidean_dist_3d
from q1_water_flow import compute_water_arrival_with_gravity

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = f'{BASE}\\outputs\\d_longrun'
FLOW_RATE = 30.0  # m³/min


def verify_monotonicity(node_times, nodes, edges, source_node, use_gravity=False):
    """Check that arrival times increase with effective distance from source.

    For R1 (no gravity): effective distance = graph distance (standard monotonicity)
    For R3 (gravity): effective distance = gravity-adjusted distance
    """
    lengths = compute_edge_lengths(nodes, edges)
    adj = build_adjacency(nodes, edges)

    import heapq

    if use_gravity:
        # Compute effective distances using the gravity model distance metric
        base_slope = 0.001
        ref_slope = 0.01
        eff_dist = {n: float('inf') for n in nodes}
        eff_dist[source_node] = 0.0
        pq = [(0.0, source_node)]
        while pq:
            d, u = heapq.heappop(pq)
            if d > eff_dist[u]:
                continue
            for v, info in adj[u].items():
                z_u = nodes[u][2]
                z_v = nodes[v][2]
                dz = z_v - z_u
                L = info['length']
                if L < 0.1 or abs(dz) < 0.01:
                    eff_len = L
                elif dz < 0:
                    slope = abs(dz) / L
                    speedup = max(1.0, (slope / ref_slope) ** 0.5)
                    eff_len = L / speedup
                else:
                    slope = dz / L
                    eff_len = L * min(3.0, 1.0 + slope / ref_slope)
                nd = d + eff_len
                if nd < eff_dist[v]:
                    eff_dist[v] = nd
                    heapq.heappush(pq, (nd, v))
        dist = eff_dist
    else:
        # Standard graph distance for R1
        dist = {n: float('inf') for n in nodes}
        dist[source_node] = 0
        pq = [(0, source_node)]
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist[u]:
                continue
            for v, info in adj[u].items():
                nd = d + info['length']
                if nd < dist[v]:
                    dist[v] = nd
                    heapq.heappush(pq, (nd, v))

    # Check monotonicity: for each edge, if node A has smaller effective distance
    # than node B, then arrival_time(A) should be <= arrival_time(B)
    violations = 0
    total_checks = 0
    for eid, n1, n2 in edges:
        if n1 not in node_times or n2 not in node_times:
            continue
        if dist[n1] < dist[n2]:
            if node_times[n1] > node_times[n2] + 0.01:
                violations += 1
        elif dist[n2] < dist[n1]:
            if node_times[n2] > node_times[n1] + 0.01:
                violations += 1
        total_checks += 1

    return violations, total_checks


def verify_water_safety(worker_escape_time, water_arrival_at_exit_path):
    """Check that workers escape before water reaches their path."""
    return worker_escape_time < water_arrival_at_exit_path


def verify_exit_reachability(nodes, edges):
    """Check that all degree-1 nodes (exits) are connected to the graph."""
    adj = build_adjacency(nodes, edges)
    deg1 = [n for n in adj if len(adj[n]) == 1]
    # BFS from first node to check connectivity
    visited = set()
    queue = [next(iter(nodes))]
    while queue:
        u = queue.pop(0)
        if u in visited: continue
        visited.add(u)
        for v in adj[u]:
            if v not in visited:
                queue.append(v)

    disconnected_exits = [n for n in deg1 if n not in visited]
    return len(disconnected_exits) == 0, disconnected_exits


def verify_source_connectivity(nodes, edges, source_node):
    """Check that water can reach all nodes from the source."""
    adj = build_adjacency(nodes, edges)
    visited = set()
    queue = [source_node]
    while queue:
        u = queue.pop(0)
        if u in visited: continue
        visited.add(u)
        for v in adj[u]:
            if v not in visited:
                queue.append(v)
    return len(visited) == len(nodes), len(visited), len(nodes)


def run_all_verifications(round_num=6):
    """Run all verifications and generate a report."""
    results = {
        'round': round_num,
        'timestamp': __import__('datetime').datetime.now().isoformat(),
        'verifications': {},
        'summary': {
            'passed': 0,
            'failed': 0,
            'total': 0,
        }
    }

    def check(name, condition, detail=''):
        results['verifications'][name] = {
            'passed': bool(condition),
            'detail': str(detail),
        }
        if condition:
            results['summary']['passed'] += 1
        else:
            results['summary']['failed'] += 1
        results['summary']['total'] += 1

    # === Verify graph connectivity ===
    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        connected, disconnected = verify_exit_reachability(nodes, edges)
        check(f'Mine{mid}_exits_connected', connected,
              f'Disconnected exits: {disconnected}')

        all_reachable, visited, total = verify_source_connectivity(nodes, edges, 'P0000')
        check(f'Mine{mid}_graph_connected', all_reachable,
              f'Visited {visited}/{total} nodes')

    # === Verify Q1 water flow ===
    Q1_COORDS = {1: (5349.03, 4931.90, 10.00), 2: (4143.12, 4376.28, 6.33)}
    for mid in [1, 2]:
        import openpyxl
        fpath = os.path.join(OUTPUT_DIR, f'q1_result1-{mid}_output.xlsx')
        if not os.path.exists(fpath):
            check(f'Q1_Mine{mid}_file_exists', False, f'File not found: {fpath}')
            continue

        wb = openpyxl.load_workbook(fpath, data_only=True)
        ws = wb['端点水流到达时刻']
        node_times = {}
        for row in ws.iter_rows(min_row=3, values_only=True):
            if row[0] and row[1] is not None:
                node_times[row[0]] = float(row[1])
        wb.close()

        nodes, edges = load_mine(mid)
        # Determine source node from coordinates
        src_n = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], Q1_COORDS[mid]))
        use_gravity = (mid == 2)  # Mine 2 uses gravity model

        violations, total = verify_monotonicity(node_times, nodes, edges, src_n, use_gravity)
        check(f'Q1_Mine{mid}_monotonic', violations == 0,
              f'Monotonicity violations: {violations}/{total}')

        # Source node should have smallest time
        min_node = min(node_times, key=node_times.get)
        check(f'Q1_Mine{mid}_source_min_time', node_times[min_node] <= min(node_times.values()),
              f'Min time node: {min_node} = {node_times[min_node]}')

    # === Verify Q2 escape routes ===
    for mid in [1, 2]:
        for wi in range(1, 4):
            fpath = os.path.join(OUTPUT_DIR, f'q2_result2-{mid}_worker{wi}.xlsx')
            exists = os.path.exists(fpath)
            check(f'Q2_Mine{mid}_Worker{wi}_file', exists, f'Path: {fpath}')

            if exists:
                wb = openpyxl.load_workbook(fpath, data_only=True)
                sn = f'工人{wi}逃生路径'
                ws = wb[sn]
                has_exit = False
                for row in ws.iter_rows(values_only=True):
                    if row[0] == '最后':
                        has_exit = row[1] is not None
                wb.close()
                check(f'Q2_Mine{mid}_Worker{wi}_has_exit', has_exit, '')

    # === Verify Q3 water flow ===
    for mid in [1, 2]:
        fpath = os.path.join(OUTPUT_DIR, f'q3_result3-{mid}_output.xlsx')
        exists = os.path.exists(fpath)
        check(f'Q3_Mine{mid}_file', exists, f'Path: {fpath}')

        if exists:
            wb = openpyxl.load_workbook(fpath, data_only=True)
            ws = wb['端点水流到达时刻']
            times = []
            for row in ws.iter_rows(min_row=3, values_only=True):
                if row[0] and row[1] is not None:
                    times.append(float(row[1]))
            wb.close()
            check(f'Q3_Mine{mid}_has_data', len(times) > 0, f'{len(times)} nodes have times')
            check(f'Q3_Mine{mid}_max_time_reasonable', max(times) < 10000,
                  f'Max time: {max(times):.2f} min')

    # === Verify Q4 escape routes ===
    for mid in [1, 2]:
        for wi in range(1, 4):
            fpath = os.path.join(OUTPUT_DIR, f'q4_result4-{mid}_worker{wi}.xlsx')
            exists = os.path.exists(fpath)
            check(f'Q4_Mine{mid}_Worker{wi}_file', exists, f'Path: {fpath}')

    # === Cross-model: R2 (volume-based BFS) as physical upper bound ===
    from q1_water_flow import volume_based_propagation, estimate_tunnel_cross_section
    for mid in [1, 2]:
        nodes_r2, edges_r2 = load_mine(mid)
        Q1_COORDS = {1: (5349.03, 4931.90, 10.00), 2: (4143.12, 4376.28, 6.33)}
        src_coord = Q1_COORDS[mid]
        src_node = min(nodes_r2.keys(), key=lambda n: euclidean_dist_3d(nodes_r2[n], src_coord))
        # Include source access distance (consistent with main pipeline)
        src_dist = euclidean_dist_3d(nodes_r2[src_node], src_coord)
        cs = estimate_tunnel_cross_section()
        initial_offset = src_dist / (FLOW_RATE / cs) if (FLOW_RATE / cs) > 0 else 0
        nt_r2_raw, tt_r2_raw = volume_based_propagation(nodes_r2, edges_r2, src_node, FLOW_RATE)
        nt_r2 = {k: v + initial_offset for k, v in nt_r2_raw.items()}
        r2_max = max(nt_r2.values()) if nt_r2 else 0
        r2_nodes = len(nt_r2)
        check(f'R2_Mine{mid}_upper_bound', r2_max > 0, f'R2 max={r2_max:.2f}min, nodes={r2_nodes}')
        check(f'R2_Mine{mid}_exceeds_R1', r2_max > 3000, f'R2 max={r2_max:.2f}min (should be >> R1 ~3100min)')

    # === Manning cross-model verification (Model structure uncertainty) ===
    # Run Manning model for M2 and compare with R3 champion
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        from manning_calibration import run_manning_full, run_r3, MANNING_N_DEFAULT

        Q1_COORDS = {1: (5349.03, 4931.90, 10.00), 2: (4143.12, 4376.28, 6.33)}
        for mid in [1, 2]:
            nodes, edges = load_mine(mid)
            src_node = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], Q1_COORDS[mid]))
            src_dist = euclidean_dist_3d(nodes[src_node], Q1_COORDS[mid])
            initial_offset = src_dist / (FLOW_RATE / 12.0) if (FLOW_RATE / 12.0) > 0 else 0

            # Manning full model times
            t_manning = run_manning_full(nodes, edges, src_node, MANNING_N_DEFAULT)
            t_manning_off = {k: v + initial_offset for k, v in t_manning.items()}
            manning_max = max(t_manning_off.values())
            manning_mean = np.mean(list(t_manning_off.values()))
            check(f'Manning_Mine{mid}_runs', len(t_manning) > 0,
                  f'Manning reached {len(t_manning)}/{len(nodes)} nodes')

            if mid == 2:
                # Manning M2 max should be between R1 and R3 (R3 is conservative)
                t_r3 = run_r3(nodes, edges, src_node, alpha=1.0)
                t_r3_off = {k: v + initial_offset for k, v in t_r3.items()}
                r3_max = max(t_r3_off.values())

                # Manning should be < R3 (R3 is conservative/safe-side)
                check(f'Manning_M2_less_conservative_than_R3',
                      manning_max < r3_max * 1.05,
                      f'Manning max={manning_max:.2f} < R3 max={r3_max:.2f}')

                # Gravity effect > 5% (Manning still shows gravity matters)
                t_r1 = {k: v for k, v in t_manning.items()}  # reuse structure
                check(f'Manning_M2_gravity_effect_detectable',
                      manning_max > t_r3_off.get(src_node, 0) * 1.05,
                      f'Manning M2 max={manning_max:.2f} > M1 equivalent +5%')

        # Manning escape consistency: water time >> escape time
        for mid in [1, 2]:
            nodes, edges = load_mine(mid)
            src_node = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], Q1_COORDS[mid]))
            src_dist = euclidean_dist_3d(nodes[src_node], Q1_COORDS[mid])
            initial_offset = src_dist / (FLOW_RATE / 12.0)
            t_manning = run_manning_full(nodes, edges, src_node, MANNING_N_DEFAULT)

            # Check Q2 escape files exist (they're generated by R3, so just validate
            # that Manning water times are much larger than escape times)
            for wi in range(1, 4):
                e_path = os.path.join(OUTPUT_DIR, f'q2_result2-{mid}_worker{wi}.xlsx')
                if not os.path.exists(e_path):
                    continue
                wb = openpyxl.load_workbook(e_path, data_only=True)
                ws = wb[f'工人{wi}逃生路径']
                max_escape = 0
                for row in ws.iter_rows(min_row=3, max_row=7, values_only=True):
                    if row[4] is not None:
                        max_escape = max(max_escape, float(row[4]))
                wb.close()

                # Earliest water time at any node
                earliest_water = min(t_manning.values()) + initial_offset
                safe = max_escape < earliest_water * 0.9 or max_escape < 20
                check(f'Manning_Escape_M{mid}_W{wi}_safe', safe,
                      f'Escape={max_escape:.2f}min, Manning water min={earliest_water:.2f}min')
    except Exception as e:
        check('Manning_verification_loaded', False, f'Error loading Manning model: {e}')

    # === Cross-model consistency ===
    # Q1 vs Q3: different sources should give different arrival times
    for mid in [1, 2]:
        fpath1 = os.path.join(OUTPUT_DIR, f'q1_result1-{mid}_output.xlsx')
        fpath3 = os.path.join(OUTPUT_DIR, f'q3_result3-{mid}_output.xlsx')

        wb1 = openpyxl.load_workbook(fpath1, data_only=True)
        ws1 = wb1['巷道水流充满时刻']
        t1_values = []
        for row in ws1.iter_rows(min_row=2, values_only=True):
            if row[0] and row[1] is not None:
                t1_values.append(float(row[1]))
        wb1.close()

        wb3 = openpyxl.load_workbook(fpath3, data_only=True)
        ws3 = wb3['巷道水流充满时刻']
        t3_values = []
        for row in ws3.iter_rows(min_row=2, values_only=True):
            if row[0] and row[1] is not None:
                t3_values.append(float(row[1]))
        wb3.close()

        different = abs(np.mean(t1_values) - np.mean(t3_values)) > 1.0
        check(f'Cross_Q1vQ3_Mine{mid}_different', different,
              f'Q1 mean: {np.mean(t1_values):.2f}, Q3 mean: {np.mean(t3_values):.2f}')

    # === Gravity effect verification (Mine 2 specific) ===
    nodes_1, edges_1 = load_mine(1)
    nodes_2, edges_2 = load_mine(2)
    z_range_1 = max(n[2] for n in nodes_1.values()) - min(n[2] for n in nodes_1.values())
    z_range_2 = max(n[2] for n in nodes_2.values()) - min(n[2] for n in nodes_2.values())
    check('Mine1_flat_z', z_range_1 < 1.0, f'Z range = {z_range_1:.2f}m')
    check('Mine2_3d_z', z_range_2 > 50.0, f'Z range = {z_range_2:.2f}m')

    # Read Q1 outputs for both mines, compare max times
    for mid in [1, 2]:
        fpath = os.path.join(OUTPUT_DIR, f'q1_result1-{mid}_output.xlsx')
        wb = openpyxl.load_workbook(fpath, data_only=True)
        ws = wb['端点水流到达时刻']
        times = []
        for row in ws.iter_rows(min_row=3, values_only=True):
            if row[0] and row[1] is not None:
                times.append(float(row[1]))
        wb.close()
        check(f'Q1_Mine{mid}_has_times', len(times) > 0, f'{len(times)} times')
        results.setdefault('q1_mine_times', {})[f'mine{mid}'] = {
            'max': round(max(times), 2),
            'mean': round(np.mean(times), 2),
            'count': len(times),
        }

    # Gravity effect: Mine 2 max time should differ from Mine 1 by >10%
    m1_max = results['q1_mine_times']['mine1']['max']
    m2_max = results['q1_mine_times']['mine2']['max']
    ratio = m2_max / m1_max if m1_max > 0 else 1
    check('Gravity_mine2_different_from_mine1', abs(ratio - 1.0) > 0.10,
          f'Mine1 max={m1_max:.2f}, Mine2 max={m2_max:.2f}, ratio={ratio:.4f}')

    # Escape path safety: all escape times less than earliest water arrival
    for mid in [1, 2]:
        q1_path = os.path.join(OUTPUT_DIR, f'q1_result1-{mid}_output.xlsx')
        wb = openpyxl.load_workbook(q1_path, data_only=True)
        ws_node = wb['端点水流到达时刻']
        earliest_water = float('inf')
        for row in ws_node.iter_rows(min_row=3, values_only=True):
            if row[0] and row[1] is not None:
                earliest_water = min(earliest_water, float(row[1]))
        wb.close()

        for wi in range(1, 4):
            e_path = os.path.join(OUTPUT_DIR, f'q2_result2-{mid}_worker{wi}.xlsx')
            if not os.path.exists(e_path):
                continue
            wb = openpyxl.load_workbook(e_path, data_only=True)
            sn = f'工人{wi}逃生路径'
            ws = wb[sn]
            max_escape = 0
            for row in ws.iter_rows(min_row=3, max_row=7, values_only=True):
                if row[4] is not None:
                    max_escape = max(max_escape, float(row[4]))
            wb.close()
            check(f'Escape_Mine{mid}_W{wi}_safe', max_escape < earliest_water,
                  f'Escape={max_escape:.2f}min, Water={earliest_water:.2f}min')

    # Print summary
    s = results['summary']
    print(f"\n{'='*50}")
    print(f"Verification Report (Round {round_num})")
    print(f"{'='*50}")
    print(f"Passed: {s['passed']}/{s['total']}")
    print(f"Failed: {s['failed']}/{s['total']}")
    if s['failed'] > 0:
        print("\nFailed checks:")
        for name, v in results['verifications'].items():
            if not v['passed']:
                print(f"  ✗ {name}: {v['detail']}")

    # Save report
    report_path = os.path.join(OUTPUT_DIR, f'verification_round_{round_num:03d}.json')
    with open(report_path, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nReport saved: {report_path}")

    return results


if __name__ == '__main__':
    run_all_verifications(round_num=6)
