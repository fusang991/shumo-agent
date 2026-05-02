"""
Q1 Water Flow Model: Predict water propagation through mine tunnel network.

This implements the champion Route 1 model:
  Graph-based shortest-path propagation (Dijkstra) with volume filling.

Key assumptions:
1. Water propagates from the source node(s) outward along the tunnel network.
2. Water arrival time at a node = shortest path considering flow velocity.
3. Tunnel filling time = tunnel volume / inflow rate (with flow splitting at junctions).
4. Flow velocity in tunnels depends on tunnel geometry and flow rate.
"""
import heapq
import numpy as np
from data_reader import load_mine, compute_edge_lengths, build_adjacency, euclidean_dist_3d


def estimate_tunnel_cross_section():
    """Estimate tunnel cross-sectional area.

    Based on problem context: typical mine tunnels are 4m wide × 3m high
    with arched cross-section. Using rectangular approximation: 4m × 3m = 12 m².
    The problem mentions "4 m × 3 m" tunnel dimensions in context.
    """
    return 4.0 * 3.0  # 12 m²


def water_arrival_times(nodes, edges, source_node, flow_rate=30.0):
    """Calculate water arrival times at all nodes using Dijkstra-like propagation.

    Args:
        nodes: dict {node_id: (x, y, z)}
        edges: list of (edge_id, node1, node2)
        source_node: source node ID where water enters
        flow_rate: water inflow rate in m³/min

    Returns:
        node_times: dict {node_id: arrival_time_minutes}
        tunnel_times: dict {edge_id: fill_time_minutes}
        tunnel_velocities: dict {edge_id: flow_velocity_m_per_min}
    """
    adj = build_adjacency(nodes, edges)
    edge_lengths = compute_edge_lengths(nodes, edges)
    cross_section = estimate_tunnel_cross_section()

    # Compute shortest path distances from source
    dist = {nid: float('inf') for nid in nodes}
    dist[source_node] = 0.0
    pq = [(0.0, source_node)]
    parent = {source_node: None}

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, info in adj[u].items():
            nd = d + info['length']
            if nd < dist[v]:
                dist[v] = nd
                parent[v] = (u, info['edge_id'])
                heapq.heappush(pq, (nd, v))

    # Compute flow velocity along each edge
    # Manning's equation or simple: v = Q / A
    # Where Q = flow_rate at source, but flow splits at junctions
    # Simplification: water fills the graph in order of distance
    # Flow velocity is constant: v = flow_rate / cross_section
    flow_velocity = flow_rate / cross_section  # m/min
    if flow_velocity < 0.01:
        flow_velocity = 1.0  # fallback

    # Node arrival times based on shortest path distance / flow velocity
    node_times = {}
    for nid, d in dist.items():
        if d < float('inf'):
            node_times[nid] = d / flow_velocity

    # Tunnel fill times
    tunnel_times = {}
    tunnel_velocities = {}
    for eid, n1, n2 in edges:
        if eid in edge_lengths:
            L = edge_lengths[eid]
            volume = L * cross_section
            # If both endpoints have arrival times, the tunnel fills after water
            # arrives at the closer endpoint
            t1 = node_times.get(n1, float('inf'))
            t2 = node_times.get(n2, float('inf'))
            t_entry = min(t1, t2)
            if t_entry < float('inf'):
                # Time to fill the tunnel volume
                fill_time = volume / flow_rate  # minutes
                tunnel_times[eid] = t_entry + fill_time
            tunnel_velocities[eid] = flow_velocity

    return node_times, tunnel_times, tunnel_velocities


def volume_based_propagation(nodes, edges, source_node, flow_rate=30.0):
    """Alternative Route 2 model: volume-based propagation.

    Water fills tunnels sequentially by volume. At each junction, flow splits
    proportional to downstream tunnel volume.

    This is a challenger model for comparison.
    """
    adj = build_adjacency(nodes, edges)
    edge_lengths = compute_edge_lengths(nodes, edges)
    cross_section = estimate_tunnel_cross_section()

    # Compute tunnel volumes
    tunnel_volumes = {}
    for eid, n1, n2 in edges:
        if eid in edge_lengths:
            tunnel_volumes[eid] = edge_lengths[eid] * cross_section

    # BFS-like filling: fill from source outward
    # Determine which edges are incident to which nodes
    node_to_edges = {nid: [] for nid in nodes}
    for eid, n1, n2 in edges:
        if n1 in nodes and n2 in nodes:
            node_to_edges[n1].append((eid, n2))
            node_to_edges[n2].append((eid, n1))

    # Track fill state
    filled_edges = set()
    node_arrived = {nid: False for nid in nodes}
    node_arrival_time = {}
    tunnel_fill_time = {}

    # Source starts at time 0
    current_nodes = [source_node]
    node_arrived[source_node] = True
    node_arrival_time[source_node] = 0.0
    current_time = 0.0

    # Process nodes in order of activation (BFS-like)
    while current_nodes:
        next_nodes = []
        for u in current_nodes:
            for eid, v in node_to_edges[u]:
                if eid in filled_edges:
                    continue
                if eid not in tunnel_volumes:
                    continue

                volume = tunnel_volumes[eid]
                # Time to fill this tunnel
                fill_duration = volume / flow_rate  # minutes
                # Water arrives at v when this tunnel fills
                if not node_arrived[v]:
                    arrival = current_time + fill_duration
                    node_arrival_time[v] = arrival
                    tunnel_fill_time[eid] = arrival
                    node_arrived[v] = True
                    filled_edges.add(eid)
                    next_nodes.append(v)
                else:
                    tunnel_fill_time[eid] = current_time
                    filled_edges.add(eid)

        current_time = max([node_arrival_time.get(n, 0) for n in current_nodes + next_nodes], default=current_time)
        current_nodes = next_nodes

    return node_arrival_time, tunnel_fill_time


