from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from shumo_agent.graph.state import AgentState
from shumo_agent.nodes.latex_compiler import latex_compiler
from shumo_agent.nodes.load_context import load_context
from shumo_agent.nodes.problem_parser import problem_parser
from shumo_agent.nodes.python_solver import python_solver
from shumo_agent.nodes.result_formatter import result_formatter
from shumo_agent.nodes.section_writer import section_writer
from shumo_agent.nodes.task_planner import task_planner


NODE_SEQUENCE = [
    "load_context",
    "problem_parser",
    "task_planner",
    "python_solver",
    "result_formatter",
    "section_writer",
    "latex_compiler",
]


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("load_context", load_context)
    graph.add_node("problem_parser", problem_parser)
    graph.add_node("task_planner", task_planner)
    graph.add_node("python_solver", python_solver)
    graph.add_node("result_formatter", result_formatter)
    graph.add_node("section_writer", section_writer)
    graph.add_node("latex_compiler", latex_compiler)

    graph.add_edge(START, "load_context")
    graph.add_edge("load_context", "problem_parser")
    graph.add_edge("problem_parser", "task_planner")
    graph.add_edge("task_planner", "python_solver")
    graph.add_edge("python_solver", "result_formatter")
    graph.add_edge("result_formatter", "section_writer")
    graph.add_edge("section_writer", "latex_compiler")
    graph.add_edge("latex_compiler", END)
    return graph.compile()
