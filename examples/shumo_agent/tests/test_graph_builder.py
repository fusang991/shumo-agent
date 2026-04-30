from shumo_agent.graph.builder import NODE_SEQUENCE, build_graph


def test_graph_builder_exposes_expected_nodes():
    graph = build_graph()
    node_names = sorted(graph.get_graph().nodes.keys())
    for name in NODE_SEQUENCE:
        assert name in node_names
    assert "__start__" in node_names
    assert "__end__" in node_names
