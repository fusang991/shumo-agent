"""
Notification Delay Sensitivity Analysis (Round 35)

Sweeps the notification delay parameter to find:
1. Critical delay where first worker becomes trapped
2. How escape time changes with delay
3. Which worker is the most vulnerable to delayed notification

The problem states a 1-minute notification delay. This analysis explores
whether the escape conclusion holds under longer delays, and quantifies
the safety margin in terms of response time.

Uses the champion escape model (run_pipeline.py logic):
- Time-dependent Dijkstra with dynamic water depth
- Problem-stated walking speeds (4/1/2 m/s)
- 0.3m depth threshold for walkability
"""
import sys, os, heapq, json, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, euclidean_dist_3d, compute_edge_lengths
from run_pipeline import (
    compute_water_flow, should_use_gravity, find_exits_by_coords,
    EXIT_COORDS, WORKERS, Q1_SOURCES, OUTPUT_DIR, BASE, TUNNEL_HEIGHT,
    DEPTH_THRESHOLD, SPEED_DRY, SPEED_AGAINST, SPEED_WITH, get_water_depth,
    get_edge_water_entry_time
)

# Delays to test (minutes)
DELAYS = [0, 0.5, 1, 2, 3, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240, 300]


def compute_escape_with_delay(nodes, edges, water_node_times, water_tunnel_times,
                               exits, notification_delay, worker_start_node):
    """Time-dependent Dijkstra with configurable notification delay.

    Workers start escaping at t=notification_delay.
    Water depth is evaluated at the time the worker would traverse each edge.
    """
    adj = build_adjacency(nodes, edges)
    lengths = compute_edge_lengths(nodes, edges)

    dist = {n: float('inf') for n in nodes}
    parent = {}
    dist[worker_start_node] = notification_delay  # start at delay time
    pq = [(notification_delay, worker_start_node)]

    while pq:
        t, u = heapq.heappop(pq)
        if t > dist[u]:
            continue
        if u in exits:
            return dist, parent, u

        for v, info in adj[u].items():
            eid = info['edge_id']
            L = lengths.get(eid, info['length'])

            entry_time, flow_dir, t1, t2 = get_edge_water_entry_time(
                eid, u, v, water_node_times
            )
            fill_time = water_tunnel_times.get(eid, float('inf'))

            # Water depth at the time we would enter this edge
            depth = get_water_depth(t, entry_time, fill_time)

            # Determine walking speed
            if depth <= 0.0:
                speed = SPEED_DRY
            elif depth <= DEPTH_THRESHOLD:
                if t1 <= t2:
                    speed = SPEED_WITH  # walking with flow
                else:
                    speed = SPEED_AGAINST  # walking against flow
            else:
                continue  # depth > 0.3m — blocked

            travel_time = L / speed
            arrival = t + travel_time

            # Mid-traversal safety check: depth might exceed 0.3m during traversal
            mid_time = t + travel_time / 2
            mid_depth = get_water_depth(mid_time, entry_time, fill_time)
            if mid_depth > DEPTH_THRESHOLD:
                continue

            if arrival < dist[v]:
                dist[v] = arrival
                parent[v] = (u, eid)
                heapq.heappush(pq, (arrival, v))

    return None, None, None


