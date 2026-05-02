"""
Manning-based α Physical Calibration for D题 R3 Gravity Model (Round 26).

Purpose:
  The R3 gravity model for 3D mines (M2) uses α=1.0 as geometric default.
  This script implements Manning open-channel flow as a physical reference,
  quantifies the structural difference between R3 and Manning, and determines
  whether α should be recalibrated.

Key physics:
  Manning: v = (1/n) · R^(2/3) · S^(1/2)
  - Downhill: gravity assist, velocity increases with sqrt(slope)
  - Uphill: pressure-driven, velocity decreases with slope
  - R3 uses effective-distance heuristic; Manning uses physical velocity

Tunnel geometry: 4m × 3m rectangular → A=12m², R=12/14≈0.857m
Manning's n for rock tunnels: 0.030 (smooth) to 0.050 (rough), default 0.040
"""
import numpy as np
import json, os, sys, heapq
from collections import OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_reader import load_mine, compute_edge_lengths, build_adjacency, euclidean_dist_3d

# ── Physical constants ──
TUNNEL_WIDTH = 4.0
TUNNEL_HEIGHT = 3.0
CROSS_SECTION = TUNNEL_WIDTH * TUNNEL_HEIGHT       # 12 m²
WETTED_PERIMETER = 2 * (TUNNEL_WIDTH + TUNNEL_HEIGHT)  # 14 m
HYDRAULIC_RADIUS = CROSS_SECTION / WETTED_PERIMETER  # 0.857 m
FLOW_RATE = 30.0                                    # m³/min
BASE_VELOCITY = FLOW_RATE / CROSS_SECTION            # 2.5 m/min
MANNING_N_DEFAULT = 0.040
REF_SLOPE = 0.01  # 1:100, reference for R3 normalization


def manning_velocity(slope, n=MANNING_N_DEFAULT, R=HYDRAULIC_RADIUS):
    """Manning open-channel flow velocity (m/min)."""
    if slope <= 1e-8:
        return BASE_VELOCITY
    v_ms = (1.0 / n) * (R ** (2.0/3.0)) * (slope ** 0.5)
    return max(v_ms * 60.0, BASE_VELOCITY)  # min = base velocity


def find_nearest(nodes, coord):
    min_d, best = float('inf'), None
    for nid, c in nodes.items():
        d = euclidean_dist_3d(c, coord)
        if d < min_d:
            min_d, best = d, nid
    return best, min_d


def compute_edge_slopes(nodes, edges):
    """Compute per-edge slope, dz, and length."""
    elen = compute_edge_lengths(nodes, edges)
    slopes, dzs = {}, {}
    for eid, n1, n2 in edges:
        if n1 not in nodes or n2 not in nodes or eid not in elen:
            continue
        L = elen[eid]
        dz = nodes[n2][2] - nodes[n1][2]
        slopes[eid] = abs(dz) / L if L > 0.1 else 0.0
        dzs[eid] = dz
    return slopes, dzs, elen


# ── Models ──

def run_r1(nodes, edges, source_node):
    """R1: Constant velocity Dijkstra (no gravity)."""
    adj = build_adjacency(nodes, edges)
    elen = compute_edge_lengths(nodes, edges)
    dist = {n: float('inf') for n in nodes}
    dist[source_node] = 0.0
    pq = [(0.0, source_node)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]: continue
        for v, info in adj[u].items():
            nd = d + info['length']
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))
    return {n: d / BASE_VELOCITY for n, d in dist.items() if d < float('inf')}


def run_r3(nodes, edges, source_node, alpha=1.0):
    """R3: Dijkstra with gravity-modified effective distance."""
    adj = build_adjacency(nodes, edges)
    dist = {n: float('inf') for n in nodes}
    dist[source_node] = 0.0
    pq = [(0.0, source_node)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]: continue
        for v, info in adj[u].items():
            L = info['length']
            dz = nodes[v][2] - nodes[u][2]
            if L < 0.1 or abs(dz) < 0.01:
                eff = L
            elif dz < 0:  # downhill
                s = abs(dz) / L
                speedup = max(1.0, alpha * (s / REF_SLOPE) ** 0.5)
                eff = L / speedup
            else:  # uphill
                s = dz / L
                eff = L * min(3.0, 1.0 + alpha * (s / REF_SLOPE))
            nd = d + eff
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))
    return {n: d / BASE_VELOCITY for n, d in dist.items() if d < float('inf')}


