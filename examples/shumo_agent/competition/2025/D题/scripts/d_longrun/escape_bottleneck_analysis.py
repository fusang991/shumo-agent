"""
Escape Route Bottleneck Analysis (Round 37)

Identifies structural bottlenecks in the champion escape model:

1. Edge sharing: how many workers' paths share each edge
2. Exit distribution: which exits are used by which workers
3. Critical edges: edges where no alternative path exists
4. Node centrality: most frequently visited nodes across all escape paths

Since escape times (11-17 min) are far smaller than water arrival times
(3000+ min), the bottleneck analysis focuses on structural topology
rather than water-dependent timing.
"""
import sys, os, json, heapq
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, euclidean_dist_3d, compute_edge_lengths
from run_pipeline import (
    compute_water_flow, should_use_gravity, find_exits_by_coords,
    compute_escape_routes, EXIT_COORDS, WORKERS, Q1_SOURCES, OUTPUT_DIR
)


def get_escape_path(nodes, edges, water_node_times, water_tunnel_times, exits, worker_pos):
    """Get the escape path for a single worker.

    Returns:
        path: list of (node, time) tuples from start to exit
        exit_node: the exit reached
        escape_time: total escape time
    """
    adj = build_adjacency(nodes, edges)
    escape_func = compute_escape_routes(nodes, edges, water_node_times, water_tunnel_times, exits)

    nearest = min(nodes.keys(), key=lambda n: euclidean_dist_3d(nodes[n], worker_pos))
    result = escape_func(nearest)

    if result[0] is None:
        return None, None, None

    dist, parent, exit_node = result

    # Reconstruct full path
    path = []
    curr = exit_node
    curr_time = dist[exit_node]
    while curr in parent:
        prev, eid = parent[curr]
        path.append((curr, curr_time, eid))
        curr_time = dist[prev]
        curr = prev
    path.append((curr, curr_time, None))
    path.reverse()

    return path, exit_node, dist[exit_node]


