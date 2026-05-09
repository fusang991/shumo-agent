"""
Exit Blocking Scenario Analysis (Block 18, Round 48).

Purpose:
  All workers in both mines use Exit 1 (P0393) as their optimal exit.
  This script tests the "what if Exit 1 is blocked?" scenario by:
  1. Removing Exit 1 from the exit set (leaving only Exit 2)
  2. Recomputing escape paths and times for all 6 workers
  3. Quantifying the time penalty vs the primary (both exits) scenario
  4. Determining if any worker would be trapped if Exit 1 is blocked

This does NOT change any frozen model — it is a practical emergency
planning scenario that quantifies the robustness of the escape network.
"""
import sys, os, heapq, json, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, build_adjacency, euclidean_dist_3d
from run_pipeline import (
    compute_water_flow, compute_escape_routes, find_exits_by_coords,
    find_nearest_node, WORKERS, EXIT_COORDS, Q1_SOURCES,
)

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'outputs', 'd_longrun')
OUTPUT_DIR = BASE


def run_exit_blocking_scenario():
    """Run exit blocking analysis for both mines."""
    print("=" * 70)
    print("Exit Blocking Scenario Analysis")
    print("=" * 70)

    results = {
        "mines": {},
        "summary": {},
    }

    all_workers_data = []
    max_penalty_e1_blocked = 0
    max_penalty_e2_blocked = 0
    worst_worker_e1 = None
    worst_worker_e2 = None

    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        all_exit_coords = EXIT_COORDS[mid]
        all_exit_nodes = find_exits_by_coords(nodes, all_exit_coords)

        # Identify specific exit nodes
        exit_nodes = {}
        for i, ecoord in enumerate(all_exit_coords, 1):
            enode, _ = find_nearest_node(nodes, ecoord)
            exit_nodes[i] = enode

        use_gravity = (mid == 2)

        print(f"\n--- Mine {mid} ---")
        print(f"  Exit 1: {exit_nodes.get(1, '?')}")
        print(f"  Exit 2: {exit_nodes.get(2, '?')}")

        # Compute water arrival times from Q1 source
        nt, tt, src_node = compute_water_flow(nodes, edges, Q1_SOURCES[mid], use_gravity, 1.0)

        # Scenario A: Both exits available
        escape_both_func = compute_escape_routes(nodes, edges, nt, tt, all_exit_nodes)

        # Scenario B: Only Exit 2 (Exit 1 blocked)
        exit2_nodes = {exit_nodes[2]} if 2 in exit_nodes else set()
        escape_e2_func = compute_escape_routes(nodes, edges, nt, tt, exit2_nodes)

        # Scenario C: Only Exit 1 (Exit 2 blocked) — for comparison
        exit1_nodes = {exit_nodes[1]} if 1 in exit_nodes else set()
        escape_e1_func = compute_escape_routes(nodes, edges, nt, tt, exit1_nodes)

        mine_workers = []
        for wi, wpos in enumerate(WORKERS[mid], 1):
            wn, wd = find_nearest_node(nodes, wpos)

            # Both exits
            dist_both, _, exit_node_both = escape_both_func(wn)
            safe_both = dist_both is not None and exit_node_both is not None
            time_both = dist_both.get(exit_node_both, None) if safe_both else None

            # Exit 1 blocked → only Exit 2
            dist_e2, _, exit_node_e2 = escape_e2_func(wn)
            safe_e2 = dist_e2 is not None and exit_node_e2 is not None
            time_e2 = dist_e2.get(exit_node_e2, None) if safe_e2 else None

            # Exit 2 blocked → only Exit 1
            dist_e1, _, exit_node_e1 = escape_e1_func(wn)
            safe_e1 = dist_e1 is not None and exit_node_e1 is not None
            time_e1 = dist_e1.get(exit_node_e1, None) if safe_e1 else None

            penalty_e1_blocked = round(time_e2 - time_both, 2) if (time_e2 and time_both) else None
            penalty_e2_blocked = round(time_e1 - time_both, 2) if (time_e1 and time_both) else None

            if penalty_e1_blocked and penalty_e1_blocked > max_penalty_e1_blocked:
                max_penalty_e1_blocked = penalty_e1_blocked
                worst_worker_e1 = f"M{mid} W{wi}"
            if penalty_e2_blocked and penalty_e2_blocked > max_penalty_e2_blocked:
                max_penalty_e2_blocked = penalty_e2_blocked
                worst_worker_e2 = f"M{mid} W{wi}"

            wdata = {
                "mine": mid,
                "worker": wi,
                "position": [round(v, 2) for v in wpos],
                "both_exits": {
                    "safe": safe_both,
                    "exit_node": str(exit_node_both) if exit_node_both else None,
                    "escape_time_min": round(time_both, 2) if time_both else None,
                },
                "exit1_blocked": {
                    "safe": safe_e2,
                    "exit_node": str(exit_node_e2) if exit_node_e2 else None,
                    "escape_time_min": round(time_e2, 2) if time_e2 else None,
                    "time_penalty_min": penalty_e1_blocked,
                },
                "exit2_blocked": {
                    "safe": safe_e1,
                    "exit_node": str(exit_node_e1) if exit_node_e1 else None,
                    "escape_time_min": round(time_e1, 2) if time_e1 else None,
                    "time_penalty_min": penalty_e2_blocked,
                },
            }
            mine_workers.append(wdata)
            all_workers_data.append(wdata)

            # Print
            both_str = f"safe={safe_both}, time={time_both:.2f}min exit={exit_node_both}" if safe_both else "UNSAFE"
            e1b_str = f"safe={safe_e2}, time={time_e2:.2f}min, penalty={penalty_e1_blocked}min" if safe_e2 else "TRAPPED!"
            e2b_str = f"safe={safe_e1}, time={time_e1:.2f}min, penalty={penalty_e2_blocked}min" if safe_e1 else "TRAPPED!"
            print(f"  W{wi}:")
            print(f"    Both exits: {both_str}")
            print(f"    Exit1 blocked: {e1b_str}")
            print(f"    Exit2 blocked: {e2b_str}")

        # Mine-level summary
        all_safe_both = all(w["both_exits"]["safe"] for w in mine_workers)
        all_safe_e1_blocked = all(w["exit1_blocked"]["safe"] for w in mine_workers)
        all_safe_e2_blocked = all(w["exit2_blocked"]["safe"] for w in mine_workers)

        results["mines"][f"mine{mid}"] = {
            "exit_nodes": {str(k): str(v) for k, v in exit_nodes.items()},
            "workers": mine_workers,
            "all_safe_both": all_safe_both,
            "all_safe_exit1_blocked": all_safe_e1_blocked,
            "all_safe_exit2_blocked": all_safe_e2_blocked,
        }

        print(f"\n  --- Mine {mid} Summary ---")
        print(f"  Both exits: {'ALL SAFE ✓' if all_safe_both else 'SOME FAILURES ✗'}")
        print(f"  Exit 1 blocked: {'ALL SAFE ✓' if all_safe_e1_blocked else 'SOME FAILURES ✗'}")
        print(f"  Exit 2 blocked: {'ALL SAFE ✓' if all_safe_e2_blocked else 'SOME FAILURES ✗'}")

    # === Aggregate summary ===
    print(f"\n{'='*70}")
    print("AGGREGATE RESULTS")
    print(f"{'='*70}")

    # Print table
    header = f"{'Worker':<12} {'Both(min)':<12} {'E1 blocked':<16} {'E1 penalty':<12} {'E2 blocked':<16} {'E2 penalty':<12}"
    print(header)
    print("-" * 80)
    for w in all_workers_data:
        b = w["both_exits"]
        e1 = w["exit1_blocked"]
        e2 = w["exit2_blocked"]
        print(f"M{w['mine']} W{w['worker']:<3} {b['escape_time_min']:<12.2f} "
              f"{e1['escape_time_min'] if e1['safe'] else 'TRAPPED!':<16} "
              f"{e1['time_penalty_min'] if e1['time_penalty_min'] is not None else 'N/A':<12} "
              f"{e2['escape_time_min'] if e2['safe'] else 'TRAPPED!':<16} "
              f"{e2['time_penalty_min'] if e2['time_penalty_min'] is not None else 'N/A':<12}")

    # Global summary
    all_both_safe = all(results["mines"][f"mine{mid}"]["all_safe_both"] for mid in [1, 2])
    all_e1_blocked_safe = all(results["mines"][f"mine{mid}"]["all_safe_exit1_blocked"] for mid in [1, 2])
    all_e2_blocked_safe = all(results["mines"][f"mine{mid}"]["all_safe_exit2_blocked"] for mid in [1, 2])

    results["summary"] = {
        "both_exits_all_safe": all_both_safe,
        "exit1_blocked_all_safe": all_e1_blocked_safe,
        "exit2_blocked_all_safe": all_e2_blocked_safe,
        "max_penalty_exit1_blocked_min": round(max_penalty_e1_blocked, 2),
        "worst_worker_exit1_blocked": worst_worker_e1,
        "max_penalty_exit2_blocked_min": round(max_penalty_e2_blocked, 2),
        "worst_worker_exit2_blocked": worst_worker_e2,
    }

    # Conclusion
    conclusion_parts = []
    if all_e1_blocked_safe:
        conclusion_parts.append("All 6 workers can safely evacuate via Exit 2 if Exit 1 is blocked")
    else:
        conclusion_parts.append("WARNING: some workers cannot evacuate if Exit 1 is blocked")

    if all_e2_blocked_safe:
        conclusion_parts.append("All 6 workers can safely evacuate via Exit 1 if Exit 2 is blocked")
    else:
        conclusion_parts.append("WARNING: some workers cannot evacuate if Exit 2 is blocked")

    conclusion_parts.append(
        f"Max time penalty from exit blocking: "
        f"Exit1 blocked={max_penalty_e1_blocked:.2f}min ({worst_worker_e1}), "
        f"Exit2 blocked={max_penalty_e2_blocked:.2f}min ({worst_worker_e2})"
    )
    results["summary"]["conclusion"] = "; ".join(conclusion_parts)

    print(f"\n--- Final Summary ---")
    print(f"Both exits: {'ALL SAFE ✓' if all_both_safe else 'SOME FAILURES ✗'}")
    print(f"Exit 1 blocked: {'ALL SAFE ✓' if all_e1_blocked_safe else 'SOME FAILURES ✗'}")
    print(f"Exit 2 blocked: {'ALL SAFE ✓' if all_e2_blocked_safe else 'SOME FAILURES ✗'}")
    print(f"Max penalty (Exit 1 blocked): {max_penalty_e1_blocked:.2f} min ({worst_worker_e1})")
    print(f"Max penalty (Exit 2 blocked): {max_penalty_e2_blocked:.2f} min ({worst_worker_e2})")
    print(f"\nConclusion: {results['summary']['conclusion']}")

    # Save
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, 'exit_blocking_analysis.json')
    with open(out_path, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved: {out_path}")

    return results


if __name__ == '__main__':
    run_exit_blocking_scenario()