def run_manning_full(nodes, edges, source_node, n=MANNING_N_DEFAULT):
    """Full Manning model: Manning velocity on ALL non-flat edges.

    Downhill: Manning velocity (faster, sqrt-slope scaling).
    Uphill: resisted velocity (base / resistance factor).
    Flat: base velocity.
    """
    adj = build_adjacency(nodes, edges)
    elen = compute_edge_lengths(nodes, edges)

    dist = {n: float('inf') for n in nodes}
    dist[source_node] = 0.0
    pq = [(0.0, source_node)]

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]: continue
        for v, info in adj[u].items():
            L = info['length']
            dz = nodes[v][2] - nodes[u][2]

            if L < 0.1 or abs(dz) < 0.01:
                travel = L / BASE_VELOCITY
            elif dz < 0:  # downhill — Manning open-channel
                s = abs(dz) / L
                v_man = manning_velocity(s, n)
                travel = L / v_man
            else:  # uphill — pressure-drive, resisted
                s = dz / L
                # Resistance factor: higher slope = slower
                # Physical: effective head = pressure_head - elevation_head
                # Simplified: v_eff = BASE_VELOCITY * max(0.15, 1 - s/0.03)
                v_eff = BASE_VELOCITY * max(0.15, 1.0 - s / 0.03)
                travel = L / v_eff

            nd = d + travel
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))

    return {n: d for n, d in dist.items() if d < float('inf')}


def run_manning_downhill_only(nodes, edges, source_node, n=MANNING_N_DEFAULT):
    """Manning model with downhill-only correction.

    For nodes reachable via purely downhill paths, Manning velocity applies.
    For paths involving uphill segments, the model still uses base velocity
    (conservative assumption for uphill). This isolates the downhill effect.
    """
    adj = build_adjacency(nodes, edges)
    elen = compute_edge_lengths(nodes, edges)

    # Track whether path from source has involved uphill travel
    dist = {n: float('inf') for n in nodes}
    dist[source_node] = 0.0
    has_uphill = {n: False for n in nodes}
    pq = [(0.0, source_node)]

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]: continue
        for v, info in adj[u].items():
            L = info['length']
            dz = nodes[v][2] - nodes[u][2]

            uphill_so_far = has_uphill[u]

            if L < 0.1 or abs(dz) < 0.01:
                travel = L / BASE_VELOCITY
                is_uphill = uphill_so_far
            elif dz < 0:  # downhill
                s = abs(dz) / L
                v_man = manning_velocity(s, n)
                travel = L / v_man
                is_uphill = uphill_so_far  # still clean
            else:  # uphill
                travel = L / BASE_VELOCITY
                is_uphill = True  # this path has uphill

            nd = d + travel
            if nd < dist[v] or (abs(nd - dist[v]) < 1e-6 and not is_uphill and has_uphill[v]):
                dist[v] = nd
                has_uphill[v] = is_uphill
                heapq.heappush(pq, (nd, v))

    return {n: d for n, d in dist.items() if d < float('inf')}


# ── Analysis ──

def analyze_slope_distribution(mine_id):
    """Detailed slope analysis for a mine."""
    nodes, edges = load_mine(mine_id)
    slopes, dzs, elen = compute_edge_slopes(nodes, edges)

    s_arr = np.array(list(slopes.values()))
    dz_arr = np.array(list(dzs.values()))

    n_down = int((dz_arr < 0).sum())
    n_up = int((dz_arr > 0).sum())
    n_flat = int((dz_arr == 0).sum())
    total = len(s_arr)

    result = {
        "mine_id": mine_id,
        "edges": total,
        "mean_slope": round(float(np.mean(s_arr)), 6),
        "median_slope": round(float(np.median(s_arr)), 6),
        "max_slope": round(float(np.max(s_arr)), 6),
        "p95_slope": round(float(np.percentile(s_arr, 95)), 6),
        "p99_slope": round(float(np.percentile(s_arr, 99)), 6),
        "downhill_pct": round(n_down / total * 100, 1),
        "uphill_pct": round(n_up / total * 100, 1),
        "flat_pct": round(n_flat / total * 100, 1),
    }

    categories = [
        ("flat", lambda s: s == 0),
        ("gentle_0_0.1%", lambda s: 0 < s <= 0.001),
        ("moderate_0.1_1%", lambda s: 0.001 < s <= 0.01),
        ("steep_1_5%", lambda s: 0.01 < s <= 0.05),
        ("very_steep>5%", lambda s: s > 0.05),
    ]
    for name, cond in categories:
        pct = sum(cond(s) for s in s_arr) / total * 100
        result[name + "_pct"] = round(pct, 1)

    # Manning velocity for representative slopes
    for label, s_val in [("s0.001", 0.001), ("s0.01", 0.01),
                          ("s0.05", 0.05), ("s0.10", 0.10)]:
        v_man = manning_velocity(s_val)
        result[f"Manning_velocity_{label}_m_min"] = round(v_man, 1)
        result[f"speedup_vs_base_{label}"] = round(v_man / BASE_VELOCITY, 1)

    return result