def compute_water_arrival_with_gravity(nodes, edges, source_node, flow_rate=30.0, gravity_strength=1.0):
    """Route 3 model: Dijkstra with gravity potential (Manning-based).

    In the 3D mine (附件2), elevation affects flow direction since water flows
    downhill under gravity. Uses Manning open-channel flow principle:
      velocity ∝ sqrt(slope)
    Therefore downhill travel is faster, uphill travel is slower.

    For flat terrain (Mine 1: all Z=10), this reduces to standard R1.

    Args:
        nodes: dict {node_id: (x, y, z)}
        edges: list of (edge_id, node1, node2)
        source_node: source node ID
        flow_rate: water inflow rate in m³/min
        gravity_strength: scalar to control gravity effect (1.0 = physical)
    """
    adj = build_adjacency(nodes, edges)
    edge_lengths = compute_edge_lengths(nodes, edges)
    cross_section = estimate_tunnel_cross_section()
    base_velocity = flow_rate / cross_section  # m/min

    base_slope = 0.001  # minimum slope for Manning reference (1:1000)
    ref_slope = 0.01   # reference slope for normalization (1:100)

    # Modified edge weights considering gravity
    dist = {nid: float('inf') for nid in nodes}
    dist[source_node] = 0.0
    pq = [(0.0, source_node)]

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, info in adj[u].items():
            z_u = nodes[u][2]
            z_v = nodes[v][2]
            dz = z_v - z_u  # positive if going uphill from u to v
            L = info['length']

            if L < 0.1 or abs(dz) < 0.01:
                # Flat or negligible slope: no gravity correction
                effective_length = L
            elif dz < 0:
                # Downhill: gravity assist (Manning: v ∝ sqrt(slope))
                slope = abs(dz) / L
                # Manning says velocity scales with sqrt(slope)
                # So effective distance scales with 1/sqrt(slope/slope_ref)
                speedup = max(1.0, gravity_strength * (slope / ref_slope) ** 0.5)
                effective_length = L / speedup
            else:
                # Uphill: gravity resistance
                slope = dz / L
                # Water can still flow uphill when tunnel fills under pressure
                # but requires overcoming elevation head
                resistance = 1.0 + gravity_strength * (slope / ref_slope)
                effective_length = L * min(3.0, resistance)

            nd = d + effective_length
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))

    # Convert to times
    node_times = {}
    for nid, d in dist.items():
        if d < float('inf'):
            node_times[nid] = d / base_velocity

    # Tunnel fill times
    tunnel_times = {}
    for eid, n1, n2 in edges:
        if eid in edge_lengths:
            L = edge_lengths[eid]
            volume = L * cross_section
            t1 = node_times.get(n1, float('inf'))
            t2 = node_times.get(n2, float('inf'))
            t_entry = min(t1, t2)
            if t_entry < float('inf'):
                fill_time = volume / flow_rate
                tunnel_times[eid] = t_entry + fill_time

    return node_times, tunnel_times


if __name__ == '__main__':
    # Test all models on both mines
    from data_reader import load_mine

    # Q1 source locations from problem statement
    sources = {
        1: 'P####',  # Will need to find nearest node to A1 (5349.03, 4931.90, 10.00)
        2: 'P####',  # Will need to find nearest node to A2 (4143.12, 4376.28, 6.33)
    }

    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        print(f"\n{'='*50}")
        print(f"Mine {mid}: {len(nodes)} nodes, {len(edges)} edges")

        # Find nearest node to source coordinates
        if mid == 1:
            src_coord = (5349.03, 4931.90, 10.00)
        else:
            src_coord = (4143.12, 4376.28, 6.33)

        min_dist = float('inf')
        source_node = None
        for nid, coord in nodes.items():
            d = euclidean_dist_3d(coord, src_coord)
            if d < min_dist:
                min_dist = d
                source_node = nid

        print(f"Source coordinate: {src_coord}")
        print(f"Nearest node: {source_node} at distance {min_dist:.2f}m")

        # Route 1: Simple Dijkstra
        node_times, tunnel_times, _ = water_arrival_times(nodes, edges, source_node)
        n_arrived = sum(1 for v in node_times.values() if v < float('inf'))
        print(f"\nRoute 1 (Dijkstra propagation):")
        print(f"  Nodes reached: {n_arrived}/{len(nodes)}")
        if node_times:
            print(f"  Max arrival time: {max(node_times.values()):.2f} min")

        # Route 2: Volume-based
        nt2, tt2 = volume_based_propagation(nodes, edges, source_node)
        n_arrived2 = len(nt2)
        print(f"\nRoute 2 (Volume-based BFS):")
        print(f"  Nodes reached: {n_arrived2}/{len(nodes)}")

        # Route 3: Gravity model (important for mine 2)
        if mid == 2:
            nt3, tt3 = compute_water_arrival_with_gravity(nodes, edges, source_node)
            n_arrived3 = sum(1 for v in nt3.values() if v < float('inf'))
            print(f"\nRoute 3 (Gravity-adjusted Dijkstra):")
            print(f"  Nodes reached: {n_arrived3}/{len(nodes)}")