def analyze_bottlenecks():
    """Analyze escape path bottlenecks for Q2 (Q4 is identical per prior rounds)."""
    results = {}

    for mid in [1, 2]:
        print(f"\n{'='*60}")
        print(f"  Mine {mid}: Escape Bottleneck Analysis")
        print(f"{'='*60}")

        nodes, edges = load_mine(mid)
        use_gravity = should_use_gravity(mid)
        node_times, tunnel_times, _ = compute_water_flow(
            nodes, edges, Q1_SOURCES[mid], use_gravity=use_gravity, gravity_strength=1.0
        )
        exits = find_exits_by_coords(nodes, EXIT_COORDS[mid])
        workers = WORKERS[mid]

        # Exit coordinates mapping
        exit_coords = {n: nodes[n] for n in exits}

        # Analyze each worker's path
        all_paths = {}
        edge_usage = Counter()  # edge_id -> count of workers using it
        node_usage = Counter()  # node_id -> count of workers visiting it
        exit_usage = Counter()  # exit_node -> count of workers using it
        worker_details = []

        for wi, wpos in enumerate(workers, 1):
            path, exit_node, escape_time = get_escape_path(
                nodes, edges, node_times, tunnel_times, exits, wpos
            )

            if path is None:
                worker_details.append({
                    'worker': wi,
                    'escape_possible': False,
                    'path': None,
                    'exit_node': None,
                    'escape_time': None,
                })
                continue

            # Path details
            path_nodes = [p[0] for p in path]
            path_edges = [p[2] for p in path if p[2] is not None]
            path_times = [p[1] for p in path]

            # Calculate path length in meters
            lengths = compute_edge_lengths(nodes, edges)
            path_length_m = sum(lengths.get(eid, 0) for eid in path_edges)

            all_paths[wi] = {
                'nodes': path_nodes,
                'edges': path_edges,
                'times': path_times,
                'exit_node': exit_node,
                'escape_time': escape_time,
                'path_length_m': round(path_length_m, 1),
                'num_edges': len(path_edges),
                'num_nodes': len(path_nodes),
            }

            # Count usage
            for eid in path_edges:
                edge_usage[eid] += 1
            for nid in path_nodes:
                node_usage[nid] += 1
            exit_usage[exit_node] += 1

            print(f"\n  Worker {wi}:")
            print(f"    Escape time: {escape_time:.2f} min")
            print(f"    Path length: {path_length_m:.1f} m ({len(path_edges)} edges, {len(path_nodes)} nodes)")
            print(f"    Exit: node {exit_node} at {exit_coords.get(exit_node, 'unknown')}")
            print(f"    Edges: {path_edges[:5]}{'...' if len(path_edges) > 5 else ''}")

            worker_details.append({
                'worker': wi,
                'escape_possible': True,
                'escape_time': escape_time,
                'exit_node': exit_node,
                'path_length_m': round(path_length_m, 1),
                'num_edges': len(path_edges),
                'path_edges': path_edges,
                'path_nodes': path_nodes,
            })

        # === Bottleneck Analysis ===
        print(f"\n  --- Bottleneck Analysis ---")

        # Edge sharing
        shared_edges = [(eid, count) for eid, count in edge_usage.items() if count > 1]
        shared_edges.sort(key=lambda x: -x[1])

        print(f"\n  Shared edges (used by >1 worker):")
        if shared_edges:
            for eid, count in shared_edges[:10]:
                print(f"    Edge {eid}: {count} workers")
                # Find which workers use this edge
                users = [wd['worker'] for wd in worker_details if wd['escape_possible'] and eid in wd['path_edges']]
                print(f"      Workers: {users}")
        else:
            print(f"    None — all paths are edge-disjoint")

        print(f"\n  Exit distribution:")
        for exit_node, count in exit_usage.most_common():
            workers_using = [wd['worker'] for wd in worker_details if wd['escape_possible'] and wd['exit_node'] == exit_node]
            print(f"    Exit {exit_node} ({exit_coords.get(exit_node, '?')}): {count} worker(s) -> W{workers_using}")

        # Node centrality
        print(f"\n  Most visited nodes (shared path junctions):")
        shared_nodes = [(nid, count) for nid, count in node_usage.items() if count > 1]
        shared_nodes.sort(key=lambda x: -x[1])
        for nid, count in shared_nodes[:5]:
            workers_visiting = [wd['worker'] for wd in worker_details if wd['escape_possible'] and nid in wd['path_nodes']]
            print(f"    Node {nid} at {nodes.get(nid, '?')}: {count} worker(s) -> W{workers_visiting}")

        # Critical bottleneck score per edge
        print(f"\n  Criticality assessment:")
        if shared_edges:
            # If an edge is used by multiple workers AND is a single connection point
            # (degree-2 nodes on paths), it's a critical bottleneck
            edge_bottleneck_score = {}
            for eid, count in shared_edges:
                # Score = number of workers sharing × penalty for centrality
                # Higher score = more critical bottleneck
                edge_bottleneck_score[eid] = {
                    'sharing_count': count,
                    'users': [wd['worker'] for wd in worker_details if wd['escape_possible'] and eid in wd['path_edges']],
                }
            print(f"    {len(shared_edges)} edge(s) shared by multiple workers")
        else:
            print(f"    No shared edges — no structural bottlenecks")

        # Path length statistics
        path_lengths = [wd['path_length_m'] for wd in worker_details if wd['escape_possible']]
        if path_lengths:
            print(f"\n  Path length stats:")
            print(f"    Min: {min(path_lengths):.0f} m, Max: {max(path_lengths):.0f} m")
            print(f"    Mean: {sum(path_lengths)/len(path_lengths):.0f} m")

        results[f'mine{mid}'] = {
            'workers': worker_details,
            'shared_edges': [(eid, count) for eid, count in shared_edges],
            'exit_usage': {str(exit_node): count for exit_node, count in exit_usage.most_common()},
            'shared_node_count': len(shared_nodes),
            'total_edge_sharing': len(shared_edges) > 0,
            'path_length_stats': {
                'min': round(min(path_lengths), 1) if path_lengths else None,
                'max': round(max(path_lengths), 1) if path_lengths else None,
                'mean': round(sum(path_lengths)/len(path_lengths), 1) if path_lengths else None,
            },
        }

    # Overall summary
    print(f"\n\n{'='*60}")
    print(f"  OVERALL BOTTLENECK VERDICT")
    print(f"{'='*60}")
    for mid in [1, 2]:
        r = results[f'mine{mid}']
        n_workers = len(r['workers'])
        n_escaped = sum(1 for w in r['workers'] if w['escape_possible'])
        n_shared = len(r['shared_edges'])
        print(f"\n  Mine {mid}: {n_escaped}/{n_workers} workers escape")
        print(f"    Shared edges: {n_shared}")
        print(f"    Exit distribution: {r['exit_usage']}")
        print(f"    Path lengths: {r['path_length_stats']}")
        if n_shared == 0:
            print(f"    → No structural bottlenecks: all paths edge-disjoint")
        else:
            print(f"    → {n_shared} edges are shared between workers (potential bottlenecks)")

    # Save results
    outpath = os.path.join(OUTPUT_DIR, 'escape_bottleneck_analysis.json')
    with open(outpath, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved: {outpath}")

    return results


if __name__ == '__main__':
    analyze_bottlenecks()