def compare_models(mine_id, source_coord, n=MANNING_N_DEFAULT):
    """Full comparison of R1, R3 (α=0..2), Manning models."""
    nodes, edges = load_mine(mine_id)
    src_node, src_dist = find_nearest(nodes, source_coord)

    results = {
        "mine_id": mine_id,
        "source_node": str(src_node),
        "source_distance_m": round(src_dist, 2),
        "n_manning": n,
        "models": {}, "calibration": {}
    }

    # R1
    t_r1 = run_r1(nodes, edges, src_node)
    results["models"]["R1"] = {
        "max_min": round(max(t_r1.values()), 2),
        "mean_min": round(float(np.mean(list(t_r1.values()))), 2),
        "nodes": len(t_r1)
    }

    # Manning (full)
    t_mf = run_manning_full(nodes, edges, src_node, n)
    results["models"]["Manning_full"] = {
        "max_min": round(max(t_mf.values()), 2),
        "mean_min": round(float(np.mean(list(t_mf.values()))), 2),
        "nodes": len(t_mf),
        "vs_R1_max_ratio": round(max(t_mf.values()) / max(t_r1.values()), 4),
    }

    # Manning (downhill only)
    t_md = run_manning_downhill_only(nodes, edges, src_node, n)
    results["models"]["Manning_downhill"] = {
        "max_min": round(max(t_md.values()), 2),
        "mean_min": round(float(np.mean(list(t_md.values()))), 2),
        "nodes": len(t_md),
        "vs_R1_max_ratio": round(max(t_md.values()) / max(t_r1.values()), 4),
    }

    # R3 with various α
    common = set(t_r1.keys()) & set(t_mf.keys()) & set(t_md.keys())
    for a in [0.0, 0.5, 1.0, 1.5, 2.0]:
        t_a = run_r3(nodes, edges, src_node, alpha=a)
        common &= set(t_a.keys())
        results["models"][f"R3_α={a}"] = {
            "max_min": round(max(t_a.values()), 2),
            "mean_min": round(float(np.mean(list(t_a.values()))), 2),
            "nodes": len(t_a),
            "vs_R1_max_ratio": round(max(t_a.values()) / max(t_r1.values()), 4),
        }

    # Calibration: for each common node, compute error vs Manning
    for ref_name, ref_times in [("Manning_full", t_mf), ("Manning_downhill", t_md)]:
        common_ref = common & set(ref_times.keys())
        cal = {"against": ref_name, "common_nodes": len(common_ref), "alphas": {}}
        best_mae, best_a = float('inf'), None
        for a in [0.0, 0.5, 1.0, 1.5, 2.0]:
            t_a = run_r3(nodes, edges, src_node, alpha=a)
            errors = []
            rel_errors = []
            for n in common_ref:
                ref_v = ref_times[n]
                a_v = t_a[n]
                errors.append(abs(ref_v - a_v))
                if ref_v > 0:
                    rel_errors.append(abs(ref_v - a_v) / ref_v * 100)
            mae = float(np.mean(errors))
            mre = float(np.mean(rel_errors))
            cal["alphas"][f"α={a}"] = {
                "mae_min": round(mae, 2),
                "mre_pct": round(mre, 1),
                "max_re_pct": round(float(np.max(rel_errors)), 1)
            }
            if mae < best_mae:
                best_mae = mae
                best_a = a
        cal["best_alpha"] = best_a
        cal["best_mae_min"] = round(best_mae, 2)
        results["calibration"][f"vs_{ref_name.replace(' ','_')}"] = cal

    # Print summary
    print(f"\n{'='*60}")
    print(f"Mine {mine_id} — Source {source_coord} → Node {src_node} (dist={src_dist:.1f}m)")
    print(f"{'='*60}")
    print(f"{'Model':<22} {'Max(min)':<12} {'Mean(min)':<12} {'vsR1':<10} {'Nodes':<8}")
    print("-"*64)
    for mk, mv in results["models"].items():
        ratio = mv.get('vs_R1_max_ratio', 0)
        print(f"{mk:<22} {mv['max_min']:<12.2f} {mv['mean_min']:<12.2f} {ratio:<10.4f} {mv['nodes']:<8}")

    print(f"\n--- Manning Calibration ---")
    for cal_key, cal_val in results["calibration"].items():
        print(f"Best α vs {cal_val['against']}: {cal_val['best_alpha']} (MAE={cal_val['best_mae_min']} min)")
        for a_str, err in cal_val["alphas"].items():
            print(f"  {a_str:<8} MAE={err['mae_min']:<8.2f} MRE={err['mre_pct']:<6.1f}% MaxRE={err['max_re_pct']:<6.1f}%")

    return results


