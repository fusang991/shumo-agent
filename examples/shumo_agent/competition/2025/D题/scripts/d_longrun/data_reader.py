"""
D题 Data Reader: Load tunnel network data from attachments.
"""
import openpyxl
import os
import numpy as np

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load_mine(mine_id=1):
    """Load mine tunnel network data.

    Args:
        mine_id: 1 for 附件1 (flat mine), 2 for 附件2 (3D mine)

    Returns:
        nodes: dict {node_id: (x, y, z)}
        edges: list of (edge_id, node1, node2)
    """
    fname = f'附件{mine_id}.xlsx'
    fpath = os.path.join(BASE, '附件', fname)

    wb = openpyxl.load_workbook(fpath, data_only=True)

    # Load nodes
    ws_nodes = wb['端点']
    nodes = {}
    for row in ws_nodes.iter_rows(min_row=3, values_only=True):
        node_id = row[0]
        if node_id:
            nodes[node_id] = (float(row[1]), float(row[2]), float(row[3]))

    # Load edges (tunnels)
    ws_edges = wb['巷道']
    edges = []
    for row in ws_edges.iter_rows(min_row=2, values_only=True):
        edge_id = row[0]
        n1, n2 = row[1], row[2]
        if edge_id and n1 and n2:
            edges.append((edge_id, n1, n2))

    wb.close()
    return nodes, edges


def euclidean_dist_3d(p1, p2):
    """3D Euclidean distance."""
    return np.sqrt((p1[0]-p2[0])**2 + (p1[1]-p2[1])**2 + (p1[2]-p2[2])**2)


def compute_edge_lengths(nodes, edges):
    """Compute length of each edge based on node coordinates."""
    edge_lengths = {}
    for eid, n1, n2 in edges:
        if n1 in nodes and n2 in nodes:
            edge_lengths[eid] = euclidean_dist_3d(nodes[n1], nodes[n2])
    return edge_lengths


def build_adjacency(nodes, edges):
    """Build adjacency list from graph."""
    adj = {nid: {} for nid in nodes}
    for eid, n1, n2 in edges:
        if n1 in nodes and n2 in nodes:
            dist = euclidean_dist_3d(nodes[n1], nodes[n2])
            adj[n1][n2] = {'edge_id': eid, 'length': dist}
            adj[n2][n1] = {'edge_id': eid, 'length': dist}
    return adj


if __name__ == '__main__':
    for mid in [1, 2]:
        nodes, edges = load_mine(mid)
        lengths = compute_edge_lengths(nodes, edges)
        adj = build_adjacency(nodes, edges)
        print(f"Mine {mid}: {len(nodes)} nodes, {len(edges)} edges")
        print(f"  Edge lengths: min={min(lengths.values()):.2f}m, max={max(lengths.values()):.2f}m, mean={np.mean(list(lengths.values())):.2f}m")
        print(f"  Z range: {min(n[2] for n in nodes.values()):.2f} to {max(n[2] for n in nodes.values()):.2f}m")