def run_delay_sweep():
    """Run notification delay sensitivity for all mines, workers, Q2 and Q4."""
    all_results = {}
    critical_delays = {'q2': {}, 'q4': {}}

    for scenario_name, use_q3 in [('Q2', False), ('Q4', True)]:
        print(f"\n{'='*60}")
        print(f"  {scenario_name}: Notification Delay Sensitivity")
        print(f"{'='*60}")

        scenario_results = {}

        for mid in [1, 2]:
            nodes, edges = load_mine(mid)
            use_gravity = should_use_gravity(mid)

            # Get water flow data
            if use_q3:
                # Q4 uses Q3 dual-source water
                from run_pipeline import compute_dual_source_flow, Q3_SOURCES, Q3_B_DELAY
                source_a = Q1_SOURCES[mid]
                source_b = Q3_SOURCES[mid]
                b_delay = Q3_B_DELAY[mid]
                node_times, tunnel_times = compute_dual_source_flow(
                    nodes, edges, source_a, source_b, b_delay,
                    use_gravity=use_gravity, gravity_strength=1.0
                )
            else:
                node_times, tunnel_times, _ = compute_water_flow(
                    nodes, edges, Q1_SOURCES[mid],
                    use_gravity=use_gravity, gravity_strength=1.0
                )

            exits = find_exits_by_coords(nodes, EXIT_COORDS[mid])
            workers = WORKERS[mid]

            mine_results = []

            for wi, wpos in enumerate(workers, 1):
                nearest, _ = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], wpos)), \
                             min(euclidean_dist_3d(nodes[n], wpos) for n in nodes)
                # Proper nearest node calculation
                nearest_node = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], wpos))

                worker_delays = {}
                first_trapped = None

                for delay in DELAYS:
                    result = compute_escape_with_delay(
                        nodes, edges, node_times, tunnel_times,
                        exits, delay, nearest_node
                    )

                    if result[0] is not None:
                        dist, parent, exit_node = result
                        escape_time = dist[exit_node]
                        worker_delays[delay] = {
                            'escape_possible': True,
                            'escape_time': round(escape_time, 2),
                            'exit_node': exit_node,
                        }
                    else:
                        worker_delays[delay] = {
                            'escape_possible': False,
                            'escape_time': None,
                            'exit_node': None,
                        }
                        if first_trapped is None:
                            first_trapped = delay

                # Find critical delay: the delay where worker first becomes trapped
                # For delays up to the first trapped, all higher delays are also trapped
                # If never trapped, critical_delay = 'never'
                delays_tested = sorted(worker_delays.keys())
                critical_delay = None
                for d in sorted(DELAYS):
                    if not worker_delays[d]['escape_possible']:
                        critical_delay = d
                        break

                if critical_delay is None:
                    critical_delay = f">{max(DELAYS)}"

                baseline = worker_delays[1]  # 1 min = problem-stated delay

                print(f"\n  Mine {mid}, Worker {wi}:")
                print(f"    Critical delay: {critical_delay} min")
                print(f"    Baseline (1 min): escape={baseline['escape_possible']}, "
                      f"time={baseline['escape_time']} min")

                # Show key data points
                for d in [0, 1, 5, 10, 15, 30, 60, 120, 180, 300]:
                    if d in worker_delays:
                        wd = worker_delays[d]
                        status = "OK" if wd['escape_possible'] else "TRAPPED"
                        t_str = f"{wd['escape_time']:.2f}min" if wd['escape_time'] else "-"
                        print(f"    delay={d:3d}min: {status:8s}, escape={t_str}")

                mine_results.append({
                    'mine': mid,
                    'worker': wi,
                    'position': list(wpos),
                    'critical_delay_min': critical_delay,
                    'by_delay': {str(d): v for d, v in worker_delays.items()},
                })

            scenario_results[f'mine{mid}'] = mine_results

        # Determine critical delays for this scenario
        all_results[scenario_name.lower()] = scenario_results

    # Overall summary
    print(f"\n\n{'='*60}")
    print(f"  OVERALL SUMMARY: Notification Delay Sensitivity")
    print(f"{'='*60}")

    for scenario in ['q2', 'q4']:
        print(f"\n  {scenario.upper()}:")
        for mid in [1, 2]:
            for worker_result in all_results[scenario][f'mine{mid}']:
                cd = worker_result['critical_delay_min']
                print(f"    M{mid} W{worker_result['worker']}: critical delay = {cd} min")

    # Save results
    outpath = os.path.join(OUTPUT_DIR, 'notification_delay_sensitivity.json')
    with open(outpath, 'w') as f:
        json.dump(all_results, f, indent=2)
    print(f"\nResults saved: {outpath}")

    return all_results


if __name__ == '__main__':
    run_delay_sweep()