def escape_check_for_manning(mine_id, source_coord, manning_times, workers, exits_coords):
    """Quick check: do Manning water times change escape feasibility?"""
    nodes, edges = load_mine(mine_id)
    adj = build_adjacency(nodes, edges)

    # Compute water depth for each edge
    edge_lengths = compute_edge_lengths(nodes, edges)
    elen = edge_lengths

    # For simplicity: if water arrives at node > escape time, worker is safe
    # This is a conservative check (actual escape considers per-edge depth)
    worker_results = []
    for wi, wpos in enumerate(workers, 1):
        wn, wd = find_nearest(nodes, wpos)
        water_at_worker = manning_times.get(wn, float('inf'))
        exits = set()
        for ec in exits_coords:
            en, _ = find_nearest(nodes, ec)
            exits.add(en)

        # Fast check: shortest path time ignoring water
        dist = {n: float('inf') for n in nodes}
        dist[wn] = 0.0
        pq = [(0.0, wn)]
        while pq:
            t, u = heapq.heappop(pq)
            if t > dist[u]: continue
            if u in exits:
                worker_results.append({
                    "worker": wi,
                    "escape_time_no_water_min": round(t, 2),
                    "water_at_worker_min": round(water_at_worker, 2),
                    "safe_ratio": round(water_at_worker / t, 1) if t > 0 else float('inf')
                })
                break
            for v, info in adj[u].items():
                nd = t + info['length'] / 240.0  # 4 m/s = 240 m/min dry speed
                if nd < dist[v]:
                    dist[v] = nd
                    heapq.heappush(pq, (nd, v))
    return worker_results


if __name__ == '__main__':
    output_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                              'outputs', 'd_longrun')
    os.makedirs(output_dir, exist_ok=True)

    sources = {
        1: (5349.03, 4931.90, 10.00),  # A1
        2: (4143.12, 4376.28, 6.33),   # A2
    }
    workers = {
        1: [(5808.18, 5367.75, 10.00), (5194.00, 4785.31, 10.00), (6190.81, 3434.29, 10.00)],
        2: [(4395.15, 4614.53, 6.59), (3398.34, 5965.56, 1.31), (3879.44, 4125.47, 6.22)],
    }
    exits = {
        1: [(3252.16, 3326.63, 10.00), (3173.10, 2819.97, 10.00)],
        2: [(6336.99, 6073.22, 36.15), (6416.05, 6579.88, 8.69)],
    }

    all_results = {"slope_analysis": {}, "model_comparison": {}, "escape_check": {}}

    # Slope distribution
    for mid in [1, 2]:
        all_results["slope_analysis"][f"mine{mid}"] = analyze_slope_distribution(mid)

    # Model comparison
    for mid in [1, 2]:
        mc = compare_models(mid, sources[mid])
        all_results["model_comparison"][f"mine{mid}"] = mc

        # Escape check with Manning
        nodes, edges = load_mine(mid)
        src_node, _ = find_nearest(nodes, sources[mid])
        t_manning = run_manning_full(nodes, edges, src_node)
        ec = escape_check_for_manning(mid, sources[mid], t_manning, workers[mid], exits[mid])
        all_results["escape_check"][f"mine{mid}"] = ec

        print(f"\n--- Mine {mid} Escape Check (Manning water) ---")
        for ew in ec:
            print(f"  Worker {ew['worker']}: escape={ew['escape_time_no_water_min']}min, "
                  f"water={ew['water_at_worker_min']}min, "
                  f"ratio={ew['safe_ratio']}x")

    # Save
    out_path = os.path.join(output_dir, 'manning_calibration_results.json')
    with open(out_path, 'w') as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)

    print(f"\nResults: {out_path}")
    print("\n=== KEY CONCLUSIONS ===")
    for mid in [1, 2]:
        mc = all_results["model_comparison"][f"mine{mid}"]
        cal = mc.get("calibration", {}).get("vs_Manning_full", {})
        print(f"\nMine {mid}:")
        print(f"  R1 max={mc['models']['R1']['max_min']}min")
        print(f"  R3 α=1.0 max={mc['models']['R3_α=1.0']['max_min']}min (ratio={mc['models']['R3_α=1.0']['vs_R1_max_ratio']})")
        print(f"  Manning full max={mc['models']['Manning_full']['max_min']}min (ratio={mc['models']['Manning_full']['vs_R1_max_ratio']})")
        print(f"  Manning downhill max={mc['models']['Manning_downhill']['max_min']}min (ratio={mc['models']['Manning_downhill']['vs_R1_max_ratio']})")
        print(f"  Best α vs Manning: {cal.get('best_alpha', 'N/A')} (MAE={cal.get('best_mae_min', 'N/A')}min)")
